import io
import hashlib

import streamlit as st
import fitz
import numpy as np
import faiss
import pytesseract
from PIL import Image, ImageEnhance, ImageFilter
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
