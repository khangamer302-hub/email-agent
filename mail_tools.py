from fastmcp import FastMCP

mcp = FastMCP("Inbox Assistant")

INBOX = (
    {"id": 1, "sender": "Ayesha", "address": "ayesha@example.com", "unread": True,
     "subject": "Website launch checklist",
     "body": "Please review the landing page and flag any issues by Thursday. We plan to launch on Friday.",
     "summary": "Review the landing page by Thursday. Launch is planned for Friday.",
     "reply": "Thanks for sharing the launch dates. I'll review the landing page and flag any issues by Thursday."},
    {"id": 2, "sender": "Omar", "address": "omar@example.com", "unread": True,
     "subject": "Invoice for November",
     "body": "The November invoice is ready for review. Could you confirm receipt by Monday?",
     "summary": "The November invoice is ready. Omar wants receipt confirmation by Monday.",
     "reply": "Thanks for the update. I've received your message about the November invoice and will review it."},
    {"id": 3, "sender": "Sara", "address": "sara@example.com", "unread": False,
     "subject": "Design review meeting",
     "body": "Can we meet Wednesday at 2 PM to review the dashboard designs? Please confirm if that works.",
     "summary": "Sara proposed Wednesday at 2 PM for the dashboard design review.",
     "reply": "Thanks for suggesting Wednesday at 2 PM. I'll check my calendar and confirm shortly."},
)


@mcp.tool
def search_inbox(query: str = "", unread_only: bool = False) -> dict:
    """Find sample emails by sender, subject, or body."""
    terms = query.casefold().split()
    return {"emails": [
        {key: mail[key] for key in ("id", "sender", "subject", "unread")}
        for mail in INBOX
        if (mail["unread"] or not unread_only)
        and all(term in f'{mail["sender"]} {mail["subject"]} {mail["body"]}'.casefold() for term in terms)
    ]}


@mcp.tool
def read_email(email_id: int) -> dict:
    """Return a sample email and its summary by ID."""
    for mail in INBOX:
        if mail["id"] == email_id:
            return {key: value for key, value in mail.items() if key != "reply"}
    return {}


@mcp.tool
def draft_reply(email_id: int) -> dict:
    """Prepare a reply for a sample email."""
    for mail in INBOX:
        if mail["id"] == email_id:
            return {
                "to": mail["address"],
                "subject": f'Re: {mail["subject"]}',
                "body": f'Hi {mail["sender"]},\n\n{mail["reply"]}\n\nBest,\n[Your name]',
            }
    return {}


if __name__ == "__main__":
    mcp.run()
