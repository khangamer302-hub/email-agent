import re

from fastapi import FastAPI
from fastmcp import Client
from pydantic import BaseModel, Field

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
