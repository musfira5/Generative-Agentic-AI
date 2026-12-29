"""Quiz Generator: MCQs from a topic or notes, with scoring, explanations and download."""
import datetime as dt

import streamlit as st

from modules.llm import LLMError, ask_json
from prompts import QUIZ_SYSTEM
from utils.pdf_reader import get_topic_or_notes

LETTERS = "ABCD"


def _validate(data):
    """Check the model's JSON and return a clean list of questions."""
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


def _quiz_to_text(quiz, answers=None, with_key=True) -> str:
    """Build a text version of the quiz.

    answers=None  -> quiz sheet (optionally with answer key)
    answers=dict  -> results report with score and the student's answers
    """
    title = "QUIZ RESULTS" if answers is not None else "QUIZ"
    lines = [f"{title} - {dt.datetime.now():%Y-%m-%d %H:%M}", "=" * 50, ""]

    if answers is not None:
        score = sum(1 for i, q in enumerate(quiz) if answers.get(i) == q["answer_index"])
        lines += [f"Score: {score} / {len(quiz)}", ""]

    for i, q in enumerate(quiz):
        lines.append(f"Q{i + 1}. {q['question']}")
        for j, opt in enumerate(q["options"]):
            lines.append(f"   {LETTERS[j]}) {opt}")
        if with_key:
            correct = q["answer_index"]
            if answers is not None:
                chosen = answers.get(i)
                mine = f"{LETTERS[chosen]}) {q['options'][chosen]}" if chosen is not None else "No answer"
                lines.append(f"   Your answer: {mine}")
            lines.append(f"   Correct answer: {LETTERS[correct]}) {q['options'][correct]}")
            if q["explanation"]:
                lines.append(f"   Explanation: {q['explanation']}")
        lines.append("")
    return "\n".join(lines)


def _download_buttons():
    """Download buttons (they must sit outside st.form)."""
    ss = st.session_state
    stamp = f"{dt.datetime.now():%Y%m%d_%H%M}"
    if ss.quiz_submitted:
        st.download_button(
            "⬇️ Download my results",
            _quiz_to_text(ss.quiz, ss.quiz_answers),
            file_name=f"quiz_results_{stamp}.txt", mime="text/plain", key="dl_results",
        )
    else:
        c1, c2 = st.columns(2)
        c1.download_button(
            "⬇️ Quiz only (no answers)",
            _quiz_to_text(ss.quiz, with_key=False),
            file_name=f"quiz_{stamp}.txt", mime="text/plain", key="dl_quiz",
        )
        c2.download_button(
            "⬇️ Quiz with answer key",
            _quiz_to_text(ss.quiz, with_key=True),
            file_name=f"quiz_with_answers_{stamp}.txt", mime="text/plain", key="dl_key",
        )


def render(model: str):
    st.header("📝 Quiz Generator")
    ss = st.session_state
    ss.setdefault("quiz", None)
    ss.setdefault("quiz_submitted", False)
    ss.setdefault("quiz_answers", {})
    ss.setdefault("quiz_version", 0)  # changes each new quiz so old answers are cleared

    source = get_topic_or_notes("quiz")
    col1, col2 = st.columns(2)
    n = col1.slider("Number of questions", 3, 10, 5)
    difficulty = col2.select_slider("Difficulty", ["Easy", "Medium", "Hard"], value="Medium")

    if st.button("Generate quiz", type="primary"):
        if not source:
            st.warning("Please enter a topic or provide some notes first.")
        else:
            try:
                with st.spinner("Writing your quiz..."):
                    user_msg = f"Create {n} {difficulty} multiple-choice questions.\n\nSOURCE:\n{source}"
                    ss.quiz = ask_json(QUIZ_SYSTEM, user_msg, model, _validate)
                ss.quiz_submitted = False
                ss.quiz_answers = {}
                ss.quiz_version += 1
            except LLMError as e:
                st.error(str(e))

    if ss.quiz:
        st.divider()
        _download_buttons()
        if ss.quiz_submitted:
            _show_results()
        else:
            _show_form()


def _show_form():
    ss = st.session_state
    ver = ss.quiz_version
    with st.form(f"quiz_form_{ver}"):
        for i, q in enumerate(ss.quiz):
            st.markdown(f"**Q{i + 1}. {q['question']}**")
            st.radio(
                "Choose an answer", [0, 1, 2, 3], index=None,
                format_func=lambda k, q=q: q["options"][k],
                key=f"quiz_{ver}_{i}", label_visibility="collapsed",
            )
        submitted = st.form_submit_button("Submit answers", type="primary")
    if submitted:
        # Save answers now: widgets disappear once we show the results page.
        ss.quiz_answers = {i: ss.get(f"quiz_{ver}_{i}") for i in range(len(ss.quiz))}
        ss.quiz_submitted = True
        st.rerun()


def _show_results():
    ss = st.session_state
    quiz, answers = ss.quiz, ss.quiz_answers
    score = sum(1 for i, q in enumerate(quiz) if answers.get(i) == q["answer_index"])
    st.subheader(f"Your score: {score} / {len(quiz)}")
    st.progress(score / len(quiz))

    for i, q in enumerate(quiz):
        chosen = answers.get(i)
        correct = q["answer_index"]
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
