# Email Agent and Outreach Automation

This repository contains two projects.

| Project | What it does |
| --- | --- |
| [Gmail Inbox Assistant](#gmail-inbox-assistant) | Search and read your Gmail inbox, get short summaries, and prepare editable replies through a Streamlit chatbot. |
| [Lead Outreach and Appointment Booking](#lead-outreach-and-appointment-booking) | Run scheduled email outreach, handle lead replies, and record confirmed meeting details through an n8n workflow. |

## Gmail Inbox Assistant

Email Agent is a Gmail chatbot built with Streamlit, FastAPI, and FastMCP. Connect your Google account to search your Gmail inbox, read and summarize messages, and prepare editable replies. Each connected user grants read-only access to their own inbox through Google OAuth. Drafts open in your email client for review and sending.

[Open the live app on Streamlit Community Cloud](https://email-agent-kxhwqvdryxb3xap3eoqrpt.streamlit.app/)

### Try it

1. Select **Connect Gmail** and sign in with an approved Google account while OAuth is in Testing mode.
2. Choose **Show inbox** or **Show unread emails**, or type `Search invoice` in the chat.
3. Use `Read #1`, `Summarize #1`, or `Draft reply #1` on the latest results.

The live app also offers a sample inbox that you can try without signing in.

### Run locally

Use Python 3.12.

```sh
python -m pip install -r requirements.txt
streamlit run streamlit_app.py
```

Try `Show unread emails`, `Search invoice`, `Summarize inbox`, `Read email #1`, or `Draft reply #2`. A reply without an ID uses the last email opened or the sole result of a search.

### Streamlit Community Cloud

In [Streamlit Community Cloud](https://share.streamlit.io/), create an app from this repository. Select branch `main`, main file `streamlit_app.py`, and Python 3.12 in Advanced settings. For a private repository, the signed-in account must grant Streamlit access to the repository.

The Streamlit process calls FastAPI through HTTPX's in-process ASGI transport. FastAPI calls FastMCP through its in-memory client. The deployment needs only Streamlit's web port.

### Run the API or MCP server independently

```sh
uvicorn api:app
python mail_tools.py
```

The standalone FastAPI service exposes `/docs`, `GET /health`, `POST /chat` for the sample inbox, and `POST /gmail/chat` for authenticated Gmail requests. The MCP server uses stdio and exposes `search_inbox`, `read_email`, and `draft_reply`.

### Connect real Gmail

1. In Google Cloud Console, enable the Gmail API for your project. Set up Google Auth Platform for an external audience and add each evaluator's Google account as a test user while the app is in Testing.
2. Add the Gmail read-only scope to the consent screen. Create a **Web application** OAuth client and register the exact callback URL as an authorized redirect URI.
3. In the deployed Streamlit app's settings, add the following to **Secrets**, replacing the placeholder values. For local testing, use `http://localhost:8501/oauth2callback` in both Google Cloud and `.streamlit/secrets.toml`.

```toml
[auth]
redirect_uri = "https://email-agent-kxhwqvdryxb3xap3eoqrpt.streamlit.app/oauth2callback"
cookie_secret = "REPLACE_WITH_A_RANDOM_SECRET"
client_id = "YOUR_GOOGLE_OAUTH_CLIENT_ID"
client_secret = "YOUR_GOOGLE_OAUTH_CLIENT_SECRET"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
expose_tokens = ["access"]

[auth.client_kwargs]
scope = "openid email profile https://www.googleapis.com/auth/gmail.readonly"
```

Generate the cookie secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep the values in Streamlit Secrets. When the app reloads, select **Connect Gmail**. Try **Show inbox**, then **Read #1**, **Summarize #1**, or **Draft reply #1**. Numbers refer to the latest results. The app searches up to five matches per request and summarizes messages using excerpts. Drafts are editable in the app and open in your email client.

Each connection uses the signed-in user's Gmail access token. The Gmail API is read-only. Google may require verification for Gmail scopes before accounts outside the OAuth test-user list can connect.

## Lead Outreach and Appointment Booking

The n8n workflow uses Google Sheets as the lead tracker, Gmail for sending and replying, and Groq chat models for email generation and intent classification. [Download the workflow JSON](workflows/Email%20Lead%20Outreach%20and%20Appointment%20Booking%20Automation.json)

### How it works

| Flow | Steps |
| --- | --- |
| Scheduled outreach | At 9 a.m. in the n8n instance's timezone, the workflow reads leads from Google Sheets and filters for unsent rows. The outreach agent writes and sends a personalized email through Gmail, updates the lead's sent status, and waits 15 seconds before the next lead. |
| Reply handling | A Gmail trigger checks unread messages every five minutes. The workflow extracts the sender and message details, matches the sender's email to a lead in Google Sheets, and processes matching replies. |
| Intent and follow-up | The reply agent classifies leads as interested, requesting a meeting, raising an objection, asking a question, or not interested. It sends a follow-up in the Gmail thread and outputs a label. The workflow creates the label when needed and applies it to the thread. |
| Meeting confirmation | When a lead confirms a specific date and time, the reply agent records the confirmation and meeting details in Google Sheets. Calendar invites are handled separately. |

### Import and configure

1. Import the JSON into n8n. The exported workflow is inactive.
2. Connect Gmail, Google Sheets, and Groq credentials to the corresponding nodes.
3. Select your lead spreadsheet and tab in each Sheets node. The agents use `Name`, `Company`, `Business`, `Email`, and `Issue or Pitch` from the lead rows. Check the sent-status and meeting mappings in the update nodes.
4. Review the sender sign-offs, timezone, and trigger schedules. Run both flows with test leads and a test inbox before activating the workflow. The Gmail nodes send email when executed.
