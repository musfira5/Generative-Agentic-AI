
"""AI Student Academic Assistant - single-file version.

Features: Chat Tutor, Summarizer, Quiz Generator, Flashcards, Study Planner, Essay Helper.
Run locally:  streamlit run app.py
Key: Streamlit Secrets  ->  GROQ_API_KEY = "gsk_..."   (or env variable locally)
"""
import datetime as dt
import io
import json
import os
import random
import re

import pandas as pd
import streamlit as st
from groq import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    Groq,
    RateLimitError,
)
from pypdf import PdfReader

# =====================================================================
# PAGE SETUP
# =====================================================================
st.set_page_config(page_title="AI Student Assistant", page_icon="🎓", layout="wide")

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

# =====================================================================
# SETTINGS
# =====================================================================
AVAILABLE_MODELS = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "llama-3.1-8b-instant",
]
MAX_CHARS = 15000      # cap on text sent to the model (free-tier limits)
MAX_HISTORY = 20       # chat messages remembered

# =====================================================================
# PROMPTS
# =====================================================================
CHAT_SYSTEM = """You are a friendly, patient academic tutor for students.
- Explain concepts simply, step by step, with short examples or analogies.
- Use Markdown (headings, bullet points, code blocks).
- If the question is unclear, ask one short clarifying question.
- Encourage understanding: end with a quick check question when helpful.
- Be honest: if you are not sure, say so instead of guessing."""

SUMMARY_SYSTEM = """You are an expert summarizer for students.
Summarize ONLY what is in the provided text. Do not add outside facts.
Keep key terms, definitions, names, dates and numbers accurate."""

SUMMARY_STYLES = {
    "Short": "Write a short summary in 2-4 sentences.",
    "Detailed": "Write a detailed summary with Markdown headings for each main section, "
                "covering all important points, definitions and examples.",
    "Bullet points": "Write the summary as clear bullet points grouped under short bold "
                     "headings. Keep each bullet to one line.",
}

QUIZ_SYSTEM = """You are a university exam writer.
Create multiple-choice questions from the source material (a topic name or study notes).
Rules:
- Each question has exactly 4 options and exactly ONE correct answer.
- Make wrong options plausible. Vary the position of the correct answer.
- Give a short explanation of why the answer is correct.
Return ONLY valid JSON (no Markdown, no code fences, no extra text) in this format:
[
  {"question": "...", "options": ["...", "...", "...", "..."], "answer_index": 0, "explanation": "..."}
]
"answer_index" is the 0-based index of the correct option."""

FLASHCARD_SYSTEM = """You create study flashcards from the source material (a topic name or study notes).
Each card has a short question or term on the front and a clear, concise answer on the back.
Return ONLY valid JSON (no Markdown, no code fences, no extra text) in this format:
[
  {"front": "...", "back": "..."}
]"""

PLANNER_SYSTEM = """You are a study coach who builds realistic study schedules.
- Use only the days between today and each exam date.
- Never exceed the daily study hours given.
- Give harder subjects more time, and schedule revision days before each exam.
- Add short breaks and one lighter day per week.
- Format with Markdown: a heading per day (with date), then a bullet list like
  '- 1h Mathematics: Chapter 3 practice problems'.
- If the plan is longer than 21 days, give a day-by-day plan for the first 14 days
  and a week-by-week outline for the rest.
- End with 3 short study tips."""

ESSAY_SYSTEM = """You are a supportive writing coach. You give FEEDBACK, you do NOT write the
student's work for them.
- Never rewrite the whole text or write missing paragraphs.
- You may show short example fixes (one sentence at a time) to illustrate a point.
Structure your answer in Markdown with these sections:
1. **Overall impression** (2-3 sentences)
2. **Grammar & spelling** (list specific issues with a quoted snippet and the fix)
3. **Structure & organization** (intro, flow, paragraphs, conclusion)
4. **Clarity & style** (wordiness, tone, vocabulary)
5. **Top 3 things to improve next**
6. **Estimated level** (e.g. 7/10) with one sentence of reasoning"""

# =====================================================================
# GROQ HELPERS
# =====================================================================
class LLMError(Exception):
    """An error with a message that is safe to show to the student."""


def secret_names():
    """Names of keys found in Streamlit Secrets (values are never shown)."""
    try:
        return list(st.secrets.keys())
    except Exception:
        return []


