# NutriDoc AI

A Streamlit RAG application for asking questions about the
Food Composition Table for Pakistan PDF.

## Features

- Upload a PDF, including scanned PDFs.
- Extract selectable text with PyMuPDF.
- Use RapidOCR for scanned page images (no separate Tesseract installation).
- Preserve PDF page numbers in extracted chunks.
- Create embeddings with Sentence Transformers.
- Retrieve relevant passages with FAISS.
- Generate answers with GPT-OSS 20B through Groq.
- Show retrieved passages and source page numbers.

## Run locally

1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Install packages:

   ```bash
   pip install -r requirements.txt
   ```

4. Run:

   ```bash
   streamlit run app.py
   ```

5. Upload `Book_Food_Composition_Table_for_Pakistan_.pdf` in the sidebar.
6. Enter your Groq API key and click **Process PDF**.
7. Ask questions in the chat box.

Get a Groq API key at https://console.groq.com/keys.

## Deploy on Streamlit Community Cloud

1. Push `app.py`, `requirements.txt`, and `README.md` to GitHub.
2. Create an app at https://share.streamlit.io/.
3. Select the repository and `app.py`.
4. In App settings → Secrets, add:

   ```toml
   GROQ_API_KEY = "your_groq_api_key"
   ```

5. Deploy and upload the PDF through the app.

## Notes

- No Tesseract executable or `packages.txt` is required in this version.
- The PDF is processed in memory and is not permanently saved by this app.
- OCR may misread small digits or table columns. Check important values
  against the original PDF page.
- GPT-OSS API access and limits depend on the Groq account and current plan.
