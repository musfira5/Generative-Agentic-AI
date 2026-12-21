import os
import streamlit as st
from groq import Groq
from pypdf import PdfReader
from docx import Document

st.set_page_config(page_title="AI Study Pack Generator", page_icon="📚", layout="wide")

st.markdown("""

<style>
/* Main application background */
.stApp {
    background: linear-gradient(
        135deg,
        #10152f 0%,
        #211443 100%
    );
    color: #ffffff;
}

/* Main headings */
h1, h2, h3, h4, p, label {
    color: #ffffff !important;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background-color: #17152e;
}

/* Text input and text area */
.stTextInput input,
.stTextArea textarea,
.stNumberInput input {
    background-color: #ffffff !important;
    color: #17152e !important;
    border: 1px solid #a78bfa !important;
    border-radius: 8px !important;
}

/* Dropdown and select boxes */
[data-baseweb="select"] > div {
    background-color: #ffffff !important;
    color: #17152e !important;
}

/* Buttons */
.stButton > button {
    background: linear-gradient(
        90deg,
        #7c3aed,
        #4f46e5
    );
    color: white !important;
    border: none;
    border-radius: 10px;
    font-weight: bold;
    min-height: 45px;
}

/* Workflow cards */
.step {
    background-color: #30205a;
    color: white !important;
    padding: 15px;
    border-radius: 12px;
    text-align: center;
    border: 1px solid #a78bfa;
}

/* Success messages */
[data-testid="stAlert"] {
    color: #ffffff;
}

/* Expander */
[data-testid="stExpander"] {
    background-color: #211943;
    border: 1px solid #8065bd;
    border-radius: 10px;
}

/* Progress bar */
.stProgress > div > div > div {
    background-color: #a78bfa;
}
</style>

""", unsafe_allow_html=True)

st.markdown('<div class="hero"><h1>📚 AI Study Pack Generator</h1><p>Turn topics and study material into an organized study pack.</p></div>', unsafe_allow_html=True)

def get_api_key():
    try:
        key = st.secrets.get("GROQ_API_KEY", "")
        if key:
            return key
    except Exception:
        pass
    return os.getenv("GROQ_API_KEY", "")

def extract_text(file):
    if file is None:
        return ""
    name = file.name.lower()
    try:
        if name.endswith(".pdf"):
            return "\n".join(p.extract_text() or "" for p in PdfReader(file).pages)
        if name.endswith(".txt"):
            return file.getvalue().decode("utf-8", errors="replace")
        if name.endswith(".docx"):
            doc = Document(file)
            return "\n".join(p.text for p in doc.paragraphs)
    except Exception as exc:
        st.error(f"Could not read file: {exc}")
    return ""

def build_prompt(topic, subject, level, hours, sections, mcqs, cards, source):
    instructions = {
        "Detailed Notes": "Create detailed notes with definitions, headings, key points and simple examples.",
        "Quick Summary": "Create a concise revision summary with key takeaways.",
        "Important Questions": "Create important short and long questions with clear answers.",
        "MCQ Quiz": f"Create exactly {mcqs} MCQs, each with four options, correct answer and explanation.",
        "Flashcards": f"Create {cards} flashcards, each with a front question and back answer.",
        "Study Schedule": f"Create a practical study schedule for {hours} hours per day, including breaks and revision."
    }
    chosen = "\n\n".join(instructions[s] for s in sections)
    material = source[:25000] if source else "No uploaded material. Use general subject knowledge."
    return f"""
You are an experienced, supportive university teacher and study coach.
Create an accurate, student-friendly study pack.

Subject: {subject or "General"}
Topic: {topic or "Identify from uploaded material"}
Level: {level}
Daily study time: {hours} hours

Uploaded source material:
{material}

Generate ONLY these selected sections:
{chosen}

Use Markdown headings and bullet points. Explain technical terms simply.
Prioritize uploaded material when provided. Do not invent facts or claim
that unsupported information came from the uploaded file. Mention when
the source does not contain a requested detail.
"""

def call_groq(prompt, api_key):
    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {"role": "system", "content": "You are an expert educational assistant. Produce accurate, structured and easy-to-understand study resources."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.4,
        max_completion_tokens=7000
    )
    return response.choices[0].message.content

