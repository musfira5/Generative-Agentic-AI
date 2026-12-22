
# AI Document Assistant

A simple AI Document Assistant built using Python and Streamlit.

## Features

- Upload PDF documents.
- Upload DOCX documents.
- Upload TXT documents.
- Upload Markdown files.
- Extract document text.
- Display document information.
- Preserve PDF page numbers.
- Preview extracted text.
- Split text into overlapping chunks.
- Store filename and page metadata with every chunk.
- Preview individual chunks.
- Download chunks as CSV.

## Project Structure

AI_Document_Assistant/

    app.py
    requirements.txt
    README.md

## Requirements

- Python 3.9+
- Streamlit
- PyPDF
- Python-docx
- Pandas

## Installation

### Step 1: Open your project folder

Open the terminal in VS Code.

### Step 2: Create a virtual environment

    python -m venv venv

### Step 3: Activate environment

Windows:

    venv\Scripts\activate

### Step 4: Install libraries

    pip install -r requirements.txt

### Step 5: Run application

    streamlit run app.py

## How Text Chunking Works

Text chunking divides a large document into smaller pieces.

Example:

Chunk Size: 1000 characters

Overlap: 150 characters

The next chunk starts 850 characters after the previous chunk starts.

Overlap helps maintain context between chunks.

## Metadata

Each chunk contains:

- Chunk ID
- Filename
- Page Number
- Chunk Number
- Text Content

## Important Notes

- PDF documents are extracted page by page.
- DOCX, TXT and MD documents are extracted as one text section.
- Page numbers are not reliably available for DOCX, TXT and MD.
- OCR is not included for scanned PDFs.
- AI question answering and vector search are not included yet.

## Future Improvements

- Groq API integration.
- AI question answering.
- Text embeddings.
- FAISS vector database.
- Retrieval-Augmented Generation (RAG).
