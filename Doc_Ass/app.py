
import streamlit as st
import pandas as pd
from pypdf import PdfReader
from docx import Document
from io import BytesIO

# --------------------------------
# Page Configuration
# --------------------------------

st.set_page_config(
    page_title="AI Document Assistant",
    page_icon="📄",
    layout="wide"
)

st.title("📄 AI Document Assistant")
st.write(
    "Upload your documents, extract their content, "
    "view document information, and create text chunks."
)

# --------------------------------
# PDF Extraction
# --------------------------------

def extract_pdf(file):

    reader = PdfReader(BytesIO(file.getvalue()))

    extracted_sections = []

    for page_number, page in enumerate(reader.pages, start=1):

        text = page.extract_text() or ""

        if text.strip():

            extracted_sections.append({
                "filename": file.name,
                "page": page_number,
                "text": text
            })

    return extracted_sections


# --------------------------------
# DOCX Extraction
# --------------------------------

def extract_docx(file):

    document = Document(BytesIO(file.getvalue()))

    text = "\n".join(
        paragraph.text
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    )

    # Extract tables
    for table in document.tables:

        for row in table.rows:

            row_text = " | ".join(
                cell.text for cell in row.cells
            )

            text += "\n" + row_text

    if text.strip():

        return [{
            "filename": file.name,
            "page": None,
            "text": text
        }]

    return []


# --------------------------------
# TXT Extraction
# --------------------------------

def extract_txt(file):

    text = file.getvalue().decode(
        "utf-8",
        errors="replace"
    )

    if text.strip():

        return [{
            "filename": file.name,
            "page": None,
            "text": text
        }]

    return []


# --------------------------------
# Markdown Extraction
# --------------------------------

def extract_md(file):

    text = file.getvalue().decode(
        "utf-8",
        errors="replace"
    )

    if text.strip():

        return [{
            "filename": file.name,
            "page": None,
            "text": text
        }]

    return []


# --------------------------------
# Text Chunking
# --------------------------------

def split_into_chunks(
    extracted_sections,
    chunk_size=1000,
    overlap=150
):

    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "Overlap must be smaller than chunk size."
        )

    chunks = []

    step = chunk_size - overlap

    for section in extracted_sections:

        text = section["text"]

        start = 0
        chunk_number = 1

        while start < len(text):

            chunk_text = text[start:start + chunk_size]

            if chunk_text.strip():

                chunks.append({

                    "chunk_id": len(chunks) + 1,

                    "filename": section["filename"],

                    "page": section["page"],

                    "chunk_number": chunk_number,

                    "text": chunk_text

                })

            start += step
            chunk_number += 1

    return chunks


# --------------------------------
# Sidebar Settings
# --------------------------------

st.sidebar.title("⚙️ Settings")

chunk_size = st.sidebar.slider(
    "Chunk Size",
    min_value=300,
    max_value=3000,
    value=1000,
    step=100
)

overlap = st.sidebar.slider(
    "Chunk Overlap",
    min_value=0,
    max_value=min(800, chunk_size - 1),
    value=min(150, chunk_size - 1),
    step=25
)

st.sidebar.info(
    "Chunk overlap helps preserve context "
    "between neighboring chunks."
)


# --------------------------------
# Document Upload
# --------------------------------

st.subheader("📂 Upload Documents")

uploaded_files = st.file_uploader(
    "Choose PDF, DOCX, TXT or MD files",
    type=["pdf", "docx", "txt", "md"],
    accept_multiple_files=True
)