# Workflow state
for key, default in {
    "source_text": "",
    "source_name": "",
    "study_pack": "",
    "step": 1
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

with st.sidebar:
    st.header("⚙️ Study Preferences")
    subject = st.text_input("Subject", placeholder="e.g. Database Systems")
    level = st.selectbox("Learning level", ["Beginner", "Intermediate", "Advanced"])
    hours = st.slider("Study hours per day", 1, 12, 3)
    st.divider()
    st.caption("Model: GPT-OSS-20B through Groq API")

st.subheader("Your workflow")
cols = st.columns(4)
for col, label in zip(cols, ["1. Add material", "2. Choose content", "3. Generate", "4. Review & download"]):
    with col:
        st.markdown(f'<div class="step"><b>{label}</b></div>', unsafe_allow_html=True)
st.progress(st.session_state.step / 4, text=f"Workflow step {st.session_state.step} of 4")

# STEP 1
st.divider()
st.header("Step 1 — Add your study material")
topic = st.text_input("What do you want to study?", placeholder="e.g. Normalization in DBMS")
uploaded = st.file_uploader("Upload notes (optional)", type=["pdf", "txt", "docx"])
if uploaded:
    extracted = extract_text(uploaded)
    if extracted.strip():
        st.session_state.source_text = extracted
        st.session_state.source_name = uploaded.name
        st.success(f"Extracted text from {uploaded.name} ({len(extracted):,} characters).")
        with st.expander("Preview extracted text"):
            st.text(extracted[:2500])
    else:
        st.warning("No readable text found. Scanned PDFs may require OCR.")
if st.button("Continue to Step 2 ➜"):
    if not topic.strip() and not st.session_state.source_text.strip():
        st.warning("Enter a topic or upload readable study material.")
    else:
        st.session_state.step = 2
        st.success("Step 1 complete.")

# STEP 2
st.divider()
st.header("Step 2 — Choose your study pack content")
sections = st.multiselect(
    "Select the sections to generate",
    ["Detailed Notes", "Quick Summary", "Important Questions", "MCQ Quiz", "Flashcards", "Study Schedule"],
    default=["Detailed Notes", "Quick Summary", "MCQ Quiz", "Flashcards"]
)
c1, c2 = st.columns(2)
with c1:
    mcq_count = st.number_input("Number of MCQs", 5, 30, 10, step=5)
with c2:
    card_count = st.number_input("Number of flashcards", 5, 30, 10, step=5)
if st.button("Save content choices"):
    if not sections:
        st.warning("Select at least one section.")
    else:
        st.session_state.step = 3
        st.success("Step 2 complete. Your choices are ready.")

# STEP 3
st.divider()
st.header("Step 3 — Generate your study pack")
api_key = get_api_key()
if not api_key:
    st.info("Add GROQ_API_KEY in Streamlit Secrets before generating.")
if st.button("✨ Generate My Study Pack", type="primary", use_container_width=True):
    if not topic.strip() and not st.session_state.source_text.strip():
        st.error("Enter a topic or upload study material.")
    elif not sections:
        st.error("Select at least one section.")
    elif not api_key:
        st.error("Groq API key is missing.")
    else:
        prompt = build_prompt(topic, subject, level, hours, sections, int(mcq_count), int(card_count), st.session_state.source_text)
        try:
            with st.spinner("AI is creating your study pack..."):
                result = call_groq(prompt, api_key)
            if result:
                st.session_state.study_pack = result
                st.session_state.step = 4
                st.success("Your study pack is ready!")
        except Exception as exc:
            st.error(f"Groq API error: {exc}")

# STEP 4
st.divider()
st.header("Step 4 — Review and download")
if st.session_state.study_pack:
    st.markdown(st.session_state.study_pack)
    st.download_button(
        "⬇️ Download study pack",
        data=st.session_state.study_pack,
        file_name="AI_Study_Pack.md",
        mime="text/markdown",
        use_container_width=True
    )
    if st.button("Start a new study pack"):
        st.session_state.source_text = ""
        st.session_state.source_name = ""
        st.session_state.study_pack = ""
        st.session_state.step = 1
        st.rerun()
else:
    st.info("Your generated study pack will appear here after Step 3.")

st.divider()
st.caption("Built with Python • Streamlit • Groq API • GPT-OSS-20B")
