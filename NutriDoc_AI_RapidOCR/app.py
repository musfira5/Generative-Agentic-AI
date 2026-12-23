import io
import hashlib

import streamlit as st
import fitz
import numpy as np
import faiss
from PIL import Image, ImageEnhance, ImageFilter
from rapidocr_onnxruntime import RapidOCR
from sentence_transformers import SentenceTransformer
from groq import Groq


# ---------------- PAGE SETTINGS ----------------
st.set_page_config(
    page_title="NutriDoc AI",
    page_icon="🥗",
    layout="wide",
)

st.markdown("""
<style>
.stApp { background: #f5f7fb; color: #172033; }
[data-testid="stSidebar"] { background: #eaf0fa; }
.hero {
    background: #e8efff;
    padding: 22px;
    border-radius: 14px;
    border: 1px solid #d6e2fa;
}
.hero h1 { color: #19356f; margin-bottom: 5px; }
.hero p { color: #435675; margin-bottom: 0; }
div.stButton > button {
    background: #3157c8;
    color: white;
    border-radius: 9px;
    border: 0;
}
</style>
""", unsafe_allow_html=True)

GROQ_MODEL = "openai/gpt-oss-20b"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CHUNK_SIZE = 1400
CHUNK_OVERLAP = 250
TOP_K = 5


# ---------------- LOAD MODELS ----------------
@st.cache_resource(show_spinner="Loading text embedding model...")
def load_embedding_model():
    return SentenceTransformer(EMBEDDING_MODEL)


@st.cache_resource(show_spinner="Loading OCR engine...")
def load_ocr_engine():
    return RapidOCR()


# ---------------- OCR HELPERS ----------------
def run_ocr(image, ocr_engine):
    """Read text from a scanned PDF page using RapidOCR."""
    image = image.convert("RGB")
    image = ImageEnhance.Contrast(image).enhance(1.5)
    image = image.filter(ImageFilter.SHARPEN)

    image_array = np.array(image)
    result, _ = ocr_engine(image_array)

    if not result:
        return ""

    # Keep the recognized text in the order returned by OCR.
    lines = []
    for item in result:
        if len(item) >= 2 and item[1]:
            lines.append(str(item[1]))

    return "\n".join(lines)


def extract_pdf_pages(pdf_bytes, progress, status):
    """
    Extract text from each PDF page.
    Use the PDF text layer first; use RapidOCR for scanned pages.
    Keep page numbers so answers can show their PDF sources.
    """
    pdf = fitz.open(stream=pdf_bytes, filetype="pdf")
    ocr_engine = load_ocr_engine()
    pages = []

    for page_number, page in enumerate(pdf, start=1):
        status.info(f"Reading page {page_number} of {len(pdf)}...")

        text = page.get_text("text").strip()

        # Scanned pages usually contain little or no selectable text.
        if len(text) < 40:
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            image = Image.open(io.BytesIO(pix.tobytes("png")))
            text = run_ocr(image, ocr_engine)

        if text.strip():
            pages.append({
                "page": page_number,
                "text": text.strip()
            })

        progress.progress(page_number / len(pdf))

    pdf.close()
    return pages


# ---------------- CHUNKING ----------------
def create_chunks(pages):
    """Split page text into overlapping chunks and retain source page."""
    chunks = []

    for page in pages:
        text = page["text"]
        start = 0
        step = CHUNK_SIZE - CHUNK_OVERLAP

        while start < len(text):
            part = text[start:start + CHUNK_SIZE].strip()
            if part:
                chunks.append({
                    "text": part,
                    "page": page["page"]
                })
            start += step

    return chunks


# ---------------- VECTOR DATABASE ----------------
def create_faiss_index(chunks, embedding_model):
    texts = [chunk["text"] for chunk in chunks]
    vectors = embedding_model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False
    )
    vectors = np.asarray(vectors, dtype="float32")

    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    return index


def retrieve_chunks(question, chunks, index, embedding_model):
    question_vector = embedding_model.encode(
        [question],
        convert_to_numpy=True,
        normalize_embeddings=True
    )
    question_vector = np.asarray(question_vector, dtype="float32")

    k = min(TOP_K, len(chunks))
    scores, positions = index.search(question_vector, k)

    found = []
    for score, position in zip(scores[0], positions[0]):
        if position >= 0:
            found.append({
                "text": chunks[int(position)]["text"],
                "page": chunks[int(position)]["page"],
                "score": float(score)
            })
    return found


# ---------------- GROQ QUESTION ANSWERING ----------------
def ask_groq(question, retrieved, api_key):
    client = Groq(api_key=api_key)

    context = "\n\n".join(
        f"PDF PAGE {item['page']}:\n{item['text']}"
        for item in retrieved
    )

    prompt = f"""
You are NutriDoc AI. Answer the user's question using ONLY the
retrieved context from the uploaded Food Composition Table for Pakistan.

STRICT RULES:
- Use only information in the provided PDF context.
- Never invent food names, nutrient values, units, or facts.
- If the answer is not in the context, say:
  "I could not find this information in the uploaded PDF."
- Keep the units exactly as shown in the PDF.
- Mention the PDF page number(s) used.
- If OCR may have confused a number or table column, warn the user
  to verify it on the original PDF page.
- Explain clearly in beginner-friendly language.
- Do not give medical diagnosis or personalized treatment.

RETRIEVED PDF CONTEXT:
{context}

USER QUESTION:
{question}

Answer:
"""

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        max_completion_tokens=1200
    )
    return response.choices[0].message.content