if uploaded_files:

    all_sections = []
    document_info = []

    # Process each uploaded file
    for file in uploaded_files:

        extension = file.name.lower().rsplit(".", 1)[-1]

        try:

            if extension == "pdf":

                sections = extract_pdf(file)

            elif extension == "docx":

                sections = extract_docx(file)

            elif extension == "txt":

                sections = extract_txt(file)

            elif extension == "md":

                sections = extract_md(file)

            else:

                sections = []

            all_sections.extend(sections)

            full_text = "\n".join(
                section["text"] for section in sections
            )

            document_info.append({

                "Filename": file.name,

                "Type": extension.upper(),

                "Pages / Sections": (
                    len(sections) if extension == "pdf"
                    else "N/A"
                ),

                "Words": len(full_text.split()),

                "Characters": len(full_text),

                "Status": (
                    "Extracted" if full_text.strip()
                    else "No text found"
                )

            })

        except Exception as error:

            document_info.append({

                "Filename": file.name,
                "Type": extension.upper(),
                "Pages / Sections": "N/A",
                "Words": 0,
                "Characters": 0,
                "Status": f"Error: {error}"

            })


    # --------------------------------
    # Document Information
    # --------------------------------

    st.subheader("📊 Document Information")

    st.dataframe(
        pd.DataFrame(document_info),
        use_container_width=True,
        hide_index=True
    )

    successful_files = {
        row["Filename"]
        for row in document_info
        if row["Status"] == "Extracted"
    }

    valid_sections = [
        section for section in all_sections
        if section["filename"] in successful_files
    ]

    if valid_sections:

        # --------------------------------
        # Extracted Text Preview
        # --------------------------------

        st.subheader("📖 Extracted Document Text")

        selected_file = st.selectbox(
            "Select Document",
            sorted(successful_files)
        )

        selected_sections = [
            section for section in valid_sections
            if section["filename"] == selected_file
        ]

        for section in selected_sections:

            heading = (
                f"Page {section['page']}"
                if section["page"] is not None
                else "Document Content"
            )

            with st.expander(heading):

                st.text_area(
                    "Extracted Text",
                    value=section["text"],
                    height=200,
                    key=f"preview_{selected_file}_{section['page']}"
                )


        # --------------------------------
        # Create Text Chunks
        # --------------------------------

        st.subheader("✂️ Document Text Chunking")

        chunks = split_into_chunks(
            valid_sections,
            chunk_size,
            overlap
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Documents",
            len(successful_files)
        )

        col2.metric(
            "Extracted Sections",
            len(valid_sections)
        )

        col3.metric(
            "Total Chunks",
            len(chunks)
        )


        # --------------------------------
        # Chunk Information
        # --------------------------------

        chunk_data = []

        for chunk in chunks:

            chunk_data.append({

                "Chunk ID": chunk["chunk_id"],

                "Filename": chunk["filename"],

                "Page": (
                    chunk["page"]
                    if chunk["page"] is not None
                    else "N/A"
                ),

                "Chunk Number": chunk["chunk_number"],

                "Characters": len(chunk["text"])

            })

        st.subheader("📋 Chunk Information")

        st.dataframe(
            pd.DataFrame(chunk_data),
            use_container_width=True,
            hide_index=True
        )


        # --------------------------------
        # Chunk Preview
        # --------------------------------

        st.subheader("🔍 Preview Chunk")

        selected_chunk_id = st.number_input(
            "Enter Chunk ID",
            min_value=1,
            max_value=len(chunks),
            value=1,
            step=1
        )

        selected_chunk = chunks[
            int(selected_chunk_id) - 1
        ]

        st.write(
            f"**Filename:** {selected_chunk['filename']}"
        )

        st.write(
            f"**Page:** {selected_chunk['page'] if selected_chunk['page'] is not None else 'N/A'}"
        )

        st.text_area(
            "Chunk Content",
            value=selected_chunk["text"],
            height=220
        )


        # --------------------------------
        # Download Chunks
        # --------------------------------

        st.subheader("⬇️ Download Chunks")

        csv_data = pd.DataFrame(chunks).to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            label="Download Chunks CSV",
            data=csv_data,
            file_name="document_chunks.csv",
            mime="text/csv"
        )

    else:

        st.warning(
            "No readable text was extracted from the uploaded documents."
        )

else:

    st.info(
        "Please upload a document to get started."
    )


# --------------------------------
# Footer
# --------------------------------

st.divider()

st.caption(
    "AI Document Assistant | Document Extraction & Text Chunking"
)

st.caption(
    "Note: PDF page numbers are preserved. "
    "DOCX, TXT and MD page numbers are not reliably available. "
    "Scanned PDFs require OCR, which is not included."
)
