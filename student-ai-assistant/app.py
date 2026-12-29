"""AI Student Academic Assistant - main Streamlit app.

Run locally:  streamlit run app.py
"""
import streamlit as st

from modules import chat, essay, flashcards, planner, quiz, summarizer
from modules.llm import AVAILABLE_MODELS, get_api_key

st.set_page_config(page_title="AI Student Assistant", page_icon="🎓", layout="wide")

# Small style tweaks for a cleaner look
st.markdown(
    """
    <style>
    .block-container {padding-top: 2rem; max-width: 950px;}
    .stButton > button {border-radius: 10px;}
    footer {visibility: hidden;}
    </style>
    """,
    unsafe_allow_html=True,
)

PAGES = {
    "💬 Chat Tutor": chat,
    "📄 Summarizer": summarizer,
    "📝 Quiz Generator": quiz,
    "🃏 Flashcards": flashcards,
    "📅 Study Planner": planner,
    "✍️ Essay Helper": essay,
}

# ---------- Sidebar ----------
with st.sidebar:
    st.title("🎓 Study Assistant")
    page = st.radio("Navigate", list(PAGES), label_visibility="collapsed")
    st.divider()
    model = st.selectbox("AI model (Groq)", AVAILABLE_MODELS)
    st.caption("🟢 API key found" if get_api_key() else "🔴 No API key")
    with st.expander("ℹ️ About"):
        st.write(
            "An AI-powered study helper built with Streamlit and the Groq API. "
            "AI can make mistakes, so double-check important facts."
        )

# ---------- Main area ----------
if not get_api_key():
    st.error("No Groq API key found.")
    st.markdown(
        "- **Locally:** copy `.env.example` to `.env` and add `GROQ_API_KEY=...`\n"
        "- **Streamlit Cloud:** add `GROQ_API_KEY` under *App settings → Secrets*\n"
        "- Get a free key at https://console.groq.com"
    )
    st.stop()

PAGES[page].render(model)
