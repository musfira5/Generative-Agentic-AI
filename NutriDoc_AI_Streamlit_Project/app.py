import os
import io
import hashlib

import streamlit as st
import fitz  # PyMuPDF
import pytesseract
from PIL import Image, ImageEnhance, ImageFilter
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer
from groq import Groq


# -------------------- PAGE CONFIGURATION --------------------
st.set_page_config(
    page_title="NutriDoc AI | Pakistan Food Assistant",
    page_icon="🥗",
    layout="wide",
)

# -------------------- CUSTOM DESIGN --------------------
st.markdown(
    """
    <style>
    .stApp {
        background: #f5f7fb;
        color: #172033;
    }
    [data-testid="stSidebar"] {
        background: #eaf0fa;
        border-right: 1px solid #d8e1f0;
    }
    .main-title {
        font-size: 2.35rem;
        font-weight: 800;
        color: #172554;
        margin-bottom: 0.2rem;
    }
    .subtitle {
        color: #52627a;
        font-size: 1.02rem;
        margin-bottom: 1.3rem;
    }
    .info-card {
        background: white;
        border: 1px solid #dce5f2;
        border-radius: 14px;
        padding: 16px 18px;
        margin-bottom: 12px;
    }
    div.stButton > button {
        background: #3157c8;
        color: white;
        border: 0;
        border-radius: 9px;
        font-weight: 600;
    }
    div.stButton > button:hover {
        background: #2446aa;
        color: white;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# -------------------- SETTINGS --------------------
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
GROQ_MODEL = "openai/gpt-oss-20b"
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150
TOP_K = 5


# -------------------- LOAD EMBEDDING MODEL --------------------
@st.cache_resource(show_spinner="Loading the embedding model...")
def load_embedding_model():
    return SentenceTransformer(MODEL_NAME)


# -------------------- PDF TEXT EXTRACTION --------------------
def extract_pdf_pages(pdf_bytes, progress_bar, status_text):
    """
    Extract text page by page.
    If a page has no usable text layer, OCR reads the scanned page.
    Returns a list containing page number and extracted text.
    """
    document = fitz.open(stream=pdf_bytes, filetype="pdf")
    extracted_pages = []

    for page_index, page in enumerate(document):
        page_text = page.get_text("text").strip()

        # Scanned pages usually have no usable text layer.
        if len(page_text) < 40:
            status_text.text(
                f"Reading scanned page {page_index + 1} of {len(document)} with OCR..."
            )

            # Render page as an image for OCR.
            pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            image = Image.open(io.BytesIO(pixmap.tobytes("png"))).convert("L")
            image = ImageEnhance.Contrast(image).enhance(1.7)
            image = image.filter(ImageFilter.SHARPEN)

            # English OCR is used for the main tables and English headings.
            page_text = pytesseract.image_to_string(
                image,
                lang="eng",
                config="--psm 6",
            ).strip()

        if page_text:
            extracted_pages.append(
                {
                    "page": page_index + 1,
                    "text": page_text,
                }
            )

        progress_bar.progress((page_index + 1) / len(document))

    document.close()
    return extracted_pages


# -------------------- TEXT CHUNKING --------------------
def create_chunks(pages):
    """Split each page into overlapping chunks and keep its page number."""
    chunks = []

    for page_data in pages:
        text = page_data["text"]
        start = 0

        while start < len(text):
            end = start + CHUNK_SIZE
            chunk_text = text[start:end].strip()

            if chunk_text:
                chunks.append(
                    {
                        "text": chunk_text,
                        "page": page_data["page"],
                    }
                )

            start += CHUNK_SIZE - CHUNK_OVERLAP

    return chunks


# -------------------- CREATE FAISS SEARCH INDEX --------------------
def build_vector_index(chunks, embedding_model):
    texts = [item["text"] for item in chunks]

    embeddings = embedding_model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    embeddings = np.asarray(embeddings, dtype="float32")
    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)

    return index


# -------------------- RETRIEVE RELEVANT CHUNKS --------------------
def retrieve_context(question, chunks, index, embedding_model):
    question_vector = embedding_model.encode(
        [question],
        convert_to_numpy=True,
        normalize_embeddings=True,
    )
    question_vector = np.asarray(question_vector, dtype="float32")

    number_to_search = min(TOP_K, len(chunks))
    scores, positions = index.search(question_vector, number_to_search)

    results = []
    for score, position in zip(scores[0], positions[0]):
        if position >= 0:
            item = chunks[int(position)]
            results.append(
                {
                    "text": item["text"],
                    "page": item["page"],
                    "score": float(score),
                }
            )

    return results


# -------------------- ASK GROQ --------------------
def generate_answer(question, retrieved_chunks, api_key):
    client = Groq(api_key=api_key)

    context_parts = []
    for item in retrieved_chunks:
        context_parts.append(
            f"[PDF page {item['page']}]\n{item['text']}"
        )

    context = "\n\n".join(context_parts)

    prompt = f"""
You are NutriDoc AI, an assistant that answers questions using the
uploaded Food Composition Table for Pakistan PDF.

Rules:
1. Answer using only the PDF context provided below.
2. Do not invent nutritional values, units, food names, or facts.
3. If the answer is not clearly present in the context, say:
   "I could not find this information in the uploaded PDF."
4. Preserve the units shown in the document.
5. Mention the PDF page number(s) used.
6. If OCR text looks unclear or a table value may have been misread,
   clearly tell the user to verify that value against the original page.
7. Do not provide medical diagnosis or personalized medical treatment.

PDF CONTEXT:
{context}

USER QUESTION:
{question}

Give a clear, helpful answer. For nutritional values, explain that the
table reports amounts per 100 g of edible portion when that is what
the retrieved table states.
"""

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt,
            }
        ],
        temperature=0.2,
        max_completion_tokens=1200,
    )

    return response.choices[0].message.content


# -------------------- SESSION STATE --------------------
if "chunks" not in st.session_state:
    st.session_state.chunks = None
if "faiss_index" not in st.session_state:
    st.session_state.faiss_index = None
if "document_name" not in st.session_state:
    st.session_state.document_name = None
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "document_hash" not in st.session_state:
    st.session_state.document_hash = None


# -------------------- SIDEBAR --------------------
with st.sidebar:
    st.markdown("## 🥗 NutriDoc AI")
    st.caption("Pakistan Food Composition Assistant")
    st.markdown("---")

    st.markdown("### 1. Add your PDF")
    uploaded_file = st.file_uploader(
        "Upload a food composition PDF",
        type=["pdf"],
        help="Scanned PDFs are supported through OCR.",
    )

    st.markdown("### 2. Groq API key")
    try:
        saved_api_key = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        saved_api_key = ""

    api_key = st.text_input(
        "Enter your Groq API key",
        value=saved_api_key,
        type="password",
        help="For deployment, save this as GROQ_API_KEY in Streamlit Secrets.",
    )

    st.markdown("---")
    st.markdown("### How it works")
    st.caption(
        "PDF → Text/OCR → Chunks → Embeddings → FAISS Search → Groq GPT-OSS"
    )

    if st.button("Clear chat", use_container_width=True):
        st.session_state.chat_history = []
        st.rerun()


# -------------------- MAIN PAGE --------------------
st.markdown(
    '<div class="main-title">🥗 NutriDoc AI</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="subtitle">Ask questions about food, nutrients, and '
    'Pakistan food composition tables.</div>',
    unsafe_allow_html=True,
)

left, middle, right = st.columns(3)
with left:
    st.markdown(
        '<div class="info-card"><b>📄 PDF Understanding</b><br>'
        '<span>Read digital and scanned PDFs.</span></div>',
        unsafe_allow_html=True,
    )
with middle:
    st.markdown(
        '<div class="info-card"><b>🔎 Smart Retrieval</b><br>'
        '<span>Find relevant pages using FAISS.</span></div>',
        unsafe_allow_html=True,
    )
with right:
    st.markdown(
        '<div class="info-card"><b>🤖 AI Answers</b><br>'
        '<span>Generate grounded answers with GPT-OSS.</span></div>',
        unsafe_allow_html=True,
    )

# -------------------- PROCESS UPLOADED PDF --------------------
if uploaded_file is not None:
    pdf_bytes = uploaded_file.getvalue()
    current_hash = hashlib.sha256(pdf_bytes).hexdigest()

    if st.session_state.document_hash != current_hash:
        st.session_state.chunks = None
        st.session_state.faiss_index = None
        st.session_state.chat_history = []
        st.session_state.document_hash = current_hash
        st.session_state.document_name = uploaded_file.name

    if st.session_state.faiss_index is None:
        st.info(
            "Your PDF is ready. Select **Process PDF** to extract its text "
            "and prepare it for question answering."
        )

        if st.button("⚙️ Process PDF", type="primary"):
            try:
                embedding_model = load_embedding_model()

                progress = st.progress(0)
                status = st.empty()

                with st.spinner("Extracting PDF content. Scanned pages may take a while..."):
                    pages = extract_pdf_pages(pdf_bytes, progress, status)

                if not pages:
                    st.error(
                        "No readable text was found. Please check the PDF "
                        "quality or try a clearer scan."
                    )
                    st.stop()

                status.text("Creating text chunks...")
                chunks = create_chunks(pages)

                if not chunks:
                    st.error("No text chunks could be created from this PDF.")
                    st.stop()

                status.text("Creating searchable vectors...")
                vector_index = build_vector_index(chunks, embedding_model)

                st.session_state.chunks = chunks
                st.session_state.faiss_index = vector_index
                st.session_state.document_name = uploaded_file.name

                status.success("PDF processing completed!")
                st.success(
                    f"Successfully processed {len(pages)} pages and "
                    f"created {len(chunks)} searchable text chunks."
                )
                st.rerun()

            except pytesseract.TesseractNotFoundError:
                st.error(
                    "Tesseract OCR was not found. Install it locally or "
                    "add tesseract-ocr to packages.txt for Streamlit Cloud."
                )
            except Exception as error:
                st.error(f"PDF processing failed: {error}")

# -------------------- DOCUMENT INFORMATION --------------------
if st.session_state.faiss_index is not None:
    st.success(f"Active document: {st.session_state.document_name}")

    with st.expander("📚 View extracted document text"):
        for chunk_number, chunk in enumerate(st.session_state.chunks[:20], start=1):
            st.markdown(f"**Chunk {chunk_number} — PDF page {chunk['page']}**")
            st.text(chunk["text"])
            st.divider()

    st.markdown("## 💬 Ask your document")

    # Display previous messages.
    for message in st.session_state.chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    question = st.chat_input(
        "Example: How much protein is present in 100g of chickpeas?"
    )

    if question:
        if not api_key:
            st.warning(
                "Please add your Groq API key in the sidebar before asking questions."
            )
        else:
            st.session_state.chat_history.append(
                {"role": "user", "content": question}
            )

            with st.chat_message("user"):
                st.markdown(question)

            with st.chat_message("assistant"):
                try:
                    embedding_model = load_embedding_model()

                    with st.spinner("Searching the PDF and preparing your answer..."):
                        retrieved = retrieve_context(
                            question,
                            st.session_state.chunks,
                            st.session_state.faiss_index,
                            embedding_model,
                        )
                        answer = generate_answer(question, retrieved, api_key)

                    st.markdown(answer)

                    st.markdown("**Retrieved PDF sources**")
                    source_pages = sorted(
                        set(item["page"] for item in retrieved)
                    )
                    st.caption(
                        "Relevant PDF pages: "
                        + ", ".join(str(page) for page in source_pages)
                    )

                    with st.expander("See retrieved context"):
                        for item in retrieved:
                            st.markdown(
                                f"**PDF page {item['page']} "
                                f"(similarity: {item['score']:.3f})**"
                            )
                            st.write(item["text"])

                    st.session_state.chat_history.append(
                        {"role": "assistant", "content": answer}
                    )

                except Exception as error:
                    st.error(f"Could not generate an answer: {error}")

else:
    st.markdown(
        """
        <div class="info-card">
        <h3>👋 Welcome!</h3>
        Upload your PDF from the sidebar, add your Groq API key, and process
        the document to begin asking questions.
        <br><br>
        <b>Tip:</b> This project uses OCR because many food composition
        tables are scanned page images rather than selectable PDF text.
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("---")
st.caption(
    "NutriDoc AI • RAG-based document assistant • "
    "Answers are limited to retrieved PDF content and should be checked "
    "against the original table when OCR is unclear."
)
