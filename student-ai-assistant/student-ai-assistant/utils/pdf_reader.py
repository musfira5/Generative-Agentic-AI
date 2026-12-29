"""PDF reading + shared input widgets used by several features."""
import io

import streamlit as st
from pypdf import PdfReader

# Free Groq tiers have token limits, so we cap how much text we send.
MAX_CHARS = 15000


@st.cache_data(show_spinner=False)
def _extract_cached(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            reader.decrypt("")
        text = "\n".join((page.extract_text() or "") for page in reader.pages).strip()
    except Exception as e:
        raise ValueError("Could not read this PDF. It may be corrupted or password-protected.") from e
    if not text:
        raise ValueError("No text found in this PDF (scanned images are not supported).")
    return text


def extract_text(uploaded_file) -> str:
    """Return all text in an uploaded PDF. Raises ValueError with a friendly message."""
    return _extract_cached(uploaded_file.getvalue())


def get_text_from_user(key: str, height: int = 220) -> str:
    """Show 'paste text' / 'upload PDF' tabs and return the text (uploaded PDF wins)."""
    tab_paste, tab_pdf = st.tabs(["✍️ Paste text", "📄 Upload PDF"])
    with tab_paste:
        pasted = st.text_area("Paste your text or notes", height=height, key=f"{key}_text")
    with tab_pdf:
        pdf = st.file_uploader("Upload a PDF", type=["pdf"], key=f"{key}_pdf")

    text = ""
    if pdf is not None:
        try:
            with st.spinner("Reading PDF..."):
                text = extract_text(pdf)
            st.caption(f"📄 Using uploaded PDF: **{pdf.name}**")
        except ValueError as e:
            st.error(str(e))
    if not text:
        text = pasted.strip()

    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS]
        st.info(f"Your text is long, so only the first {MAX_CHARS:,} characters will be used.")
    return text


def get_topic_or_notes(key: str) -> str:
    """Let the user choose a topic or their own notes. Returns '' if nothing was entered."""
    mode = st.radio("Create from", ["A topic", "My notes / PDF"], horizontal=True, key=f"{key}_mode")
    if mode == "A topic":
        topic = st.text_input("Topic", placeholder="e.g. Photosynthesis, World War II, Binary trees", key=f"{key}_topic")
        return f"Topic: {topic.strip()}" if topic.strip() else ""
    return get_text_from_user(key)
