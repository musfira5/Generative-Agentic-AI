
import streamlit as st

st.set_page_config(
    page_title="DocuMind AI",
    page_icon="📚",
    layout="wide"
)

st.markdown("""
<style>
.hero {
    background: linear-gradient(120deg, #263b70, #583b91);
    padding: 50px 25px;
    border-radius: 20px;
    text-align: center;
    color: white;
}
.hero h1 {
    color: white;
    font-size: 38px;
}
.hero p {
    color: #e0e7ff;
    font-size: 17px;
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
    <h1>📚 DocuMind AI</h1>
    <h1>Understand Your PDFs. Ask Anything.</h1>
    <p>Upload your document, explore its knowledge, and get intelligent AI-powered answers.</p>
    <p>Built with Streamlit, Groq, Sentence Transformers and FAISS.</p>
    <p>Intelligent document understanding powered by RAG.</p>
</div>
""", unsafe_allow_html=True)

st.success("HTML rendering is working correctly!")
