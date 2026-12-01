import asyncio
from urllib.parse import quote, urlencode

import httpx
import streamlit as st

from api import app

st.set_page_config(page_title="Inbox Assistant", page_icon="✉️")

async def ask(message: str, email_id: int | None) -> dict:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://inbox"
    ) as client:
        response = await client.post("/chat", json={"message": message, "email_id": email_id})
        response.raise_for_status()
        return response.json()


with st.sidebar:
    st.header("Demo inbox")
    st.caption("Three sample emails. Replies use example.com addresses.")
    for subject in ("#1 · Website launch checklist", "#2 · Invoice for November", "#3 · Design review meeting"):
        st.write(subject)
    if st.button("Clear conversation", use_container_width=True):
        st.session_state.messages = []
        st.session_state.email_id = None

st.title("Inbox Assistant")
st.write("Find emails, catch up on your inbox, and draft a reply.")
st.divider()

if "messages" not in st.session_state:
    st.session_state.messages = []
    st.session_state.email_id = None

examples = ("Show unread emails", "Summarize inbox", "Draft reply #2")
columns = st.columns(len(examples))
selected = None
for column, example in zip(columns, examples):
    if column.button(example, use_container_width=True):
        selected = example

typed = st.chat_input("Ask about the demo inbox", max_chars=1000)
prompt = typed or selected

if prompt and prompt.strip():
    with st.spinner("Checking the inbox…"):
        try:
            result = asyncio.run(ask(prompt, st.session_state.email_id))
        except Exception:
            st.error("The inbox is temporarily unavailable. Please try again.")
        else:
            st.session_state.email_id = result["email_id"]
            st.session_state.messages.extend([{"answer": prompt, "role": "user"}, {**result, "role": "assistant"}])

for index, message in enumerate(st.session_state.messages):
    with st.chat_message(message["role"]):
        if message["role"] == "user":
            st.text(message["answer"])
        else:
            st.markdown(message["answer"])
        draft = message.get("draft")
        if draft:
            st.caption(f'To {draft["to"]} · {draft["subject"]}')
            body = st.text_area("Reply draft", draft["body"], height=160, key=f"draft_{index}")
            query = urlencode({"subject": draft["subject"], "body": body}, quote_via=quote)
            st.markdown(f'[Open in email app](mailto:{draft["to"]}?{query})')
