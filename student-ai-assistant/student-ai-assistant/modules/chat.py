"""Chat Tutor: a chatbot with conversation memory and download."""
import datetime as dt

import streamlit as st

from modules.llm import LLMError, stream_chat
from prompts import CHAT_SYSTEM

MAX_HISTORY = 20  # how many past messages we send to the model (its "memory")


def _chat_to_text(history) -> str:
    """Turn the conversation into a plain-text transcript."""
    lines = [f"Chat Tutor conversation - {dt.datetime.now():%Y-%m-%d %H:%M}", "=" * 50, ""]
    for msg in history:
        who = "You" if msg["role"] == "user" else "Tutor"
        lines += [f"{who}:", msg["content"], ""]
    return "\n".join(lines)


def render(model: str):
    st.header("💬 Chat Tutor")
    st.caption("Ask me to explain any topic. I remember our conversation.")

    history = st.session_state.setdefault("chat_history", [])

    if st.button("🗑️ Clear conversation"):
        st.session_state.chat_history = []
        st.rerun()

    if not history:
        st.info("Try: *Explain recursion like I'm 12* or *What is the difference between mitosis and meiosis?*")

    for msg in history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if prompt := st.chat_input("Ask a question..."):
        history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        messages = [{"role": "system", "content": CHAT_SYSTEM}] + history[-MAX_HISTORY:]
        with st.chat_message("assistant"):
            try:
                reply = st.write_stream(stream_chat(messages, model))
            except LLMError as e:
                st.error(str(e))
                history.pop()  # remove the unanswered question
                return
        history.append({"role": "assistant", "content": reply})

    # Placed last so the download always includes the newest reply
    if history:
        st.download_button(
            "⬇️ Download conversation",
            _chat_to_text(history),
            file_name=f"chat_{dt.datetime.now():%Y%m%d_%H%M}.txt",
            mime="text/plain",
        )