def get_api_key():
    """Find the key in Streamlit Secrets (any capitalization), then in env variables."""
    try:
        for name in st.secrets.keys():
            if str(name).strip().upper() == "GROQ_API_KEY":
                value = str(st.secrets[name]).strip().strip('"').strip("'")
                if value:
                    return value
    except Exception:
        pass
    value = os.getenv("GROQ_API_KEY", "").strip().strip('"').strip("'")
    return value or None


@st.cache_resource(show_spinner=False)
def _make_client(api_key):
    return Groq(api_key=api_key)


def get_client():
    key = get_api_key()
    if not key:
        raise LLMError("No Groq API key found. Add GROQ_API_KEY to Streamlit Secrets.")
    return _make_client(key)


def friendly_error(err):
    if isinstance(err, AuthenticationError):
        return "Your Groq API key is invalid. Please create a new one and update Secrets."
    if isinstance(err, RateLimitError):
        return "Rate limit reached (free tier). Wait a minute, or pick another model in the sidebar."
    if isinstance(err, APIConnectionError):
        return "Could not connect to Groq. Check your internet connection."
    if isinstance(err, APIStatusError):
        return f"Groq returned an error (code {err.status_code}). Try another model from the sidebar."
    return f"Something went wrong: {err}"


def ask(system, user, model, temperature=0.4, max_tokens=4096):
    """One system prompt + one user message -> full reply text."""
    try:
        resp = get_client().chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return (resp.choices[0].message.content or "").strip()
    except LLMError:
        raise
    except Exception as e:
        raise LLMError(friendly_error(e)) from e


def stream_chat(messages, model, temperature=0.5, max_tokens=4096):
    """Yield the reply piece by piece (used with st.write_stream)."""
    try:
        stream = get_client().chat.completions.create(
            model=model, messages=messages, temperature=temperature,
            max_tokens=max_tokens, stream=True,
        )
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
    except LLMError:
        raise
    except Exception as e:
        raise LLMError(friendly_error(e)) from e


def extract_json(text):
    """Parse JSON even if wrapped in ```json fences or surrounded by extra text."""
    text = re.sub(r"```(?:json)?", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    starts = [i for i in (text.find("["), text.find("{")) if i != -1]
    if not starts:
        raise ValueError("No JSON found in the reply")
    end = max(text.rfind("]"), text.rfind("}"))
    return json.loads(text[min(starts): end + 1])


def ask_json(system, user, model, validator, retries=2):
    """Ask for JSON, validate it, and retry with feedback if invalid."""
    prompt = user
    for _ in range(retries + 1):
        raw = ask(system, prompt, model, temperature=0.3)
        try:
            return validator(extract_json(raw))
        except (ValueError, KeyError, TypeError) as e:
            prompt = (f"{user}\n\nYour previous reply was invalid ({e}). "
                      "Return ONLY valid JSON in exactly the requested format.")
    raise LLMError("The AI returned an invalid format several times. Please try again.")

# =====================================================================
# PDF + INPUT HELPERS
# =====================================================================
@st.cache_data(show_spinner=False)
def extract_pdf_text(data):
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            reader.decrypt("")
        text = "\n".join((p.extract_text() or "") for p in reader.pages).strip()
    except Exception as e:
        raise ValueError("Could not read this PDF. It may be corrupted or password-protected.") from e
    if not text:
        raise ValueError("No text found in this PDF (scanned images are not supported).")
    return text


def get_text_from_user(key, height=220):
    """Tabs for pasting text or uploading a PDF. Uploaded PDF wins if both are given."""
    tab_paste, tab_pdf = st.tabs(["✍️ Paste text", "📄 Upload PDF"])
    with tab_paste:
        pasted = st.text_area("Paste your text or notes", height=height, key=f"{key}_text")
    with tab_pdf:
        pdf = st.file_uploader("Upload a PDF", type=["pdf"], key=f"{key}_pdf")

    text = ""
    if pdf is not None:
        try:
            with st.spinner("Reading PDF..."):
                text = extract_pdf_text(pdf.getvalue())
            st.caption(f"📄 Using uploaded PDF: **{pdf.name}**")
        except ValueError as e:
            st.error(str(e))
    if not text:
        text = pasted.strip()
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS]
        st.info(f"Your text is long, so only the first {MAX_CHARS:,} characters will be used.")
    return text


