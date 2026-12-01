# Inbox Assistant

A Streamlit chatbot for searching a sample inbox, reading and summarizing messages, and drafting editable replies. The demo uses a rule-based chat interface and sample data. No API keys are required. Opening a draft launches the user's email client.

## Run locally

Use Python 3.12.

```sh
python -m pip install -r requirements.txt
streamlit run streamlit_app.py
```

Try `Show unread emails`, `Search invoice`, `Summarize inbox`, `Read email #1`, or `Draft reply #2`. A reply without an ID uses the last email opened or the sole result of a search.

## Streamlit Community Cloud

In [Streamlit Community Cloud](https://share.streamlit.io/), create an app from this repository. Select branch `main`, main file `streamlit_app.py`, and Python 3.12 in Advanced settings. For a private repository, the signed-in account must grant Streamlit access to the repository.

The Streamlit process calls FastAPI through HTTPX's in-process ASGI transport. FastAPI calls FastMCP through its in-memory client. The deployment needs only Streamlit's web port.

## Run the API or MCP server independently

```sh
uvicorn api:app
python mail_tools.py
```

The standalone FastAPI service exposes `/docs`, `GET /health`, and `POST /chat`. The MCP server uses stdio and exposes `search_inbox`, `read_email`, and `draft_reply`.

## Connect real Gmail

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
