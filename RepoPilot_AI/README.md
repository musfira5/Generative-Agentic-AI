# RepoPilot AI — GitHub Repository Analyst Agent

RepoPilot AI is a Streamlit dashboard that inspects **public GitHub repositories** using three real GitHub REST API tools and a CrewAI agent powered by Google's Gemini API.

## Features

- Repository name, description, owner, stars, forks and open issues.
- Programming language byte counts and calculated usage percentages.
- Fetches and Base64-decodes the repository README.
- Gemini-powered technical overview and follow-up chat.
- Agent Activity panel showing GitHub tool calls and agent/retry events.
- Short-term conversation memory in Streamlit session state.
- Optional MongoDB Atlas storage for previously analyzed repositories.
- No GitHub token is required for public repositories.

## Project files

```text
RepoPilot_AI/
├── app.py
├── agent.py
├── tools.py
├── github_client.py
├── memory_store.py
├── requirements.txt
└── README.md
```

## Run locally (Python 3.12)

1. Install Python 3.12.
2. Download and extract this project.
3. Open a terminal in the extracted `RepoPilot_AI` folder.
4. Create and activate a virtual environment:

   **Windows PowerShell**
   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

   **macOS/Linux**
   ```bash
   python3.12 -m venv .venv
   source .venv/bin/activate
   ```

5. Install packages:
   ```bash
   pip install -r requirements.txt
   ```
6. Start the app:
   ```bash
   streamlit run app.py
   ```

## Gemini API key

1. Open [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Create or copy a Gemini API key.
3. Paste it into the **Gemini API key** field in the app sidebar.

The key is kept in Streamlit session state for the active session and passed to CrewAI at runtime. The app also reads `GEMINI_API_KEY` from Streamlit secrets or the environment as a default. Do not commit API keys to GitHub.

For a shared deployment, configure this in Streamlit Cloud → App settings → Secrets:

```toml
GEMINI_API_KEY = "your-key"
```

Never publish the actual key. A non-empty key is accepted in the UI; the first Gemini request performs the practical provider-side validation.

## Optional MongoDB Atlas long-term memory

1. Create a free MongoDB Atlas cluster.
2. Create a database user and allow network access from your deployment environment.
3. Copy the connection URI.
4. Paste it into **MongoDB Atlas URI (optional)** in the sidebar.

Without MongoDB, the app continues to work using session memory only. MongoDB stores repository history by session user key; it does not store chat transcripts. In this starter version, the session user key is local to the browser session. Add authentication and a stable user identifier before using it as multi-user production memory.

## Deploy with GitHub + Streamlit Community Cloud (browser-only)

1. Sign in to [GitHub](https://github.com/) and create a new **public** repository, for example `RepoPilot-AI`.
2. Extract `RepoPilot_AI.zip` on your computer.
3. Open the new GitHub repository in your browser.
4. Select **Add file → Upload files**.
5. Upload the seven files from the extracted folder. Make sure `app.py` is at the repository root, not inside an extra nested folder.
6. Select **Commit changes**.
7. Open [Streamlit Community Cloud](https://share.streamlit.io/) and sign in with GitHub.
8. Select **Create app**, choose your repository and branch, and set the main file path to `app.py`.
9. In **Advanced settings**, choose **Python 3.12**, then deploy.
10. Open the deployed app and enter your Gemini API key in the sidebar. Alternatively, configure `GEMINI_API_KEY` in the app's **Settings → Secrets** and update the key resolution in `app.py` as described above.

Official guide: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app

## API behavior and limitations

- GitHub endpoints used:
  - `GET /repos/{owner}/{repo}`
  - `GET /repos/{owner}/{repo}/languages`
  - `GET /repos/{owner}/{repo}/readme`
- These endpoints are public for public repositories and are called without a GitHub token. Unauthenticated GitHub rate limits still apply.
- The README is capped at 45,000 characters when fetched and 18,000 characters in the UI preview. This keeps requests and prompts manageable.
- Gemini model availability, quota and regional access can vary. The configured model order is Gemini 3.8 Flash, Gemini 3.5 Flash-Lite, then Gemini 4 Hydrogen. The agent retries transient HTTP 429/503-style errors with exponential backoff and attempts these fallback model IDs.
- The language chart reflects GitHub's byte-count language endpoint; it is not a measure of runtime execution or importance.
- Repository information and README data are live GitHub results. The LLM-generated explanation can still make mistakes; verify critical technical decisions against source code.

## Security notes

- Never hardcode or commit Gemini keys, MongoDB URIs or other credentials.
- Use HTTPS and Streamlit secrets for deployed credentials.
- MongoDB is optional. If enabled, restrict database network access and credentials.
- This is a starter application, not a fully authenticated multi-tenant production service.

## Validation

The delivered archive is checked for the seven required root-level files, Python syntax, ZIP integrity and expected module imports. External API integrations require live credentials/network access and are not represented as live-tested.
