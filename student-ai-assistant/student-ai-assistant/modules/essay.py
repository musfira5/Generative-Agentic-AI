"""Essay / Assignment Helper: feedback only, never writes the work for the student."""
import streamlit as st

from modules.llm import LLMError, ask
from prompts import ESSAY_SYSTEM
from utils.pdf_reader import MAX_CHARS


def render(model: str):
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
                    ESSAY_SYSTEM, f"Type of writing: {kind}\n\nDRAFT:\n{text}", model, temperature=0.3
                )
        except LLMError as e:
            st.error(str(e))

    if st.session_state.get("essay_feedback"):
        st.divider()
        st.markdown(st.session_state.essay_feedback)