# ---------------- SESSION STATE ----------------
defaults = {
    "chunks": None,
    "index": None,
    "document_hash": None,
    "document_name": None,
    "history": [],
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ---------------- SIDEBAR ----------------
with st.sidebar:
    st.title("🥗 NutriDoc AI")
    st.caption("Pakistan Food Composition Assistant")
    st.divider()

    uploaded_pdf = st.file_uploader(
        "Upload your Food Composition PDF",
        type=["pdf"]
    )

    try:
        secret_key = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        secret_key = ""

    api_key = st.text_input(
        "Groq API key",
        value=secret_key,
        type="password",
        help="For deployment, store this in Streamlit Secrets."
    )

    st.divider()
    st.markdown("**RAG workflow**")
    st.caption("PDF → OCR → Chunks → Embeddings → FAISS → Groq GPT-OSS")

    if st.button("Clear conversation", use_container_width=True):
        st.session_state.history = []
        st.rerun()


# ---------------- MAIN UI ----------------
st.markdown("""
<div class="hero">
    <h1>🥗 NutriDoc AI</h1>
    <p>Ask questions and explore nutrition information from
    the Food Composition Table for Pakistan.</p>
</div>
""", unsafe_allow_html=True)

st.write("")
a, b, c = st.columns(3)
a.metric("Document support", "PDF + Scanned PDF")
b.metric("Retrieval", "FAISS")
c.metric("AI model", "GPT-OSS 20B")

st.info(
    "Upload the Food Composition Table for Pakistan PDF in the sidebar. "
    "The app extracts its pages and prepares them for question answering."
)


# ---------------- PROCESS PDF ----------------
if uploaded_pdf:
    pdf_bytes = uploaded_pdf.getvalue()
    current_hash = hashlib.sha256(pdf_bytes).hexdigest()

    if current_hash != st.session_state.document_hash:
        st.session_state.document_hash = current_hash
        st.session_state.document_name = uploaded_pdf.name
        st.session_state.chunks = None
        st.session_state.index = None
        st.session_state.history = []

    if st.session_state.index is None:
        if st.button("📄 Process PDF", type="primary"):
            try:
                progress = st.progress(0)
                status = st.empty()

                with st.spinner("Extracting text from your PDF..."):
                    pages = extract_pdf_pages(pdf_bytes, progress, status)

                if not pages:
                    st.error(
                        "No text could be extracted. Try a clearer PDF scan."
                    )
                    st.stop()

                status.info("Creating text chunks...")
                chunks = create_chunks(pages)

                if not chunks:
                    st.error("No text chunks were created.")
                    st.stop()

                embedding_model = load_embedding_model()
                status.info("Creating FAISS search index...")

                index = create_faiss_index(chunks, embedding_model)

                st.session_state.chunks = chunks
                st.session_state.index = index

                status.success("PDF is ready for questions!")
                st.success(
                    f"Processed {len(pages)} pages and created "
                    f"{len(chunks)} searchable chunks."
                )
                st.rerun()

            except Exception as error:
                st.error(f"PDF processing error: {error}")

    else:
        st.success(f"Ready: {st.session_state.document_name}")

        with st.expander("View extracted PDF text"):
            for number, chunk in enumerate(st.session_state.chunks[:30], 1):
                st.markdown(
                    f"**Chunk {number} — PDF page {chunk['page']}**"
                )
                st.text(chunk["text"])
                st.divider()

# ---------------- CHAT WITH PDF ----------------
if st.session_state.index is not None:
    st.subheader("💬 Chat with your PDF")

    suggested_questions = [
        "What is the desirable dietary pattern mentioned in the PDF?",
        "What foods are included in the Pakistani food basket?",
        "What information does the preface provide about nutrition in Pakistan?"
    ]

    st.markdown("**Try a sample question:**")
    cols = st.columns(3)
    for i, sample in enumerate(suggested_questions):
        if cols[i].button(f"Question {i + 1}", use_container_width=True):
            st.session_state.pending_question = sample

    for message in st.session_state.history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    typed_question = st.chat_input(
        "Ask something about food or nutrients in your PDF..."
    )
    question = typed_question or st.session_state.pop(
        "pending_question", None
    )

    if question:
        if not api_key:
            st.warning("Enter your Groq API key in the sidebar first.")
        else:
            st.session_state.history.append({
                "role": "user",
                "content": question
            })

            with st.chat_message("user"):
                st.markdown(question)

            with st.chat_message("assistant"):
                try:
                    embedding_model = load_embedding_model()

                    with st.spinner("Searching your PDF..."):
                        retrieved = retrieve_chunks(
                            question,
                            st.session_state.chunks,
                            st.session_state.index,
                            embedding_model
                        )
                        answer = ask_groq(question, retrieved, api_key)

                    st.markdown(answer)

                    source_pages = sorted({
                        item["page"] for item in retrieved
                    })
                    st.caption(
                        "Retrieved PDF pages: " +
                        ", ".join(map(str, source_pages))
                    )

                    with st.expander("View retrieved PDF passages"):
                        for item in retrieved:
                            st.markdown(f"**Page {item['page']}**")
                            st.write(item["text"])

                    st.session_state.history.append({
                        "role": "assistant",
                        "content": answer
                    })

                except Exception as error:
                    st.error(f"Could not answer your question: {error}")

else:
    st.markdown("""
    ### What can you ask?
    - What is the desirable dietary pattern in Pakistan?
    - What foods are included in the Pakistani food basket?
    - What is the nutrient composition of a particular food?
    - Compare nutrient information for two foods.
    - Find information about energy, protein, fat, vitamins, or minerals.

    **Note:** Numerical values extracted from scanned tables may contain OCR
    errors. Always verify important values against the original PDF page.
    """)

st.divider()
st.caption(
    "NutriDoc AI | RAG-based PDF question answering | "
    "Answers are grounded in retrieved document passages."
)
