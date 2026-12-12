import json
import os
import re
import streamlit as st
from groq import Groq

DEFAULT_MODEL = "openai/gpt-oss-20b"

st.set_page_config(page_title="AI Quiz Generator", page_icon="📝", layout="centered")


def get_api_key() -> str | None:
    if "GROQ_API_KEY" in st.secrets:
        return st.secrets["GROQ_API_KEY"]
    return os.getenv("GROQ_API_KEY")


def extract_json_payload(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    return json.loads(cleaned)


def generate_quiz(
    api_key: str,
    topic: str,
    difficulty: str,
    num_questions: int,
    model_name: str,
) -> list[dict]:
    client = Groq(api_key=api_key)

    system_prompt = (
        "You are an exam creator. Return ONLY valid JSON (no markdown, no extra text) "
        "matching this exact schema:\n"
        "{\n"
        '  "questions": [\n'
        "    {\n"
        '      "question": "string",\n'
        '      "options": ["A) ...", "B) ...", "C) ...", "D) ..."],\n'
        '      "answer": "exact string from options",\n'
        '      "explanation": "short 1-2 sentence explanation"\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    user_prompt = (
        f"Create {num_questions} multiple-choice questions on '{topic}' "
        f"at '{difficulty}' difficulty. Each question must have exactly 4 options "
        "and one unambiguous correct answer."
    )

    response = client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.4,
    )

    content = response.choices[0].message.content or ""
    data = extract_json_payload(content)
    questions = data.get("questions", [])

    valid_questions = []
    for item in questions:
        options = item.get("options", [])
        answer = item.get("answer", "")
        q_text = item.get("question", "")
        if q_text and len(options) == 4 and answer in options:
            valid_questions.append(
                {
                    "question": q_text,
                    "options": options,
                    "answer": answer,
                    "explanation": item.get("explanation", ""),
                }
            )

    if not valid_questions:
        raise ValueError("Model returned an unexpected quiz format. Please try again.")
    return valid_questions


# Session state initialization
for key, default in [
    ("quiz", None),
    ("student", {}),
    ("submitted", False),
    ("score", 0),
    ("quiz_meta", {}),
]:
    if key not in st.session_state:
        st.session_state[key] = default

st.title("AI Quiz Generator")
st.caption("Powered by Groq API free tier — enter student details, generate a quiz, and export results.")

api_key = get_api_key()
if not api_key:
    st.warning(
        "Missing **GROQ_API_KEY**. On Streamlit Community Cloud, add it under "
        "**App settings → Secrets**. Locally, set `GROQ_API_KEY` in your environment."
    )

with st.form("quiz_setup_form"):
    st.subheader("Student & Quiz Setup")
    col1, col2 = st.columns(2)
    with col1:
        student_name = st.text_input("Student Name", placeholder="e.g., Ayesha Khan")
    with col2:
        roll_no = st.text_input("Roll No", placeholder="e.g., CS-2026-042")

    topic = st.text_input("Topic", placeholder="e.g., Operating Systems - Deadlocks")

    col3, col4, col5 = st.columns(3)
    with col3:
        difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"])
    with col4:
        num_questions = st.slider("Questions", min_value=3, max_value=15, value=5)
    with col5:
        model_name = st.selectbox(
            "Groq Model",
            [DEFAULT_MODEL, "openai/gpt-oss-120b"],
            index=0,
        )

    generate_clicked = st.form_submit_button("Generate Quiz", type="primary")

if generate_clicked:
    if not api_key:
        st.error("GROQ_API_KEY is not configured.")
    elif not student_name.strip() or not roll_no.strip() or not topic.strip():
        st.error("Please fill in Student Name, Roll No, and Topic.")
    else:
        with st.spinner("Generating quiz with Groq..."):
            try:
                questions = generate_quiz(
                    api_key=api_key,
                    topic=topic.strip(),
                    difficulty=difficulty,
                    num_questions=num_questions,
                    model_name=model_name,
                )
                st.session_state.quiz = questions
                st.session_state.student = {
                    "name": student_name.strip(),
                    "roll_no": roll_no.strip(),
                }
                st.session_state.quiz_meta = {
                    "topic": topic.strip(),
                    "difficulty": difficulty,
                    "model": model_name,
                }
                st.session_state.submitted = False
                st.session_state.score = 0
            except Exception as exc:
                st.error(f"Could not generate quiz: {exc}")

if st.session_state.quiz:
    student = st.session_state.student
    meta = st.session_state.quiz_meta
    questions = st.session_state.quiz

    st.divider()
    st.info(
        f"**Student:** {student['name']} | **Roll No:** {student['roll_no']} | "
        f"**Topic:** {meta['topic']} ({meta['difficulty']})"
    )

    with st.form("quiz_answers_form"):
        user_answers = {}
        for idx, q in enumerate(questions):
            st.markdown(f"**Q{idx + 1}. {q['question']}**")
            user_answers[idx] = st.radio(
                label=f"Select answer for Q{idx + 1}",
                options=q["options"],
                key=f"q_{idx}",
                label_visibility="collapsed",
            )
            st.write("")

        submit_clicked = st.form_submit_button("Submit Quiz", type="primary")

    if submit_clicked:
        score = sum(
            1 for idx, q in enumerate(questions) if user_answers.get(idx) == q["answer"]
        )
        st.session_state.score = score
        st.session_state.submitted = True

    if st.session_state.submitted:
        total = len(questions)
        score = st.session_state.score
        pct = (score / total) * 100 if total else 0

        st.success(f"Result: **{score} / {total}** ({pct:.1f}%)")

        rows = ["Name,Roll No,Topic,Difficulty,Question No,Selected,Correct,Is Correct"]
        for idx, q in enumerate(questions):
            selected = st.session_state.get(f"q_{idx}", "")
            is_correct = selected == q["answer"]
            icon = "✅" if is_correct else "❌"
            st.markdown(f"{icon} **Q{idx + 1}.** Your answer: `{selected}` | Correct: `{q['answer']}`")
            if q["explanation"]:
                st.caption(q["explanation"])

            safe_name = student["name"].replace('"', '""')
            safe_roll = student["roll_no"].replace('"', '""')
            safe_topic = meta["topic"].replace('"', '""')
            safe_sel = str(selected).replace('"', '""')
            safe_ans = q["answer"].replace('"', '""')
            rows.append(
                f'"{safe_name}","{safe_roll}","{safe_topic}","{meta["difficulty"]}",'
                f'{idx + 1},"{safe_sel}","{safe_ans}",{is_correct}'
            )

        csv_data = "\n".join(rows)
        st.download_button(
            label="Download Result CSV",
            data=csv_data,
            file_name=f"quiz_{student['roll_no']}.csv",
            mime="text/csv",
        )