def get_topic_or_notes(key):
    """Choose a topic or your own notes. Returns '' if nothing was entered."""
    mode = st.radio("Create from", ["A topic", "My notes / PDF"], horizontal=True, key=f"{key}_mode")
    if mode == "A topic":
        topic = st.text_input("Topic", placeholder="e.g. Photosynthesis, World War II, Binary trees",
                              key=f"{key}_topic")
        return f"Topic: {topic.strip()}" if topic.strip() else ""
    return get_text_from_user(key)

# =====================================================================
# PAGE 1: CHAT TUTOR
# =====================================================================
def page_chat(model):
    st.header("💬 Chat Tutor")
    st.caption("Ask me to explain any topic. I remember our conversation.")
    history = st.session_state.setdefault("chat_history", [])

    if st.button("🗑️ Clear conversation"):
        st.session_state.chat_history = []
        st.rerun()

    if not history:
        st.info("Try: *Explain recursion like I'm 12* or *Difference between mitosis and meiosis?*")

    for msg in history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if prompt := st.chat_input("Ask a question..."):
        history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        messages = [{"role": "system", "content": CHAT_SYSTEM}] + history[-MAX_HISTORY:]
        with st.chat_message("assistant"):
            try:
                reply = st.write_stream(stream_chat(messages, model))
            except LLMError as e:
                st.error(str(e))
                history.pop()
                return
        history.append({"role": "assistant", "content": reply})

# =====================================================================
# PAGE 2: SUMMARIZER
# =====================================================================
def page_summarizer(model):
    st.header("📄 Summarizer")
    st.caption("Turn long text or PDFs into a quick summary.")
    text = get_text_from_user("sum")
    style = st.radio("Summary style", list(SUMMARY_STYLES), horizontal=True)

    if st.button("Summarize", type="primary"):
        if not text:
            st.warning("Please paste some text or upload a PDF first.")
            return
        try:
            with st.spinner("Summarizing..."):
                msg = f"{SUMMARY_STYLES[style]}\n\nTEXT:\n{text}"
                st.session_state.summary = ask(SUMMARY_SYSTEM, msg, model, temperature=0.3)
        except LLMError as e:
            st.error(str(e))

    if st.session_state.get("summary"):
        st.subheader("Summary")
        st.markdown(st.session_state.summary)
        st.download_button("⬇️ Download summary", st.session_state.summary, file_name="summary.md")

# =====================================================================
# PAGE 3: QUIZ GENERATOR
# =====================================================================
def validate_quiz(data):
    if isinstance(data, dict):
        data = data.get("questions", [])
    if not isinstance(data, list) or not data:
        raise ValueError("expected a non-empty list of questions")
    clean = []
    for item in data:
        options = [str(o).strip() for o in item["options"]]
        answer = int(item["answer_index"])
        if len(options) != 4 or not 0 <= answer < 4:
            raise ValueError("each question needs 4 options and a valid answer_index")
        clean.append({
            "question": str(item["question"]).strip(),
            "options": options,
            "answer_index": answer,
            "explanation": str(item.get("explanation", "")).strip(),
        })
    return clean


def quiz_form():
    ss = st.session_state
    ver = ss.quiz_version
    with st.form(f"quiz_form_{ver}"):
        for i, q in enumerate(ss.quiz):
            st.markdown(f"**Q{i + 1}. {q['question']}**")
            st.radio("Choose an answer", [0, 1, 2, 3], index=None,
                     format_func=lambda k, q=q: q["options"][k],
                     key=f"quiz_{ver}_{i}", label_visibility="collapsed")
        submitted = st.form_submit_button("Submit answers", type="primary")
    if submitted:
        ss.quiz_answers = {i: ss.get(f"quiz_{ver}_{i}") for i in range(len(ss.quiz))}
        ss.quiz_submitted = True
        st.rerun()


def quiz_results():
    ss = st.session_state
    quiz, answers = ss.quiz, ss.quiz_answers
    score = sum(1 for i, q in enumerate(quiz) if answers.get(i) == q["answer_index"])
    st.subheader(f"Your score: {score} / {len(quiz)}")
    st.progress(score / len(quiz))

    for i, q in enumerate(quiz):
        chosen, correct = answers.get(i), q["answer_index"]
        st.markdown(f"**Q{i + 1}. {q['question']}**")
        if chosen == correct:
            st.success(f"✅ Correct: {q['options'][correct]}")
        else:
            mine = q["options"][chosen] if chosen is not None else "No answer"
            st.error(f"❌ Your answer: {mine}\n\n✔️ Correct answer: {q['options'][correct]}")
        if q["explanation"]:
            st.caption(f"💡 {q['explanation']}")

    if st.button("🔁 Retake this quiz"):
        ss.quiz_submitted = False
        ss.quiz_version += 1
        st.rerun()


