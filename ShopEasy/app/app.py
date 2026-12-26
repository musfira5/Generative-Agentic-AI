import streamlit as st

import config
from llm import generate_answer
from rag import Retriever

st.set_page_config(page_title="ShopEasy Support", page_icon="🛒")
st.title("🛒 ShopEasy Support")
st.caption("Ask about shipping, returns, refunds, payments, orders or warranty.")


@st.cache_resource(show_spinner="Loading policies...")
def load_retriever():
    return Retriever()


def show(message):
    with st.chat_message(message["role"]):
        st.markdown(message["content"].replace("$", "\\$"))
        if message.get("sources"):
            st.caption("Source: " + ", ".join(message["sources"]))


retriever = load_retriever()
st.session_state.setdefault("messages", [])
for message in st.session_state.messages:
    show(message)

question = st.chat_input("Type your question",
                         max_chars=config.MAX_QUESTION_CHARS)
if question:
    user_message = {"role": "user", "content": question}
    st.session_state.messages.append(user_message)
    show(user_message)

    answer, sources = config.FALLBACK, []
    try:
        passages = retriever.search(question)
        if passages:
            with st.spinner("Checking our policies..."):
                answer = generate_answer(question, passages)
            if "couldn't find this" not in answer.replace("’", "'"):
                sources = sorted({p["source"] for p in passages})
    except Exception as error:
        print("Error:", error)
        answer = ("Sorry, something went wrong. Please try again shortly "
                  f"or contact {config.SUPPORT_EMAIL}")

    reply = {"role": "assistant", "content": answer, "sources": sources}
    st.session_state.messages.append(reply)
    show(reply)
