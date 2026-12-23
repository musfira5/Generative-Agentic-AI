# NutriDoc AI — Pakistan Food Composition Assistant

A Streamlit RAG application that answers questions using an uploaded PDF.
It supports scanned PDFs through Tesseract OCR and uses FAISS for retrieval
and Groq GPT-OSS 20B for answer generation.

## Files

- `app.py` — Streamlit application
- `requirements.txt` — Python dependencies
- `packages.txt` — Linux OCR dependency for Streamlit Community Cloud

## Run locally

1. Install Python 3.10 or newer.
2. Install Tesseract OCR and make sure it is available in PATH.
3. Install Python packages:

   ```bash
   pip install -r requirements.txt
   ```

4. Run:

   ```bash
   streamlit run app.py
   ```

5. Upload the PDF in the sidebar and enter your Groq API key.

## Groq API key

Create an API key at https://console.groq.com/keys.

For local use, enter it in the app sidebar.

For Streamlit Community Cloud:
1. Open your deployed app.
2. Open App settings → Secrets.
3. Add:

   ```toml
   GROQ_API_KEY = "your_groq_api_key"
   ```

Do not commit your API key to GitHub.

## Deploy to Streamlit Community Cloud

1. Upload `app.py`, `requirements.txt`, and `packages.txt` to a GitHub repository.
2. Open https://share.streamlit.io/.
3. Select the repository and choose `app.py` as the entrypoint.
4. Add `GROQ_API_KEY` in the app's Secrets settings.
5. Deploy, then upload your PDF through the app.

## Important notes

- The PDF is processed in memory; the app does not permanently store uploads.
- Scanned pages are OCR-processed. OCR can misread small digits and table columns.
  Always verify important nutrition values against the original PDF page.
- GPT-OSS 20B is called through Groq. API access and usage limits depend on
  the current Groq account and plan.
