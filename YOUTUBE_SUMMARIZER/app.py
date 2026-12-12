import re
import streamlit as st
from groq import Groq
from youtube_transcript_api import YouTubeTranscriptApi

# ---------------------------------------------------------------
# Page setup
# ---------------------------------------------------------------
st.set_page_config(page_title="YouTube Video Summarizer", page_icon="🎬", layout="centered")
st.title("🎬 YouTube Video Summarizer")
st.caption("Paste a YouTube URL or a transcript and get an overview, main points, conclusion and questions.")

# Free Groq models
MODELS = {
    "GPT-OSS 120B": "openai/gpt-oss-120b",
}

# ---------------------------------------------------------------
# Sidebar: API key + model
# ---------------------------------------------------------------
with st.sidebar:
    st.header("Settings")
    default_key = st.secrets.get("GROQ_API_KEY", "") if hasattr(st, "secrets") else ""
    api_key = st.text_input(
        "Groq API Key",
        value=default_key,
        type="password",
        help="Get a free key at https://console.groq.com/keys",
    )
    model_label = st.selectbox("Model", list(MODELS.keys()))
    model = MODELS[model_label]
    num_questions = st.slider("Number of questions", 3, 10, 5)
    st.markdown("---")
    st.markdown("Free key: [console.groq.com](https://console.groq.com/keys)")


# ---------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------
def extract_video_id(url: str):
    """Return the 11-character video ID from common YouTube URL formats."""
    patterns = [
        r"(?:v=)([A-Za-z0-9_-]{11})",
        r"youtu\.be/([A-Za-z0-9_-]{11})",
        r"youtube\.com/embed/([A-Za-z0-9_-]{11})",
        r"youtube\.com/shorts/([A-Za-z0-9_-]{11})",
        r"youtube\.com/live/([A-Za-z0-9_-]{11})",
    ]
    for p in patterns:
        m = re.search(p, url)
        if m:
            return m.group(1)
    return None


def fetch_transcript(video_id: str) -> str:
    """Fetch transcript text for a video (any available language)."""
    api = YouTubeTranscriptApi()
    try:
        fetched = api.fetch(video_id, languages=["en", "en-US", "en-GB", "hi", "ur"])
    except Exception:
        # Fall back to whatever transcript is available
        transcript_list = api.list(video_id)
        transcript = next(iter(transcript_list))
        fetched = transcript.fetch()
    return " ".join(snippet.text for snippet in fetched).replace("\n", " ")


def chunk_text(text: str, max_words: int = 2500):
    words = text.split()
    return [" ".join(words[i:i + max_words]) for i in range(0, len(words), max_words)]


def ask_llm(client: Groq, model: str, system: str, user: str, max_tokens: int = 1500) -> str:
    # GPT-OSS is a reasoning model: keep reasoning low for speed and give
    # extra token room so the visible answer is never cut off.
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.3,
        max_tokens=max_tokens + 1500,
        extra_body={"reasoning_effort": "low"},
    )
    return (resp.choices[0].message.content or "").strip()


def condense_long_text(client: Groq, model: str, text: str) -> str:
    """For long transcripts, summarize each chunk first (map step)."""
    chunks = chunk_text(text)
    if len(chunks) == 1:
        return text
    notes = []
    progress = st.progress(0.0, text="Reading long transcript...")
    for i, chunk in enumerate(chunks, start=1):
        notes.append(
            ask_llm(
                client,
                model,
                "You extract detailed notes from part of a video transcript.",
                f"Write detailed bullet-point notes covering all key ideas in this part:\n\n{chunk}",
                max_tokens=800,
            )
        )
        progress.progress(i / len(chunks), text=f"Processed part {i}/{len(chunks)}")
    progress.empty()
    return "\n\n".join(notes)


def generate_summary(client: Groq, model: str, text: str, n_questions: int) -> str:
    system = (
        "You are an expert at summarizing video content clearly and accurately. "
        "Use only the information given. Reply in the same language as the transcript."
    )
    user = f"""Based on the video content below, produce the following in Markdown:

## 📌 Overview
A short paragraph (3-5 sentences) describing what the video is about.

## 🔑 Main Points
A bulleted list of the most important points, each 1-2 sentences.

## ✅ Conclusion
A short paragraph with the final takeaway of the video.

## ❓ Questions
Exactly {n_questions} thoughtful questions a viewer could answer to test their understanding of the video.

Video content:
\"\"\"
{text}
\"\"\"
"""
    return ask_llm(client, model, system, user, max_tokens=1500)


# ---------------------------------------------------------------
# Main UI
# ---------------------------------------------------------------
mode = st.radio("Input type", ["YouTube URL", "Paste Transcript"], horizontal=True)

url = ""
manual_transcript = ""
if mode == "YouTube URL":
    url = st.text_input("YouTube URL", placeholder="https://www.youtube.com/watch?v=...")
    if url and extract_video_id(url):
        st.video(url)
else:
    manual_transcript = st.text_area("Transcript", height=250, placeholder="Paste the video transcript here...")

if st.button("Summarize", type="primary"):
    if not api_key:
        st.error("Please enter your Groq API key in the sidebar.")
        st.stop()

    transcript = ""

    if mode == "YouTube URL":
        video_id = extract_video_id(url)
        if not video_id:
            st.error("Could not find a valid YouTube video ID in that URL.")
            st.stop()
        with st.spinner("Fetching transcript..."):
            try:
                transcript = fetch_transcript(video_id)
            except Exception as e:
                st.error(
                    "Could not fetch the transcript. The video may have no captions, or YouTube "
                    "may be blocking requests from this server. Try the 'Paste Transcript' option instead."
                )
                with st.expander("Error details"):
                    st.code(str(e))
                st.stop()
    else:
        transcript = manual_transcript.strip()
        if not transcript:
            st.error("Please paste a transcript.")
            st.stop()

    client = Groq(api_key=api_key)

    try:
        with st.spinner("Analyzing content..."):
            condensed = condense_long_text(client, model, transcript)
            result = generate_summary(client, model, condensed, num_questions)
    except Exception as e:
        st.error(f"Groq API error: {e}")
        st.stop()

    st.success("Done!")
    st.markdown(result)
    st.download_button("Download summary (.md)", result, file_name="video_summary.md", mime="text/markdown")

    with st.expander("View transcript"):
        st.write(transcript)
