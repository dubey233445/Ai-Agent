# Z-AI-Agent

Control Gmail, Google Calendar, Drive, Sheets, Docs, and Contacts using natural language. The app uses an LLM through the [OpenRouter API](https://openrouter.ai/); it does not require a local Ollama server.

## Features

- Natural-language requests for supported Google Workspace actions
- OpenRouter model selection in the app
- Google OAuth sign-in
- Streamlit chat interface

## Requirements

- Python 3.11 or later
- An [OpenRouter API key](https://openrouter.ai/keys)
- A Google Cloud project with OAuth credentials and the required APIs enabled

## Setup and run locally

### 1. Get a Google OAuth client secret

Follow the [Google Cloud setup](#google-cloud-setup) below, download the OAuth client JSON for a **Desktop app**, and save it as `client_secret.json` in the project root. Alternatively, upload the JSON in the app's setup screen.

### 2. Configure your OpenRouter key

Set the key in your terminal before starting the app. Do not put the key in source code or commit it to Git.

PowerShell:

```powershell
$env:OPENROUTER_API_KEY = "your-openrouter-api-key"
```

Command Prompt:

```cmd
set OPENROUTER_API_KEY=your-openrouter-api-key
```

macOS/Linux:

```bash
export OPENROUTER_API_KEY="your-openrouter-api-key"
```

The app uses `openrouter/auto` by default. To set a different default model, also set `OPENROUTER_MODEL` to an OpenRouter model ID, for example:

```powershell
$env:OPENROUTER_MODEL = "openai/gpt-4o-mini"
```

You can select an available model in the app's sidebar when OpenRouter is reachable.

### 3. Install dependencies and start the app

```bash
python -m venv .venv
```

Activate the virtual environment:

PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Command Prompt:

```cmd
.venv\Scripts\activate
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Then install and run:

```bash
python -m pip install -r requirements.txt
streamlit run ui/app.py
```

Open [http://localhost:8501](http://localhost:8501). Complete the setup flow by uploading your Google OAuth client secret, connecting your Google account, and confirming the OpenRouter connection.

## Google Cloud setup

1. Open the [Google Cloud Console](https://console.cloud.google.com/) and create or select a project.
2. Enable the APIs used by the app:
   - Gmail API
   - Google Calendar API
   - Google Drive API
   - Google Sheets API
   - Google Docs API
   - People API
3. Configure the OAuth consent screen as needed for your Google account.
4. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID**.
5. Select **Desktop app**, create the client, and download its JSON file.
6. Save the downloaded file as `client_secret.json` in the project root, or upload it when prompted by the app.

The app requests Google permissions for Gmail, Calendar, Drive, Sheets, Docs, and read-only Contacts.

## Environment variables

| Variable | Required | Default | Description |
|---|---:|---|---|
| `OPENROUTER_API_KEY` | Yes | — | API key used to authenticate requests to OpenRouter |
| `OPENROUTER_MODEL` | No | `openrouter/auto` | Default OpenRouter model ID |
| `STREAMLIT_SERVER_PORT` | No | `8501` | Streamlit port in the Docker image |

## Docker status

The current `docker-compose.yml` still defines an Ollama service and does not pass `OPENROUTER_API_KEY` to the app. Therefore, `docker-compose up` is not a ready-to-use OpenRouter deployment. For now, use the local setup above; the Docker configuration needs updating before it can be documented as an OpenRouter workflow.

## Privacy and credentials

- LLM requests are sent to OpenRouter, not processed locally. Information included in prompts or tool results may be sent to OpenRouter; review OpenRouter and the selected model provider's data policies.
- Google Workspace access uses your own OAuth credentials and is limited to the requested scopes.
- Keep `OPENROUTER_API_KEY`, `client_secret.json`, and the saved Google OAuth token private. Never commit secrets or tokens to source control.
- The Google OAuth token is stored in the running user's home directory as `.workspace_ai_token.json`.

## Example requests

```text
Show me my next 5 meetings
Find unread emails from Rahul this week
Create a calendar event tomorrow at 3pm called Team Standup
Search Drive for last quarter's report and share it with priya@company.com
Create a Google Doc called "Q2 Summary" and write a brief intro
Append a new expense row to my Expenses spreadsheet: Lunch, 450, today
```
