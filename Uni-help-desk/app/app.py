
import streamlit as st

from rag import UniversityRAG
from llm import generate_answer

from config import FALLBACK_MESSAGE


# Page configuration
st.set_page_config(
    page_title="University Help Desk",
    page_icon="🎓",
    layout="centered"
)


# Custom CSS
st.markdown("""
<style>

.main {
    background-color: #f8fafc;
}

.title {
    text-align: center;
    color: #2446a6;
    font-size: 34px;
    font-weight: bold;
}

.subtitle {
    text-align: center;
    color: #64748b;
    font-size: 16px;
}

[data-testid="stChatMessage"] {
    border-radius: 12px;
}

</style>
""", unsafe_allow_html=True)


# Header
st.markdown(
    '<div class="title">🎓 University Help Desk</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">'
    'Your AI-powered university information assistant'
    '</div>',
    unsafe_allow_html=True
)

st.divider()


# Initialize RAG system
@st.cache_resource
def load_rag():

    return UniversityRAG()


try:
    rag = load_rag()

except Exception as e:

    st.error(
        "Unable to load the university document database. "
        "Please check the vector_store files."
    )

    st.stop()


# Initialize chat history
if "messages" not in st.session_state:

    st.session_state.messages = []


# Sidebar
with st.sidebar:

    st.title("🎓 Help Desk")

    st.write(
        "Ask questions about university policies."
    )

    st.divider()

    st.markdown("### Available topics")

    st.write("📚 Library Policy")
    st.write("💰 Fee Policy")
    st.write("📝 Examination Policy")
    st.write("📅 Attendance Policy")
    st.write("🏠 Hostel Policy")

    st.divider()

    if st.button("Clear Chat", use_container_width=True):

        st.session_state.messages = []

        st.rerun()

    st.caption(
        "Answers are generated from available "
        "university documents."
    )


# Display previous messages
for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        st.markdown(message["content"])

        if message.get("sources"):

            st.caption(
                "📄 Sources: " +
                ", ".join(message["sources"])
            )


# Chat input
question = st.chat_input(
    "Ask your university-related question..."
)


if question:

    # Display user question
    st.session_state.messages.append({

        "role": "user",

        "content": question

    })

    with st.chat_message("user"):

        st.markdown(question)


    # Generate response
    with st.chat_message("assistant"):

        with st.spinner("Searching university documents..."):

            try:

                # Retrieve relevant chunks
                retrieved_chunks = rag.search(question)

                if not retrieved_chunks:

                    answer = FALLBACK_MESSAGE

                    sources = []

                else:

                    # Generate answer using Groq
                    answer = generate_answer(
                        question,
                        retrieved_chunks
                    )

                    # Collect unique source filenames
                    sources = list(dict.fromkeys(
                        chunk["source"]
                        for chunk in retrieved_chunks
                    ))

                st.markdown(answer)

                if sources:

                    st.caption(
                        "📄 Sources: " +
                        ", ".join(sources)
                    )

                else:

                    st.caption(
                        "📄 Sources: None — no relevant "
                        "document was found."
                    )

                # Save assistant response
                st.session_state.messages.append({

                    "role": "assistant",

                    "content": answer,

                    "sources": sources

                })

            except Exception:

                st.error(
                    "Something went wrong while generating "
                    "your answer. Please check your Groq "
                    "API configuration and try again."
                )
