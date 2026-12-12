
import streamlit as st
import io
import re
from groq import Groq
from pypdf import PdfReader
from docx import Document

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="AI Resume Assistant",
    page_icon="📄",
    layout="wide"
)

# ==========================================
# CUSTOM CSS
# ==========================================

st.markdown("""
<style>
.stApp {
    background-color: #f5f7fb;
}
.main-title {
    background: linear-gradient(120deg, #14213d, #0077b6);
    padding: 30px;
    border-radius: 15px;
    color: white;
    text-align: center;
}
.main-title h1 {
    color: white;
}
.main-title p {
    color: #eaf6ff;
}
div[data-testid="stMetric"] {
    background: white;
    padding: 15px;
    border-radius: 12px;
    border: 1px solid #e1e5eb;
}
</style>
""", unsafe_allow_html=True)

# ==========================================
# HEADER
# ==========================================

st.markdown("""
<div class="main-title">
    <h1>📄 AI Resume Assistant</h1>
    <p>Analyze your resume, check ATS compatibility,
    find missing keywords and improve your resume with AI.</p>
</div>
""", unsafe_allow_html=True)

st.write("")

# ==========================================
# SIDEBAR SETTINGS
# ==========================================

with st.sidebar:
    st.title("⚙️ Settings")

    api_key = st.text_input(
        "Enter Groq API Key",
        type="password"
    )

    model = st.selectbox(
        "Select Free AI Model",
        [
            "openai/gpt-oss-20b",
            "openai/gpt-oss-120b"
        ]
    )

    st.info("Get your API key from https://console.groq.com/keys")

    st.markdown("---")
    st.caption("AI Resume Assistant | Powered by Groq + Streamlit")

# ==========================================
# FUNCTION 1: EXTRACT RESUME TEXT
# ==========================================

def extract_resume(file):

    file_name = file.name.lower()

    if file_name.endswith(".pdf"):

        pdf = PdfReader(io.BytesIO(file.getvalue()))

        text = ""

        for page in pdf.pages:
            text += (page.extract_text() or "") + "\n"

        return text

    elif file_name.endswith(".docx"):

        doc = Document(io.BytesIO(file.getvalue()))

        text = "\n".join(
            paragraph.text for paragraph in doc.paragraphs
        )

        for table in doc.tables:
            for row in table.rows:
                text += "\n" + " ".join(
                    cell.text for cell in row.cells
                )

        return text

    else:
        raise ValueError("Only PDF and DOCX files are supported.")


# ==========================================
# FUNCTION 2: KEYWORD EXTRACTION
# ==========================================

def extract_keywords(job_description):

    common_keywords = [
        "python", "java", "c++", "javascript",
        "html", "css", "sql", "mysql",
        "machine learning", "deep learning",
        "artificial intelligence", "data analysis",
        "data analytics", "power bi", "tableau",
        "excel", "communication", "leadership",
        "teamwork", "problem solving",
        "project management", "git", "github",
        "streamlit", "flask", "django",
        "react", "node.js", "mongodb",
        "database management", "aws", "azure",
        "cloud computing", "pandas", "numpy",
        "matplotlib", "tensorflow", "pytorch",
        "data visualization", "statistics",
        "api", "rest api", "agile", "scrum",
        "research", "critical thinking",
        "time management", "natural language processing",
        "generative ai", "prompt engineering"
    ]

    jd = job_description.lower()

    found_keywords = []

    for keyword in common_keywords:

        pattern = (
            r"(?<![a-z0-9+#.])"
            + re.escape(keyword)
            + r"(?![a-z0-9+#.])"
        )

        if re.search(pattern, jd):
            found_keywords.append(keyword)

    return found_keywords


# ==========================================
# FUNCTION 3: ATS SCORE
# ==========================================

def calculate_ats_score(resume, job_description):

    resume_lower = resume.lower()

    keywords = extract_keywords(job_description)

    matched = []
    missing = []

    for keyword in keywords:

        pattern = (
            r"(?<![a-z0-9+#.])"
            + re.escape(keyword)
            + r"(?![a-z0-9+#.])"
        )

        if re.search(pattern, resume_lower):
            matched.append(keyword)
        else:
            missing.append(keyword)

    # Keyword matching: 70 marks
    if keywords:
        keyword_score = (
            len(matched) / len(keywords)
        ) * 70
    else:
        keyword_score = 35

    # Resume structure: 20 marks
    sections = {
        "Contact Information": (
            "@" in resume_lower or "linkedin" in resume_lower
        ),
        "Summary": (
            "summary" in resume_lower or "profile" in resume_lower
        ),
        "Experience": (
            "experience" in resume_lower or "internship" in resume_lower
        ),
        "Education": "education" in resume_lower,
        "Skills": "skills" in resume_lower,
        "Projects": "projects" in resume_lower
    }

    structure_score = (
        sum(sections.values()) / len(sections)
    ) * 20

    # Resume length: 10 marks
    word_count = len(resume.split())

    if 250 <= word_count <= 1000:
        length_score = 10
    elif 150 <= word_count <= 1400:
        length_score = 7
    else:
        length_score = 4

    total_score = round(
        keyword_score + structure_score + length_score
    )

    return {
        "score": min(total_score, 100),
        "matched": matched,
        "missing": missing,
        "sections": sections,
        "word_count": word_count
    }


