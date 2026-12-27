# Research Desk

A single CrewAI agent that searches DuckDuckGo and writes a report with Gemini.

## Run on your computer (Python 3.12)

    python -m venv venv
    venv\Scripts\activate          # Mac/Linux: source venv/bin/activate
    pip install -r requirements.txt

Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`, paste your key, then:

    streamlit run app.py

## Deploy
Push to GitHub, create an app on share.streamlit.io with `app.py`,
choose Python 3.12 in Advanced settings, and paste your key in Secrets.
