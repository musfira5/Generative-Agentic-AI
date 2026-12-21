import streamlit as st
from groq import Groq
from pypdf import PdfReader
from docx import Document
import os

# ==========================================
# 1. PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="AI Study Pack Generator",
    page_icon="📚",
    layout="wide"
)

# ==========================================
# 2. CUSTOM CSS
# ==========================================

st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg, #10152f, #211443);
    color: white;
}
.main-title {
    text-align: center;
    font-size: 42px;
    font-weight: bold;
    color: #a78bfa;
}
.subtitle {
    text-align: center;
    color: #c4b5fd;
    font-size: 17px;
}
div.stButton > button {
    background: linear-gradient(90deg, #7c3aed, #4f46e5);
    color: white;
    border-radius: 10px;
    border: none;
    padding: 12px;
    font-weight: bold;
}
div.stButton > button:hover {
    background: #6d28d9;
    color: white;
}
[data-testid="stSidebar"] {
    background-color: #17152e;
}
</style>
""", unsafe_allow_html=True)

# ==========================================
# 3. HEADER
# ==========================================

st.markdown(
    '<div class="main-title">📚 AI Study Pack Generator</div>',
    unsafe_allow_html=True
)
st.markdown(
    '<div class="subtitle">Your Personal AI-Powered Study Assistant</div>',
    unsafe_allow_html=True
)
st.write("")
st.divider()

# ==========================================
# 4. API KEY CONFIGURATION
# ==========================================

def get_api_key():
    """Read the Groq key from Streamlit secrets or environment."""
    try:
        api_key = st.secrets.get("GROQ_API_KEY", "")
        if api_key:
            return api_key
    except Exception:
        pass

    return os.getenv("GROQ_API_KEY", "")


api_key = get_api_key()

# ==========================================
# 5. SIDEBAR
# ==========================================

with st.sidebar:
    st.title("⚙️ Study Settings")

    subject = st.text_input(
        "Subject Name",
        placeholder="e.g. Artificial Intelligence"
    )

    level = st.selectbox(
        "Difficulty Level",
        ["Beginner", "Intermediate", "Advanced"]
    )

    study_hours = st.slider(
        "Daily Study Hours",
        min_value=1,
        max_value=12,
        value=3
    )

    st.divider()
    st.markdown("### 📌 About")
    st.write(
        "Generate notes, summaries, MCQs, flashcards "
        "and study plans with AI."
    )
    st.caption("Powered by Groq + GPT-OSS-20B")

# ==========================================
# 6. FILE TEXT EXTRACTION
# ==========================================

def extract_text(uploaded_file):
    """Extract text from a PDF, TXT, or DOCX upload."""
    if uploaded_file is None:
        return ""

    file_name = uploaded_file.name.lower()

    try:
        if file_name.endswith(".pdf"):
            reader = PdfReader(uploaded_file)
            return "\n".join(page.extract_text() or "" for page in reader.pages)

        if file_name.endswith(".txt"):
            return uploaded_file.getvalue().decode(
                "utf-8", errors="replace"
            )

        if file_name.endswith(".docx"):
            document = Document(uploaded_file)
            return "\n".join(
                paragraph.text for paragraph in document.paragraphs
            )

        return ""

    except Exception as error:
        st.error(f"File reading error: {error}")
        return ""

# ==========================================
# 7. GROQ AI FUNCTION
# ==========================================

def generate_study_pack(prompt):
    """Send the study-pack prompt to the Groq-hosted GPT-OSS model."""
    if not api_key:
        st.error(
            "Groq API key not found. Add GROQ_API_KEY "
            "to Streamlit secrets or your environment variables."
        )
        return None

    try:
        client = Groq(api_key=api_key)

        response = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[
                {
                    "role": "system",
                    "content": """
You are an expert AI study assistant and university teacher.

Create accurate, student-friendly study materials.
- Explain concepts in easy language.
- Use clear headings and practical examples.
- Keep information organized and relevant.
- Provide correct answers and explanations.
- When source material is provided, prioritize it.
- Do not pretend unsupported information came from the source.
- Clearly identify when a requested detail is not in the source.
"""
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.5,
            max_completion_tokens=6000
        )

        return response.choices[0].message.content

    except Exception as error:
        st.error(f"Groq API error: {error}")
        return None

# ==========================================
# 8. MAIN INPUT SECTION
# ==========================================

st.subheader("🎯 Create Your Study Pack")

col1, col2 = st.columns(2)

with col1:
    topic = st.text_input(
        "Enter Your Study Topic",
        placeholder="e.g. Machine Learning"
    )

with col2:
    uploaded_file = st.file_uploader(
        "Upload Study Material (Optional)",
        type=["pdf", "txt", "docx"]
    )

study_text = ""

if uploaded_file:
    study_text = extract_text(uploaded_file)

    if study_text:
        st.success(f"Uploaded successfully: {uploaded_file.name}")
        with st.expander("Preview Uploaded Material"):
            st.text(study_text[:3000])
    else:
        st.warning(
            "No selectable text was extracted. "
            "Scanned PDFs may require OCR."
        )

# ==========================================
# 9. GENERATION OPTIONS
# ==========================================

st.write("### ✨ Select What You Want to Generate")

generation_options = st.multiselect(
    "Choose your study pack components",
    [
        "Detailed Notes",
        "Short Summary",
        "Important Questions & Answers",
        "Multiple Choice Questions (MCQs)",
        "Flashcards",
        "Study Schedule"
    ],
    default=[
        "Detailed Notes",
        "Short Summary",
        "Multiple Choice Questions (MCQs)",
        "Flashcards"
    ]
)

number_of_mcqs = st.slider(
    "Number of MCQs",
    min_value=5,
    max_value=30,
    value=10
)

number_of_flashcards = st.slider(
    "Number of Flashcards",
    min_value=5,
    max_value=30,
    value=10
)

# ==========================================
# 10. GENERATE BUTTON
# ==========================================

if st.button("🚀 Generate My Study Pack", use_container_width=True):

    if not topic.strip() and not study_text.strip():
        st.warning("Please enter a topic or upload study material.")

    elif not generation_options:
        st.warning("Please select at least one generation option.")

    else:
        source_material = study_text[:30000]
        topic_information = (
            topic.strip()
            if topic.strip()
            else "Identify the topic from the provided material."
        )

        prompt = f"""
Create a complete study pack for the student.

SUBJECT: {subject if subject else "General"}
TOPIC: {topic_information}
DIFFICULTY: {level}
DAILY STUDY HOURS: {study_hours}

SOURCE MATERIAL:
{source_material if source_material else "No uploaded material. Use general knowledge."}

GENERATE THESE SELECTED SECTIONS:
{", ".join(generation_options)}

REQUIREMENTS:
1. DETAILED NOTES: Explain important concepts with examples.
2. SHORT SUMMARY: Provide an easy-to-revise summary.
3. IMPORTANT QUESTIONS: Generate questions with clear answers.
4. MCQS: Generate exactly {number_of_mcqs} MCQs. Include four options,
   the correct answer, and a short explanation.
5. FLASHCARDS: Generate {number_of_flashcards} flashcards, each with
   a question and answer.
6. STUDY SCHEDULE: Create a practical schedule based on
   {study_hours} study hours per day.

Only generate the sections selected by the student.
Use Markdown formatting and clear headings.
Make the content educational and easy to understand.
"""

        with st.spinner(
            "🤖 AI is preparing your personalized study pack..."
        ):
            result = generate_study_pack(prompt)

        if result:
            st.session_state["study_pack"] = result
            st.session_state["pack_topic"] = topic_information
            st.success("🎉 Your Study Pack is Ready!")

# ==========================================
# 11. DISPLAY AND DOWNLOAD STUDY PACK
# ==========================================

if "study_pack" in st.session_state:
    st.divider()
    st.subheader("📖 Your Generated Study Pack")
    st.markdown(st.session_state["study_pack"])

    st.divider()
    st.download_button(
        label="⬇️ Download Study Pack",
        data=st.session_state["study_pack"],
        file_name="AI_Study_Pack.md",
        mime="text/markdown",
        use_container_width=True
    )

    st.info(
        "Your study pack is ready. Download it and use it "
        "for exam preparation."
    )

# ==========================================
# 12. FOOTER
# ==========================================

st.divider()
st.markdown(
    """
    <div style="text-align:center;color:#c4b5fd;">
        Made with ❤️ using Python, Streamlit and Groq AI
        <br>
        AI Study Pack Generator | 2026
    </div>
    """,
    unsafe_allow_html=True
)
