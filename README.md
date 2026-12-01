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