def page_quiz(model):
    st.header("📝 Quiz Generator")
    ss = st.session_state
    ss.setdefault("quiz", None)
    ss.setdefault("quiz_submitted", False)
    ss.setdefault("quiz_answers", {})
    ss.setdefault("quiz_version", 0)

    source = get_topic_or_notes("quiz")
    c1, c2 = st.columns(2)
    n = c1.slider("Number of questions", 3, 10, 5)
    difficulty = c2.select_slider("Difficulty", ["Easy", "Medium", "Hard"], value="Medium")

    if st.button("Generate quiz", type="primary"):
        if not source:
            st.warning("Please enter a topic or provide some notes first.")
        else:
            try:
                with st.spinner("Writing your quiz..."):
                    msg = f"Create {n} {difficulty} multiple-choice questions.\n\nSOURCE:\n{source}"
                    ss.quiz = ask_json(QUIZ_SYSTEM, msg, model, validate_quiz)
                ss.quiz_submitted = False
                ss.quiz_answers = {}
                ss.quiz_version += 1
            except LLMError as e:
                st.error(str(e))

    if ss.quiz:
        st.divider()
        if ss.quiz_submitted:
            quiz_results()
        else:
            quiz_form()

# =====================================================================
# PAGE 4: FLASHCARDS
# =====================================================================
def validate_cards(data):
    if isinstance(data, dict):
        data = data.get("flashcards", data.get("cards", []))
    if not isinstance(data, list) or not data:
        raise ValueError("expected a non-empty list of cards")
    cards = [{"front": str(c["front"]).strip(), "back": str(c["back"]).strip()} for c in data]
    if any(not c["front"] or not c["back"] for c in cards):
        raise ValueError("cards must have text on both sides")
    return cards


def card_flip():
    st.session_state.card_flipped = not st.session_state.card_flipped


def card_go(step):
    ss = st.session_state
    ss.card_idx = (ss.card_idx + step) % len(ss.cards)
    ss.card_flipped = False


def card_shuffle():
    random.shuffle(st.session_state.cards)
    st.session_state.card_idx = 0
    st.session_state.card_flipped = False


def page_flashcards(model):
    st.header("🃏 Flashcards")
    ss = st.session_state
    ss.setdefault("cards", [])
    ss.setdefault("card_idx", 0)
    ss.setdefault("card_flipped", False)

    source = get_topic_or_notes("flash")
    n = st.slider("Number of cards", 5, 20, 10)

    if st.button("Generate flashcards", type="primary"):
        if not source:
            st.warning("Please enter a topic or provide some notes first.")
        else:
            try:
                with st.spinner("Creating flashcards..."):
                    msg = f"Create {n} flashcards.\n\nSOURCE:\n{source}"
                    ss.cards = ask_json(FLASHCARD_SYSTEM, msg, model, validate_cards)
                ss.card_idx, ss.card_flipped = 0, False
            except LLMError as e:
                st.error(str(e))

    if ss.cards:
        st.divider()
        card = ss.cards[ss.card_idx]
        st.caption(f"Card {ss.card_idx + 1} of {len(ss.cards)}")
        with st.container(border=True):
            if ss.card_flipped:
                st.markdown("##### Answer")
                st.markdown(f"### {card['back']}")
            else:
                st.markdown("##### Question")
                st.markdown(f"### {card['front']}")

        b1, b2, b3, b4 = st.columns(4)
        b1.button("⬅️ Previous", on_click=card_go, args=(-1,))
        b2.button("🔄 Flip", on_click=card_flip, type="primary")
        b3.button("Next ➡️", on_click=card_go, args=(1,))
        b4.button("🔀 Shuffle", on_click=card_shuffle)

