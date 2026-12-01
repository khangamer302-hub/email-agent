import asyncio
import logging
import traceback
from pathlib import Path
from urllib.parse import quote, urlencode

import httpx
import streamlit as st

from api import app

st.set_page_config(page_title="Inbox Assistant", page_icon="✉️")

try:
    auth_configured = "auth" in st.secrets
except FileNotFoundError:
    auth_configured = False

signed_in = auth_configured and st.user.is_logged_in
access_token = getattr(st.user.tokens, "access", None) if signed_in else None
identity = st.user.get("sub") if signed_in else None
account_key = ("gmail", identity) if signed_in else ("demo", None)

if st.session_state.get("account_key") != account_key:
    st.session_state.account_key = account_key
    st.session_state.messages = []
    st.session_state.email_id = None
    st.session_state.references = []


async def ask(message: str, email_id: int | None, references: list[str], token: str | None) -> dict:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://inbox"
    ) as client:
        if token:
            response = await client.post(
                "/gmail/chat",
                json={"message": message, "references": references},
                headers={"Authorization": f"Bearer {token}"},
            )
        else:
            response = await client.post("/chat", json={"message": message, "email_id": email_id})
        response.raise_for_status()
        return response.json()


with st.sidebar:
    if signed_in:
        st.header("Gmail inbox")
        st.text(st.user.get("email", "Connected Google account"))
        if st.button("Sign out", use_container_width=True):
            st.session_state.clear()
            st.logout()
    else:
        if auth_configured and st.button("Connect Gmail", use_container_width=True):
            st.login()
        st.header("Demo inbox")
        st.caption("Three sample emails. Replies use example.com addresses.")
        for subject in ("#1 · Website launch checklist", "#2 · Invoice for November", "#3 · Design review meeting"):
            st.write(subject)
    if st.button("Clear conversation", use_container_width=True):
        st.session_state.messages = []
        st.session_state.email_id = None
        st.session_state.references = []

st.title("Inbox Assistant")
st.write("Find emails, catch up on your inbox, and draft a reply.")
st.divider()

if signed_in and not access_token:
    st.warning("Gmail access expired. Sign out and connect again.")
    st.stop()

examples = ("Show unread emails", "Summarize inbox", "Show inbox" if access_token else "Draft reply #2")
columns = st.columns(len(examples))
selected = None
for column, example in zip(columns, examples):
    if column.button(example, use_container_width=True):
        selected = example

typed = st.chat_input("Ask about your Gmail inbox" if access_token else "Ask about the demo inbox", max_chars=1000)
prompt = typed or selected

if prompt and prompt.strip():
    with st.spinner("Checking the inbox…"):
        try:
            result = asyncio.run(ask(prompt, st.session_state.email_id, st.session_state.references, access_token))
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            st.error(f"The app could not process the inbox request (HTTP {status}).")
        except Exception as error:
            frames = traceback.extract_tb(error.__traceback__)
            location = " → ".join(f"{Path(frame.filename).name}:{frame.lineno}" for frame in frames[-5:])
            logging.getLogger(__name__).error("Inbox request failed (%s): %s", type(error).__name__, location)
            st.error(f"The inbox request failed ({type(error).__name__}). Please try again.")
        else:
            st.session_state.email_id = result.get("email_id")
            st.session_state.references = result.get("references", [])
            st.session_state.messages.extend([{"answer": prompt, "role": "user"}, {**result, "role": "assistant"}])

for index, message in enumerate(st.session_state.messages):
    with st.chat_message(message["role"]):
        if message["role"] == "user" or signed_in:
            st.text(message["answer"])
        else:
            st.markdown(message["answer"])
        draft = message.get("draft")
        if draft:
            st.caption(f'To {draft["to"]} · {draft["subject"]}')
            body = st.text_area("Reply draft", draft["body"], height=160, key=f"draft_{index}")
            query = urlencode({"subject": draft["subject"], "body": body}, quote_via=quote)
            address = quote(draft["to"], safe="@")
            st.markdown(f"[Open in email app](mailto:{address}?{query})")
