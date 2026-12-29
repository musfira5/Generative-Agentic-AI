"""Study Planner: day-by-day schedule from subjects, exam dates and daily hours."""
import datetime as dt

import pandas as pd
import streamlit as st

from modules.llm import LLMError, ask
from prompts import PLANNER_SYSTEM


def render(model: str):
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
    notes = st.text_input("Anything else? (optional)", placeholder="e.g. I'm weak in calculus, free on Sundays")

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
            difficulty = row["Difficulty"] if pd.notna(row["Difficulty"]) else "Medium"
            lines.append(f"- {subject}: exam on {exam.isoformat()} ({difficulty} difficulty)")

        if not lines:
            st.warning("Please add at least one subject with a future exam date.")
            return
        try:
            with st.spinner("Building your schedule..."):
                user_msg = (
                    f"Today is {today.isoformat()}.\nDaily study hours: {hours}\n"
                    f"Subjects:\n" + "\n".join(lines) + f"\nExtra notes: {notes or 'none'}"
                )
                ss.study_plan = ask(PLANNER_SYSTEM, user_msg, model, temperature=0.4, max_tokens=6000)
        except LLMError as e:
            st.error(str(e))

    if ss.get("study_plan"):
        st.divider()
        st.markdown(ss.study_plan)
        st.download_button("⬇️ Download plan", ss.study_plan, file_name="study_plan.md")
