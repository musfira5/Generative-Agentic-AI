# 🎓 AI Student Academic Assistant

A Streamlit web app powered by the **Groq API** (free tier, open models) that helps students study.
Users sign up first, then get six AI tools.

## ✨ Features

| Tool | What it does |
|---|---|
| 🔐 **Sign up / Log in** | The first screen of the app. Accounts are required; passwords are stored as salted hashes. |
| 💬 **Chat Tutor** | Chat with an AI tutor. **Upload a PDF** and ask questions about it. Conversations are **saved**; start a **➕ New conversation** any time, switch between old ones, delete them, or download a transcript. |
| 📄 **Summarizer** | Paste text or upload a PDF. Short, detailed or bullet-point summaries (downloadable). |
| 📝 **Quiz Generator** | MCQs from a topic or your notes, instant scoring with explanations, downloadable quiz / answer key / results. |
| 🃏 **Flashcards** | Generate flip cards from a topic or notes. |
| 📅 **Study Planner** | Day-by-day schedule from your subjects, exam dates and daily hours. |
| ✍️ **Essay Helper** | Feedback on grammar, structure and clarity, without writing the essay for you. |
| 🏠 **Home dashboard** | Welcome banner, quick stats and shortcut cards. |

## 📁 Project structure

```
student-ai-assistant/
├── app.py                  # entry point: login gate, sidebar, Home page, routing
├── prompts.py              # all system prompts
├── modules/
│   ├── llm.py              # Groq client + helpers
│   ├── chat.py             # chat, saved conversations, PDF chat
│   ├── summarizer.py
│   ├── quiz.py
│   ├── flashcards.py
│   ├── planner.py
│   └── essay.py
├── utils/
│   ├── pdf_reader.py       # PDF text extraction + shared input widgets
│   ├── ui.py               # theme, CSS, banner/cards
│   ├── auth.py             # sign up / log in screen, password hashing
│   └── db.py               # SQLite: users, conversations, messages
├── .streamlit/
│   ├── config.toml         # color theme
│   └── secrets.toml.example
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## 1. Get a free Groq API key
1. Go to https://console.groq.com and sign up (free).
2. Open **API Keys** → **Create API Key** and copy it (it starts with `gsk_`).

## 2. Run locally
```bash
git clone https://github.com/<your-username>/student-ai-assistant.git
cd student-ai-assistant

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # Windows: copy .env.example .env
# open .env and paste your key:  GROQ_API_KEY=gsk_...

streamlit run app.py
```
The app opens on the **Sign up** screen. Create an account and you're in. Locally, accounts and chats
are stored in `data/app.db` (created automatically and ignored by Git).

## 3. Push to GitHub
Create an empty repository on github.com first, then:
```bash
git init
git add .
git commit -m "AI Student Assistant with accounts, saved chats and PDF chat"
git branch -M main
git remote add origin https://github.com/<your-username>/student-ai-assistant.git
git push -u origin main
```
`.env`, `.streamlit/secrets.toml` and `data/` are in `.gitignore`, so your key and user accounts are never uploaded.

## 4. Deploy free on Streamlit Community Cloud
1. Go to https://share.streamlit.io and sign in with GitHub.
2. Click **Create app**, choose your repo, branch `main`, main file `app.py`.
3. Open **Advanced settings**, choose **Python 3.12**, and under **Secrets** paste:
   ```toml
   GROQ_API_KEY = "gsk_your_real_key_here"
   ```
   (keep the quotes, and use straight `"` quotes, not curly ones)
4. Click **Deploy**.

## 🔐 How accounts and saved chats work (please read)

- **Passwords** are never stored in plain text. Each one is salted and hashed (PBKDF2-HMAC-SHA256, 200,000 rounds).
- Each user can only see **their own** conversations.
- After 5 wrong passwords in a row, login is paused for 60 seconds.
- Everything is stored in a local SQLite file (`data/app.db`).

**Limitations of this simple setup:**
1. **Data may be erased on Streamlit Community Cloud.** The app's disk is temporary: accounts and chats can
   disappear when the app restarts, goes to sleep or is redeployed. It is fine for a demo or class project.
   For permanent storage, move `utils/db.py` to an external database (for example **Supabase** or **Neon**, both have free tiers).
2. **Refreshing the page logs you out.** Login lives in the browser session only.
3. There is **no email verification and no "forgot password"** feature.
4. For a real production app, use a proven login system (Streamlit's built-in `st.login()` with Google, Supabase Auth, Firebase Auth, etc.).

## 📎 Chatting with a PDF
1. Open **Chat Tutor** and expand **📎 Attach a PDF to chat about it**.
2. Upload a PDF, then ask questions like *"Summarize this document"* or *"Explain the second section"*.
3. The PDF stays attached to that conversation. Click **✖ Remove** to detach it, or **➕ New** to start a fresh chat.

Notes: only PDFs with selectable text work (not scanned images), and only the first 12,000 characters are sent
to the AI to stay within free-tier limits.

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| **"No Groq API key found"** on Streamlit Cloud | Secrets must look exactly like `GROQ_API_KEY = "gsk_..."`. Save, then **Manage app → ⋮ → Reboot app**. |
| **"Error installing requirements"** | `requirements.txt` must be in the repo root with only package names, one per line. Choose Python 3.12 when creating the app. |
| **`No module named 'utils.ui'` / `utils.auth` / `utils.db`** | These files are missing from your repo. Make sure `utils/ui.py`, `utils/auth.py` and `utils/db.py` are all uploaded. |
| **Rate limit message** | Free Groq limits were hit. Wait a minute or choose another model in the sidebar. |
| **A model stops working** | Groq renames models over time. Edit `AVAILABLE_MODELS` in `modules/llm.py` (see https://console.groq.com/docs/models). |
| **My account disappeared** | Streamlit Cloud restarted and erased the temporary database. See the limitations above. |

## 🎨 Customizing
- **Colors:** edit `--c1`, `--c2`, `--c3` at the top of the CSS in `utils/ui.py`, and the theme in `.streamlit/config.toml`.
- **Models:** edit `AVAILABLE_MODELS` in `modules/llm.py`.
- **Tutor personality:** edit `CHAT_SYSTEM` in `prompts.py`.

## 🚀 Ideas for future improvements
1. Permanent cloud database and real authentication (Supabase).
2. OCR for scanned PDFs, and retrieval (RAG) so very long PDFs can be searched fully.
3. Progress tracking: quiz score history, spaced-repetition flashcards, and study streaks.