# =====================================================================
# PAGE 5: STUDY PLANNER
# =====================================================================
def page_planner(model):
    st.header("📅 Study Planner")
    st.caption("Add your subjects and exam dates (use the + row to add more).")
    ss = st.session_state
    today = dt.date.today()

    if "planner_base" not in ss:
        ss.planner_base = pd.DataFrame({
            "Subject": ["Mathematics", "Physics"],
            "Exam date": [today + dt.timedelta(days=10), today + dt.timedelta(days=17)],
            "Difficulty": ["Medium", "Hard"],
        })

    table = st.data_editor(
        ss.planner_base, num_rows="dynamic", key="planner_table",
        column_config={
            "Subject": st.column_config.TextColumn("Subject", required=True),
            "Exam date": st.column_config.DateColumn("Exam date", min_value=today, required=True),
            "Difficulty": st.column_config.SelectboxColumn("Difficulty", options=["Easy", "Medium", "Hard"]),
        },
    )
    hours = st.slider("Study hours available per day", 1, 12, 3)
    notes = st.text_input("Anything else? (optional)", placeholder="e.g. weak in calculus, free on Sundays")

    if st.button("Create my plan", type="primary"):
        lines = []
        for _, row in table.iterrows():
            subject = str(row["Subject"]).strip() if pd.notna(row["Subject"]) else ""
            if not subject or pd.isna(row["Exam date"]):
                continue
            exam = pd.to_datetime(row["Exam date"]).date()
            if exam < today:
                st.warning(f"Skipped {subject}: the exam date is in the past.")
                continue
            diff = row["Difficulty"] if pd.notna(row["Difficulty"]) else "Medium"
            lines.append(f"- {subject}: exam on {exam.isoformat()} ({diff} difficulty)")

        if not lines:
            st.warning("Please add at least one subject with a future exam date.")
            return
        try:
            with st.spinner("Building your schedule..."):
                msg = (f"Today is {today.isoformat()}.\nDaily study hours: {hours}\nSubjects:\n"
                       + "\n".join(lines) + f"\nExtra notes: {notes or 'none'}")
                ss.study_plan = ask(PLANNER_SYSTEM, msg, model, temperature=0.4, max_tokens=6000)
        except LLMError as e:
            st.error(str(e))

    if ss.get("study_plan"):
        st.divider()
        st.markdown(ss.study_plan)
        st.download_button("⬇️ Download plan", ss.study_plan, file_name="study_plan.md")

# =====================================================================
# PAGE 6: ESSAY HELPER
# =====================================================================
def page_essay(model):
    st.header("✍️ Essay & Assignment Helper")
    st.caption("Get feedback on your writing. I won't write it for you - you stay in charge!")

    kind = st.selectbox("What are you writing?", ["Essay", "Assignment answer", "Report", "Other"])
    text = st.text_area("Paste your draft here", height=300)
    st.caption(f"Words: {len(text.split())}")

    if st.button("Get feedback", type="primary"):
        text = text.strip()
        if len(text.split()) < 20:
            st.warning("Please paste at least a few sentences (20+ words).")
            return
        if len(text) > MAX_CHARS:
            text = text[:MAX_CHARS]
            st.info("Your draft is long, so only the first part was reviewed.")
        try:
            with st.spinner("Reading your draft..."):
                st.session_state.essay_feedback = ask(
                    ESSAY_SYSTEM, f"Type of writing: {kind}\n\nDRAFT:\n{text}", model, temperature=0.3)
        except LLMError as e:
            st.error(str(e))

    if st.session_state.get("essay_feedback"):
        st.divider()
        st.markdown(st.session_state.essay_feedback)

# =====================================================================
# MAIN APP: SIDEBAR + ROUTING
# =====================================================================
PAGES = {
    "💬 Chat Tutor": page_chat,
    "📄 Summarizer": page_summarizer,
    "📝 Quiz Generator": page_quiz,
    "🃏 Flashcards": page_flashcards,
    "📅 Study Planner": page_planner,
    "✍️ Essay Helper": page_essay,
}

with st.sidebar:
    st.title("🎓 Study Assistant")
    page = st.radio("Navigate", list(PAGES), label_visibility="collapsed")
    st.divider()
    model = st.selectbox("AI model (Groq)", AVAILABLE_MODELS)
    st.caption("🟢 API key found" if get_api_key() else "🔴 No API key")
    with st.expander("ℹ️ About"):
        st.write("An AI-powered study helper built with Streamlit and the Groq API. "
                 "AI can make mistakes, so double-check important facts.")

if not get_api_key():
    st.error("No Groq API key found.")
    st.markdown(
        "**Fix on Streamlit Cloud:** open *Manage app → Settings → Secrets* and paste:\n"
        "```toml\nGROQ_API_KEY = \"gsk_your_real_key_here\"\n```\n"
        "Then save and reboot the app. Get a free key at https://console.groq.com"
    )
    found = secret_names()
    st.caption(f"Secret names this app can see: {found if found else 'none (Secrets box is empty or not saved)'}")
    st.stop()

PAGES[page](model)
