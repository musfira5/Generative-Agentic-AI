"""AI Student Academic Assistant - main Streamlit app.

Run locally:  streamlit run app.py
"""
import streamlit as st

from modules import chat, essay, flashcards, planner, quiz, summarizer
from modules.llm import AVAILABLE_MODELS, get_api_key
from utils.ui import feature_card, hero, inject_css

st.set_page_config(page_title="AI Student Assistant", page_icon="🎓", layout="wide")
inject_css()

HOME = "🏠 Home"

# (sidebar label, icon, card title, card description, module)
FEATURES = [
    ("💬 Chat Tutor", "💬", "Chat Tutor", "Ask anything and get simple, step-by-step explanations.", chat),
    ("📄 Summarizer", "📄", "Summarizer", "Paste text or upload a PDF and get a short or detailed summary.", summarizer),
    ("📝 Quiz Generator", "📝", "Quiz Generator", "Create multiple-choice quizzes and get scored instantly.", quiz),
    ("🃏 Flashcards", "🃏", "Flashcards", "Turn any topic or notes into flip cards for revision.", flashcards),
    ("📅 Study Planner", "📅", "Study Planner", "Get a day-by-day plan based on your exam dates.", planner),
    ("✍️ Essay Helper", "✍️", "Essay Helper", "Get feedback on grammar, structure and clarity.", essay),
]


def go(page: str):
    """Button callback: jump to another page."""
    st.session_state.nav = page


def home(model=None):
    hero(
        "AI Student Academic Assistant",
        "Your all-in-one study buddy: learn faster, revise smarter and write better.",
        badge="⚡ Powered by Groq",
    )

    ss = st.session_state
    m1, m2, m3 = st.columns(3)
    m1.metric("Chat messages", len(ss.get("chat_history", [])))
    m2.metric("Quiz questions ready", len(ss.get("quiz") or []))
    m3.metric("Flashcards ready", len(ss.get("cards", [])))

    st.markdown("### What would you like to do?")
    for start in range(0, len(FEATURES), 3):
        cols = st.columns(3)
        for col, (label, icon, title, desc, _) in zip(cols, FEATURES[start:start + 3]):
            with col:
                feature_card(icon, title, desc)
                st.button("Open →", key=f"open_{title}", on_click=go, args=(label,))

    st.caption("💡 AI can make mistakes, so double-check important facts.")


PAGES = {HOME: home}
PAGES.update({label: mod.render for label, _, _, _, mod in FEATURES})

# ---------- Sidebar ----------
st.session_state.setdefault("nav", HOME)
with st.sidebar:
    st.title("🎓 Study Assistant")
    page = st.radio("Navigate", list(PAGES), key="nav", label_visibility="collapsed")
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

PAGES[page](model)
