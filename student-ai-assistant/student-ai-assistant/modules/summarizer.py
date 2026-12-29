"""Summarizer: paste text or upload a PDF."""
import streamlit as st

from modules.llm import LLMError, ask
from prompts import SUMMARY_STYLES, SUMMARY_SYSTEM
from utils.pdf_reader import get_text_from_user


def render(model: str):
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
                user_msg = f"{SUMMARY_STYLES[style]}\n\nTEXT:\n{text}"
                st.session_state.summary = ask(SUMMARY_SYSTEM, user_msg, model, temperature=0.3)
        except LLMError as e:
            st.error(str(e))

    if st.session_state.get("summary"):
        st.subheader("Summary")
        st.markdown(st.session_state.summary)
        st.download_button("⬇️ Download summary", st.session_state.summary, file_name="summary.md")
