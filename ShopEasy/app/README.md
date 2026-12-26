# ShopEasy Support Chatbot

A RAG chatbot that answers only from ShopEasy's policy documents.
Uses FAISS, all-MiniLM-L6-v2, Groq and Streamlit.

## Run locally
1. `pip install -r requirements.txt`
2. Create `.streamlit/secrets.toml` containing `GROQ_API_KEY = "your-key"`
3. `streamlit run app.py`

## Deploy on Streamlit Cloud
1. Push this folder to GitHub.
2. Create an app with `app.py` as the main file.
3. Add `GROQ_API_KEY` under Secrets.

## Updating policies
Rebuild `index.faiss` and `chunks.json` in Colab, then replace `vector_store/`.
