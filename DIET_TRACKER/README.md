# 🥗 Diet & Fitness Tracker

A Streamlit app to track calories, food, exercise, water, weight and BMI, with an AI food lookup and AI coach powered by the **Groq API (free tier)**.

## Features
Profile + BMI/BMR/TDEE/calorie target • Food log (edit/delete) • AI food lookup (JSON) • Exercise log (MET) • Water tracker • Weight trend • Dashboard charts & streak • AI coach chat • CSV export

## Project structure
```
app.py
modules/ database.py  calculations.py  ai_helper.py  charts.py
requirements.txt
.streamlit/secrets.toml.example
```

## 1. Run locally
```bash
git clone <your-repo-url> && cd diet-tracker
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Get a free Groq API key
1. Go to https://console.groq.com and sign up (free).
2. Open **API Keys** → **Create API Key** → copy it.
3. Provide it in ONE of these ways:
   - Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste the key, or
   - Create a `.env` file containing `GROQ_API_KEY=gsk_...`

Then start the app:
```bash
streamlit run app.py
```

Models are configured in `modules/ai_helper.py` (`MODELS`). Check https://console.groq.com/docs/models if a model gets retired.

## 3. Push to GitHub
```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<you>/diet-tracker.git
git push -u origin main
```
`.gitignore` already excludes your key and database. Double-check `secrets.toml` is NOT committed.

## 4. Deploy on Streamlit Community Cloud
1. Go to https://share.streamlit.io and sign in with GitHub.
2. Click **Create app** → pick your repo, branch `main`, main file `app.py`.
3. Open **Advanced settings → Secrets** and paste:
   ```toml
   GROQ_API_KEY = "gsk_your_key_here"
   ```
4. Click **Deploy**.

> ⚠️ Community Cloud storage is temporary, so the SQLite database can reset when the app restarts or redeploys. Use the CSV export to back up, or switch `database.py` to a hosted free DB (e.g. Supabase) for permanent storage.

## Disclaimer
This app gives general wellness estimates and is **not medical advice**.
