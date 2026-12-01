import re
from typing import Annotated

import httpx

from fastapi import FastAPI, Header, HTTPException
from fastmcp import Client
from pydantic import BaseModel, Field

from gmail import BASE_URL, gmail_client
from mail_tools import mcp

app = FastAPI(title="Inbox Assistant")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    email_id: int | None = None


class ChatResponse(BaseModel):
    answer: str
    email_id: int | None = None
    draft: dict[str, str] | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    prompt = request.message.strip().casefold()
    number = re.search(r"(?<!\w)#?(\d+)(?!\w)", prompt)
    email_id = int(number.group(1)) if number else request.email_id
    draft_requested = bool(re.search(r"\b(draft|reply|jawab)\b", prompt))
    summarize = bool(re.search(r"\b(summarize|summarise|summary|khulasa)\b", prompt))
    read = bool(re.search(r"\b(read|open|parho)\b", prompt))

    async with Client(mcp) as client:
        summarize_one = summarize and not re.search(r"\b(inbox|emails)\b", prompt)

        if (draft_requested or summarize_one or read) and email_id is not None:
            tool = "draft_reply" if draft_requested else "read_email"
            result = (await client.call_tool(tool, {"email_id": email_id})).structured_content
            if not result:
                return ChatResponse(answer=f"Email #{email_id} was not found.", email_id=request.email_id)
            if draft_requested:
                return ChatResponse(answer="Review and edit this reply draft.", email_id=email_id, draft=result)
            detail = result["summary"] if summarize else result["body"]
            return ChatResponse(answer=f'**{result["subject"]}**\n\n{detail}', email_id=email_id)

        if draft_requested or read:
            return ChatResponse(answer="Which email? Try `Draft reply #2` or `Read email #2`.")

        search = re.fullmatch(r"(?:search(?: for)?|find|dhoondo)\s+(.+)", prompt)
        unread_only = "unread" in prompt.split()
        if search or unread_only or summarize or re.search(r"\b(inbox|emails|mail)\b", prompt):
            query = search.group(1) if search and not unread_only else ""
            rows = (await client.call_tool("search_inbox", {"query": query, "unread_only": unread_only})).structured_content
            rows = rows["emails"]
            if not rows:
                return ChatResponse(answer="No sample emails matched.", email_id=request.email_id)
            lines = []
            for row in rows:
                line = f'- **#{row["id"]} · {row["subject"]}** — {row["sender"]}'
                if summarize:
                    result = (await client.call_tool("read_email", {"email_id": row["id"]})).structured_content
                    line += f' · {result["summary"]}'
                lines.append(line)
            focus = rows[0]["id"] if len(rows) == 1 else None
            return ChatResponse(answer="\n".join(lines), email_id=focus)

    return ChatResponse(
        answer="Try `Show unread emails`, `Search invoice`, `Summarize email #1`, or `Draft reply #2`.",
        email_id=request.email_id,
    )


class GmailChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    references: list[str] = Field(default_factory=list, max_length=5)


class GmailChatResponse(BaseModel):
    answer: str
    references: list[str]
    draft: dict[str, str] | None = None


@app.post("/gmail/chat", response_model=GmailChatResponse)
async def gmail_chat(request: GmailChatRequest, authorization: Annotated[str | None, Header()] = None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Connect Gmail to continue.")

    prompt = request.message.strip()
    normalized = prompt.casefold()
    search = re.fullmatch(r"(?:search(?: for)?|find|dhoondo)\s+(.+)", prompt, re.IGNORECASE)
    numbered = re.search(r"#(\d+)\b|\b(?:email|mail|reply|read|summarize)\s+(\d+)\s*$", normalized)
    summarize = bool(re.search(r"\b(summarize|summarise|summary|khulasa)\b", normalized))
    draft = bool(re.search(r"\b(draft|reply|jawab)\b", normalized))
    read = bool(re.search(r"\b(read|open|parho)\b", normalized))
    unread = bool(re.search(r"\bunread\b", normalized))
    references = request.references

    async with httpx.AsyncClient(base_url=BASE_URL, headers={"Authorization": authorization}, timeout=12) as provider:
        context_token = gmail_client.set(provider)
        try:
            async with Client(mcp) as client:
                if numbered and not search and (summarize or draft or read):
                    number = int(numbered.group(1) or numbered.group(2))
                    if not 1 <= number <= len(references):
                        return GmailChatResponse(answer="Choose a number from the latest results.", references=references)
                    action = "draft_reply" if draft else "summarize" if summarize else "read"
                    result = (await client.call_tool(
                        "read_gmail", {"message_id": references[number - 1], "action": action}
                    )).structured_content
                    return GmailChatResponse(
                        answer=result.get("error") or result.get("answer") or "Review and edit this reply draft.",
                        references=references,
                        draft=result.get("draft"),
                    )
                if search or unread or summarize or normalized in {"inbox", "show inbox", "show emails", "show latest emails"}:
                    result = (await client.call_tool("search_gmail", {
                        "query": search.group(1) if search else "", "unread_only": unread, "summarize": summarize,
                    })).structured_content
                    if "error" in result:
                        return GmailChatResponse(answer=result["error"], references=references)
                    emails = result["emails"]
                    lines = [
                        f"#{index} · {mail['subject']} — {mail['sender']}"
                        + (f"\n{mail['summary']}" if mail["summary"] else "")
                        for index, mail in enumerate(emails, 1)
                    ]
                    return GmailChatResponse(
                        answer="\n\n".join(lines) or "No Gmail messages matched.",
                        references=[mail["id"] for mail in emails],
                    )
        finally:
            gmail_client.reset(context_token)

    return GmailChatResponse(
        answer="Try Show unread emails, Search invoice, Summarize inbox, or Draft reply #1 after listing messages.",
        references=references,
    )
