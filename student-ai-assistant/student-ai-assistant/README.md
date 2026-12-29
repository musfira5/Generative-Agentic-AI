# 🎓 AI Student Academic Assistant

A Streamlit web app powered by the **Groq API** (free tier, open models) with six tools:
Chat Tutor, Summarizer, Quiz Generator, Flashcards, Study Planner and Essay Helper.

## 1. Get a free Groq API key
1. Go to https://console.groq.com and sign up (free).
2. Open **API Keys** → **Create API Key** and copy it.

## 2. Run locally
```bash
git clone https://github.com/<your-username>/student-ai-assistant.git
cd student-ai-assistant

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # Windows: copy .env.example .env
# open .env and paste your key: GROQ_API_KEY=gsk_...

streamlit run app.py
```

## 3. Push to GitHub
```bash
cd student-ai-assistant
git init
git add .
git commit -m "Initial commit: AI Student Academic Assistant"
git branch -M main
git remote add origin https://github.com/<your-username>/student-ai-assistant.git
git push -u origin main
```
Create the empty repo on github.com first. `.env` is in `.gitignore`, so your key stays private.

## 4. Deploy free on Streamlit Community Cloud
1. Go to https://share.streamlit.io and sign in with GitHub.
2. Click **Create app**, pick your repo, branch `main`, main file `app.py`.
3. Open **Advanced settings → Secrets** and paste:
   ```toml
   GROQ_API_KEY = "your_groq_api_key_here"
   ```
4. Click **Deploy**.

## Notes
- If a model stops working, pick another in the sidebar or update the list in `modules/llm.py`
  (see https://console.groq.com/docs/models).
- Long texts are capped at 15,000 characters to fit free-tier limits.
- Scanned PDFs (images) are not supported, only PDFs with selectable text.

## Ideas for future improvements
1. Save chat history, quizzes and study plans per user (login + SQLite/Supabase).
2. Add OCR for scanned PDFs and chat-with-your-PDF using embeddings (RAG).
3. Track quiz scores over time with progress charts and spaced-repetition flashcards.
