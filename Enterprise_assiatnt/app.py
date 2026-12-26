
import streamlit as st
import os
import json
import hashlib
import re
import faiss
import numpy as np

from pathlib import Path
from io import BytesIO
from pypdf import PdfReader
from docx import Document
from sentence_transformers import SentenceTransformer
from groq import Groq


# ==========================================
# 1. APP CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Enterprise Knowledge Assistant",
    page_icon="📚",
    layout="wide"
)

FALLBACK = (
    "I cannot find the intended information from the uploaded documents"
)

CACHE_DIR = Path(".rag_cache")
CACHE_DIR.mkdir(exist_ok=True)

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
TOP_K = 5

EMBEDDING_MODEL = "all-MiniLM-L6-v2"

GROQ_MODELS = {
    "GPT-OSS 20B": "openai/gpt-oss-20b",
    "GPT-OSS 120B": "openai/gpt-oss-120b"
}


# ==========================================
# 2. CUSTOM UI
# ==========================================

st.markdown("""
<style>

.stApp {
    background-color: #F7F8FA;
    color: #20242B;
}

[data-testid="stSidebar"] {
    background-color: #EEF1F4;
}

.block-container {
    max-width: 1200px;
    padding-top: 2rem;
}

.main-heading {
    font-size: 32px;
    font-weight: 700;
    color: #20242B;
}

.subtitle {
    color: #697386;
    font-size: 15px;
}

div[data-testid="stChatMessage"] {
    border-radius: 12px;
    border: 1px solid #E2E6EB;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# 3. DOCUMENT EXTRACTION
# ==========================================

def extract_pdf(file):

    reader = PdfReader(BytesIO(file.getvalue()))

    records = []

    for page_number, page in enumerate(reader.pages, start=1):

        text = page.extract_text() or ""

        if text.strip():

            records.append({
                "text": text,
                "page": page_number,
                "section": "PDF content"
            })

    return records


def extract_docx(file):

    doc = Document(BytesIO(file.getvalue()))

    records = []

    current_section = "General"

    for paragraph in doc.paragraphs:

        text = paragraph.text.strip()

        if not text:
            continue

        style = paragraph.style.name if paragraph.style else ""

        if style.lower().startswith("heading"):
            current_section = text

        records.append({
            "text": text,
            "page": None,
            "section": current_section
        })

    # Extract tables
    for table in doc.tables:

        for row in table.rows:

            text = " | ".join(
                cell.text.strip() for cell in row.cells
            )

            if text.strip():

                records.append({
                    "text": text,
                    "page": None,
                    "section": current_section
                })

    return records


def extract_txt(file):

    text = file.getvalue().decode(
        "utf-8",
        errors="replace"
    )

    records = []

    current_section = "General"

    for line in text.splitlines():

        line = line.strip()

        if not line:
            continue

        heading = re.match(r"^#{1,6}\s+(.+)", line)

        if heading:
            current_section = heading.group(1)
            continue

        records.append({
            "text": line,
            "page": None,
            "section": current_section
        })

    return records


def extract_document(file):

    extension = Path(file.name).suffix.lower()

    if extension == ".pdf":
        return extract_pdf(file)

    elif extension == ".docx":
        return extract_docx(file)

    elif extension in [".txt", ".md"]:
        return extract_txt(file)

    else:
        raise ValueError(
            f"Unsupported file format: {extension}"
        )


# ==========================================
# 4. DOCUMENT CHUNKING
# ==========================================

def create_chunks(records, filename):

    chunks = []

    for record in records:

        text = re.sub(
            r"\s+",
            " ",
            record["text"]
        ).strip()

        start = 0

        while start < len(text):

            end = min(
                start + CHUNK_SIZE,
                len(text)
            )

            chunk_text = text[start:end].strip()

            if chunk_text:

                year_match = re.search(
                    r"\b(19\d{2}|20\d{2})\b",
                    chunk_text
                )

                chunks.append({

                    "text": chunk_text,

                    "source": filename,

                    "page": record["page"],

                    "section": record["section"],

                    "year": (
                        year_match.group(1)
                        if year_match
                        else None
                    )

                })

            if end >= len(text):
                break

            start = end - CHUNK_OVERLAP

    return chunks


# ==========================================
# 5. LOAD EMBEDDING MODEL
# ==========================================

@st.cache_resource
def load_embedding_model():

    return SentenceTransformer(
        EMBEDDING_MODEL
    )


# ==========================================
# 6. DOCUMENT FINGERPRINT
# ==========================================

def calculate_fingerprint(files):

    hasher = hashlib.sha256()

    for file in sorted(files, key=lambda x: x.name):

        hasher.update(file.name.encode())

        hasher.update(file.getvalue())

    hasher.update(
        f"{CHUNK_SIZE}-{CHUNK_OVERLAP}".encode()
    )

    return hasher.hexdigest()


# ==========================================
# 7. BUILD OR LOAD FAISS INDEX
# ==========================================

def build_knowledge_base(files):

    fingerprint = calculate_fingerprint(files)

    index_path = CACHE_DIR / f"{fingerprint}.faiss"

    chunks_path = CACHE_DIR / f"{fingerprint}.json"

    # Reuse existing index
    if index_path.exists() and chunks_path.exists():

        index = faiss.read_index(str(index_path))

        with open(chunks_path, "r", encoding="utf-8") as f:

            chunks = json.load(f)

        return index, chunks, True

    all_chunks = []

    # Extract and chunk documents
    for file in files:

        records = extract_document(file)

        chunks = create_chunks(
            records,
            file.name
        )

        all_chunks.extend(chunks)

    if not all_chunks:

        raise ValueError(
            "No readable text found in uploaded documents."
        )

    # Generate embeddings
    model = load_embedding_model()

    texts = [
        chunk["text"]
        for chunk in all_chunks
    ]

    embeddings = model.encode(

        texts,

        batch_size=32,

        show_progress_bar=False,

        normalize_embeddings=True,

        convert_to_numpy=True

    ).astype("float32")

    # Build FAISS index
    index = faiss.IndexFlatIP(
        embeddings.shape[1]
    )

    index.add(embeddings)

    # Save index and metadata
    faiss.write_index(
        index,
        str(index_path)
    )

    with open(
        chunks_path,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            all_chunks,
            f,
            ensure_ascii=False,
            indent=2
        )

    return index, all_chunks, False


# ==========================================
# 8. RETRIEVE RELEVANT DOCUMENTS
# ==========================================

def search_documents(
    question,
    index,
    chunks,
    model,
    search_scope,
    selected_document,
    selected_section
):

    query_embedding = model.encode(

        [question],

        normalize_embeddings=True,

        convert_to_numpy=True

    ).astype("float32")

    scores, indices = index.search(
        query_embedding,
        len(chunks)
    )

    results = []

    for score, idx in zip(scores[0], indices[0]):

        if idx < 0:
            continue

        chunk = chunks[int(idx)]

        # Document filter
        if (
            search_scope == "Specific document"
            and chunk["source"] != selected_document
        ):
            continue

        # Section filter
        if (
            search_scope == "Specific section / heading"
            and chunk["section"] != selected_section
        ):
            continue

        # Similarity threshold
        if float(score) < 0.28:
            continue

        results.append(chunk)

        if len(results) >= TOP_K:
            break

    return results


# ==========================================
# 9. GROQ AI RESPONSE
# ==========================================

def generate_answer(
    question,
    retrieved_chunks,
    model_name
):

    api_key = st.secrets.get(
        "GROQ_API_KEY",
        os.getenv("GROQ_API_KEY", "")
    )

    if not api_key:

        raise ValueError(
            "GROQ_API_KEY is not configured."
        )

    client = Groq(api_key=api_key)

    context = ""

    for i, chunk in enumerate(
        retrieved_chunks,
        start=1
    ):

        context += f"""
SOURCE {i}

Document: {chunk['source']}

Page: {chunk['page']}

Year: {chunk['year']}

Section: {chunk['section']}

Exact Text:
{chunk['text']}

--------------------------
"""

    system_prompt = f"""
You are an enterprise knowledge assistant.

IMPORTANT RULES:

1. Answer ONLY from the provided source documents.
2. Never use outside knowledge.
3. Never guess or make assumptions.
4. Never invent dates, numbers, policies or facts.
5. If the answer is not explicitly supported by the
   retrieved documents, respond EXACTLY with:

{FALLBACK}

6. If information is incomplete, use the fallback.
7. Keep answers clear and concise.
8. Do not create fake citations.
"""

    response = client.chat.completions.create(

        model=model_name,

        messages=[

            {
                "role": "system",
                "content": system_prompt
            },

            {
                "role": "user",
                "content": f"""
UPLOADED DOCUMENT CONTEXT:

{context}

QUESTION:

{question}
"""
            }

        ],

        temperature=0.1,

        max_tokens=1000

    )

    return response.choices[0].message.content.strip()


# ==========================================
# 10. SIDEBAR
# ==========================================

with st.sidebar:

    st.title("📚 Knowledge Workspace")

    st.markdown("### Upload Documents")

    uploaded_files = st.file_uploader(

        "Upload multiple documents",

        type=["pdf", "docx", "txt", "md"],

        accept_multiple_files=True

    )

    st.divider()

    st.markdown("### Search Filters")

    search_scope = st.selectbox(

        "Search scope",

        [
            "All documents",
            "Specific document",
            "Specific section / heading"
        ]

    )

    st.divider()

    st.markdown("### AI Model")

    selected_model = st.selectbox(

        "Select Groq model",

        list(GROQ_MODELS.keys())

    )

    st.caption(
        GROQ_MODELS[selected_model]
    )

    st.divider()

    st.caption(
        "Powered by FAISS, Sentence Transformers and Groq"
    )


# ==========================================
# 11. MAIN APPLICATION
# ==========================================

st.markdown(
    '<div class="main-heading">'
    'Enterprise Knowledge Assistant</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">'
    'Your documents. Your knowledge. '
    'Grounded AI answers.</div>',
    unsafe_allow_html=True
)

st.write("")

if not uploaded_files:

    st.info(
        "Upload your documents from the sidebar to get started."
    )

    st.stop()


# ==========================================
# 12. PROCESS DOCUMENTS
# ==========================================

try:

    with st.spinner(
        "Analyzing documents and preparing knowledge base..."
    ):

        index, chunks, cache_used = build_knowledge_base(
            uploaded_files
        )

except Exception as e:

    st.error(f"Document processing error: {e}")

    st.stop()


documents = sorted({

    chunk["source"]

    for chunk in chunks

})

sections = sorted({

    chunk["section"]

    for chunk in chunks

})


# ==========================================
# 13. FILTER OPTIONS
# ==========================================

selected_document = None

selected_section = None

if search_scope == "Specific document":

    selected_document = st.sidebar.selectbox(

        "Choose document",

        documents

    )

elif search_scope == "Specific section / heading":

    selected_section = st.sidebar.selectbox(

        "Choose section",

        sections

    )


# ==========================================
# 14. KNOWLEDGE BASE INFORMATION
# ==========================================

col1, col2, col3 = st.columns(3)

col1.metric(
    "Documents",
    len(documents)
)

col2.metric(
    "Total Chunks",
    len(chunks)
)

col3.metric(
    "Index Status",
    "Cached" if cache_used else "Created"
)

if cache_used:

    st.success(
        "Existing FAISS index loaded. No re-embedding required."
    )

else:

    st.success(
        "Documents analyzed and FAISS index created successfully."
    )


with st.expander("View uploaded document information"):

    for document in documents:

        doc_chunks = [
            c for c in chunks
            if c["source"] == document
        ]

        st.write(
            f"📄 {document} — {len(doc_chunks)} chunks"
        )


# ==========================================
# 15. CHAT INTERFACE
# ==========================================

st.divider()

st.subheader("💬 Ask your documents")

if "messages" not in st.session_state:

    st.session_state.messages = []


# Display previous messages
for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        st.markdown(message["content"])

        if message.get("sources"):

            with st.expander(
                "📑 View exact source text and metadata"
            ):

                for source in message["sources"]:

                    st.markdown(
                        f"""
**Document:** {source['source']}

**Page:** {source['page'] or 'Not available'}

**Year:** {source['year'] or 'Not identified'}

**Section:** {source['section']}
"""
                    )

                    st.code(
                        source["text"],
                        language=None
                    )


# User question
question = st.chat_input(
    "Ask anything about your uploaded documents..."
)


if question:

    st.session_state.messages.append({

        "role": "user",

        "content": question

    })

    with st.chat_message("user"):

        st.write(question)

    with st.chat_message("assistant"):

        try:

            with st.spinner(
                "Searching uploaded documents..."
            ):

                model = load_embedding_model()

                retrieved_chunks = search_documents(

                    question,

                    index,

                    chunks,

                    model,

                    search_scope,

                    selected_document,

                    selected_section

                )

            if not retrieved_chunks:

                answer = FALLBACK

            else:

                with st.spinner(
                    "Generating grounded answer..."
                ):

                    answer = generate_answer(

                        question,

                        retrieved_chunks,

                        GROQ_MODELS[selected_model]

                    )

            st.markdown(answer)

            if retrieved_chunks:

                with st.expander(
                    "📑 Exact source text and metadata",
                    expanded=True
                ):

                    for source in retrieved_chunks:

                        st.markdown(
                            f"""
**Document:** {source['source']}

**Page:** {source['page'] or 'Not available'}

**Year:** {source['year'] or 'Not identified'}

**Section:** {source['section']}
"""
                        )

                        st.code(
                            source["text"],
                            language=None
                        )

            st.session_state.messages.append({

                "role": "assistant",

                "content": answer,

                "sources": retrieved_chunks

            })

        except Exception as e:

            st.error(f"Error: {e}")


# ==========================================
# 16. CLEAR CHAT
# ==========================================

if st.session_state.messages:

    if st.button("Clear conversation"):

        st.session_state.messages = []

        st.rerun()


st.caption(
    "Enterprise Knowledge Assistant | "
    "Powered by Streamlit, Groq and FAISS"
)
