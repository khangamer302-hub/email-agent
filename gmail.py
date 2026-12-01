import asyncio
import base64
import binascii
import re
from contextvars import ContextVar
from email.utils import parseaddr
from html.parser import HTMLParser

import httpx

from mail_tools import mcp

gmail_client: ContextVar[httpx.AsyncClient] = ContextVar("gmail_client")
BASE_URL = "https://gmail.googleapis.com/gmail/v1/users/me/"


class BodyText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "head"}:
            self.hidden = True

    def handle_endtag(self, tag):
        if tag in {"script", "style", "head"}:
            self.hidden = False
        if tag in {"p", "div", "li", "br"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def body_parts(payload):
    if payload.get("filename"):
        return
    mime = payload.get("mimeType")
    data = payload.get("body", {}).get("data")
    if mime in {"text/plain", "text/html"} and data:
        try:
            decoded = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
        except (ValueError, binascii.Error):
            pass
        else:
            yield mime, decoded.decode("utf-8", "replace")
    for part in payload.get("parts", []):
        yield from body_parts(part)


async def gmail_get(path, **params):
    try:
        response = await gmail_client.get().get(path, params=params)
    except (httpx.RequestError, LookupError):
        return {"error": "Gmail is temporarily unavailable."}
    if response.status_code == 401:
        return {"error": "Your Gmail session expired. Sign out and connect Gmail again."}
    if response.status_code == 403:
        try:
            details = response.json().get("error", {}).get("details", [])
        except ValueError:
            details = []
        reasons = {item.get("reason") for item in details}
        if "SERVICE_DISABLED" in reasons:
            return {"error": "Gmail API is disabled in the Google Cloud project for this app. Enable it there, then retry."}
        if "ACCESS_TOKEN_SCOPE_INSUFFICIENT" in reasons:
            return {"error": "Google did not grant Gmail read access. Sign out, reconnect Gmail, and allow it to read your email."}
        return {"error": "Google denied Gmail access (403). Check the account's Gmail permissions and reconnect."}
    if response.status_code == 404:
        return {"error": "This Gmail message could not be found."}
    if not response.is_success:
        return {"error": "Gmail could not complete this request. Please try again."}
    try:
        data = response.json()
    except ValueError:
        return {"error": "Gmail returned an unreadable response. Please try again."}
    if not isinstance(data, dict):
        return {"error": "Gmail returned an unexpected response. Please try again."}
    return data


async def load_message(message_id, include_body=True):
    params = {"format": "full"} if include_body else {
        "format": "metadata", "metadataHeaders": ["From", "Subject"]
    }
    data = await gmail_get(f"messages/{message_id}", **params)
    if "error" in data:
        return data
    payload = data.get("payload", {})
    headers = {header["name"].lower(): header["value"] for header in payload.get("headers", [])}
    parts = list(body_parts(payload)) if include_body else []
    text = next((body for mime, body in parts if mime == "text/plain" and body.strip()), "")
    if not text:
        html = next((body for mime, body in parts if mime == "text/html"), "")
        parser = BodyText()
        parser.feed(html)
        text = "".join(parser.parts)
    return {
        "id": data["id"],
        "subject": headers.get("subject", "(No subject)"),
        "sender": headers.get("from", "Unknown sender"),
        "reply_to": headers.get("reply-to", headers.get("from", "")),
        "body": text.strip() or data.get("snippet", ""),
    }


def message_summary(message):
    body = " ".join(message["body"].split())
    sentences = re.split(r"(?<=[.!?])\s+", body, maxsplit=2)
    excerpt = " ".join(sentences[:2])
    return (excerpt[:320].rstrip() + "…") if len(excerpt) > 320 else excerpt or "No text available."


@mcp.tool
async def search_gmail(query: str = "", unread_only: bool = False, summarize: bool = False) -> dict:
    """Search up to five recent inbox messages for the connected Gmail user."""
    gmail_query = "in:inbox"
    if unread_only:
        gmail_query += " is:unread"
    if query:
        gmail_query += f" {query}"
    results = await gmail_get("messages", q=gmail_query, maxResults=5)
    if "error" in results:
        return results
    emails = await asyncio.gather(*(load_message(item["id"], include_body=summarize)
                                    for item in results.get("messages", [])))
    available = [email for email in emails if "error" not in email]
    if emails and not available:
        return emails[0]
    return {"emails": [
        {**{key: email[key] for key in ("id", "subject", "sender")},
         "summary": message_summary(email) if summarize else ""}
        for email in available
    ]}


@mcp.tool
async def read_gmail(message_id: str, action: str) -> dict:
    """Read, summarize or prepare an editable reply to a Gmail message."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", message_id):
        return {"error": "Choose a message from the latest inbox results."}
    email = await load_message(message_id)
    if "error" in email:
        return email
    if action == "draft_reply":
        name, address = parseaddr(email["reply_to"])
        if not re.fullmatch(r"[^\s@,?&<>]+@[^\s@,?&<>]+", address):
            return {"error": "This message has no usable reply address."}
        subject = " ".join(email["subject"].splitlines())
        if not subject.lower().startswith("re:"):
            subject = f"Re: {subject}"
        return {"draft": {
            "to": address,
            "subject": subject,
            "body": f"Hi {name or 'there'},\n\nThanks for your email about {email['subject']}.\n\n[Add your response here]\n\nBest,\n[Your name]",
        }}
    text = message_summary(email) if action == "summarize" else email["body"][:12000]
    return {"answer": f"{email['subject']}\nFrom {email['sender']}\n\n{text}"}
