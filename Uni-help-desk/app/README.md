
# 🎓 University Help Desk Chatbot

An AI-powered University Help Desk chatbot built using
Retrieval-Augmented Generation (RAG).

Students can ask questions about university policies
and receive answers based on university documents.

## Features

- AI-powered question answering
- Retrieval-Augmented Generation (RAG)
- FAISS vector database
- Sentence Transformers embeddings
- Groq LLM integration
- Source document references
- No document uploads
- No document modification
- Fallback response when information is unavailable

## Technologies

- Python
- Streamlit
- Groq API
- FAISS
- Sentence Transformers
- all-MiniLM-L6-v2

## Project Structure

```text
app/
│
├── app.py
├── rag.py
├── llm.py
├── config.py
├── requirements.txt
├── README.md
├── .gitignore
│
└── vector_store/
    ├── index.faiss
    └── chunks.json