# ==========================================
# FUNCTION 4: GROQ AI ANALYSIS
# ==========================================

def generate_ai_feedback(resume, job_description, api_key, model):

    client = Groq(api_key=api_key)

    prompt = f"""
You are a professional AI Resume Assistant and career coach.

Analyze the following resume according to the given job description.

Provide a detailed analysis using these headings:

1. Overall Resume Analysis
2. Job Description Matching
3. Important Missing Keywords
4. Resume Strengths
5. Weak Areas
6. Suggestions to Improve Resume
7. Improved Professional Summary
8. Improved Experience Bullet Points
9. Final Recommendations

IMPORTANT RULES:

- Give practical and beginner-friendly suggestions.
- Never invent experience, qualifications or achievements.
- Do not add skills unless the candidate genuinely has them.
- Explain which keywords should be added only if relevant.
- Improve existing sentences without changing their meaning.
- Do not guarantee an interview or job selection.

RESUME:

{resume[:15000]}

JOB DESCRIPTION:

{job_description[:10000]}
"""

    response = client.chat.completions.create(

        model=model,

        messages=[
            {
                "role": "system",
                "content": "You are an expert resume reviewer."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],

        temperature=0.3,

        max_completion_tokens=2500
    )

    return response.choices[0].message.content


# ==========================================
# MAIN USER INTERFACE
# ==========================================

st.header("📂 Upload Your Resume")

resume_file = st.file_uploader(
    "Upload your resume (PDF or DOCX)",
    type=["pdf", "docx"]
)

st.header("💼 Job Description")

job_description = st.text_area(
    "Paste the job description here",
    height=200,
    placeholder="Paste the complete job description..."
)

st.write("")

analyze = st.button(
    "🚀 Analyze My Resume",
    type="primary",
    use_container_width=True
)

# ==========================================
# ANALYSIS
# ==========================================

if analyze:

    if resume_file is None:

        st.error("Please upload your resume.")

    elif not job_description.strip():

        st.error("Please enter the job description.")

    else:

        try:

            resume_text = extract_resume(resume_file)

            if not resume_text.strip():
                st.error(
                    "No readable text found. Try a text-based PDF "
                    "or DOCX file instead of a scanned PDF."
                )
                st.stop()

            # Calculate ATS score
            result = calculate_ats_score(
                resume_text,
                job_description
            )

            st.divider()

            st.header("📊 ATS Resume Report")

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Estimated ATS Score",
                f"{result['score']}/100"
            )

            col2.metric(
                "Matched Keywords",
                len(result["matched"])
            )

            col3.metric(
                "Missing Keywords",
                len(result["missing"])
            )

            st.progress(result["score"] / 100)

            st.caption(
                "This is an estimated compatibility score, "
                "not an official score from an employer's ATS."
            )

            # ----------------------------------
            # KEYWORD ANALYSIS
            # ----------------------------------

            st.subheader("🔑 Keyword Analysis")

            tab1, tab2, tab3 = st.tabs([
                "Matched Keywords",
                "Missing Keywords",
                "Resume Sections"
            ])

            with tab1:

                if result["matched"]:
                    st.success(
                        ", ".join(result["matched"])
                    )
                else:
                    st.info("No detected keywords matched.")

            with tab2:

                if result["missing"]:
                    st.warning(
                        ", ".join(result["missing"])
                    )
                else:
                    st.success("All detected keywords matched!")

                st.caption(
                    "Only add missing keywords when they accurately "
                    "describe your skills and experience."
                )

            with tab3:

                for section, found in result["sections"].items():

                    if found:
                        st.write(f"✅ {section}")
                    else:
                        st.write(f"⚠️ {section} — Not detected")

            # ----------------------------------
            # AI RECOMMENDATIONS
            # ----------------------------------

            st.divider()

            st.header("🤖 AI Resume Recommendations")

            if not api_key.strip():

                st.warning(
                    "Please enter your Groq API key in the sidebar "
                    "to generate AI recommendations."
                )

            else:

                with st.spinner(
                    "AI is analyzing your resume..."
                ):

                    try:

                        feedback = generate_ai_feedback(
                            resume_text,
                            job_description,
                            api_key.strip(),
                            model
                        )

                        st.markdown(feedback)

                        # Download AI report
                        report = f"""
AI RESUME ASSISTANT REPORT

ESTIMATED ATS SCORE:
{result['score']}/100

MATCHED KEYWORDS:
{', '.join(result['matched'])}

MISSING KEYWORDS:
{', '.join(result['missing'])}

AI RECOMMENDATIONS:

{feedback}

NOTE:
This score is an estimate, not an official ATS result.
"""

                        st.download_button(
                            "⬇️ Download Full Resume Report",
                            data=report,
                            file_name="AI_Resume_Report.txt",
                            mime="text/plain"
                        )

                    except Exception as api_error:

                        st.error(
                            f"Groq API Error: {api_error}"
                        )

                        st.info(
                            "Check your API key, model availability "
                            "and Groq rate limits."
                        )

        except Exception as error:

            st.error(f"Error reading resume: {error}")


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "AI Resume Assistant | Built with Python, Streamlit and Groq API"
)
