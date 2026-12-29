"""Flashcards: generate Q&A cards and flip through them."""
import random

import streamlit as st

from modules.llm import LLMError, ask_json
from prompts import FLASHCARD_SYSTEM
from utils.pdf_reader import get_topic_or_notes


def _validate(data):
    if isinstance(data, dict):
        data = data.get("flashcards", data.get("cards", []))
    if not isinstance(data, list) or not data:
        raise ValueError("expected a non-empty list of cards")
    cards = [{"front": str(c["front"]).strip(), "back": str(c["back"]).strip()} for c in data]
    if any(not c["front"] or not c["back"] for c in cards):
        raise ValueError("cards must have text on both sides")
    return cards


# Button callbacks (run before the page re-renders)
def _flip():
    st.session_state.card_flipped = not st.session_state.card_flipped


def _go(step: int):
    ss = st.session_state
    ss.card_idx = (ss.card_idx + step) % len(ss.cards)
    ss.card_flipped = False


def _shuffle():
    random.shuffle(st.session_state.cards)
    st.session_state.card_idx = 0
    st.session_state.card_flipped = False


def render(model: str):
    st.header("🃏 Flashcards")
    ss = st.session_state
    ss.setdefault("cards", [])
    ss.setdefault("card_idx", 0)
    ss.setdefault("card_flipped", False)

    source = get_topic_or_notes("flash")
    n = st.slider("Number of cards", 5, 20, 10)

    if st.button("Generate flashcards", type="primary"):
        if not source:
            st.warning("Please enter a topic or provide some notes first.")
        else:
            try:
                with st.spinner("Creating flashcards..."):
                    user_msg = f"Create {n} flashcards.\n\nSOURCE:\n{source}"
                    ss.cards = ask_json(FLASHCARD_SYSTEM, user_msg, model, _validate)
                ss.card_idx, ss.card_flipped = 0, False
            except LLMError as e:
                st.error(str(e))

    if ss.cards:
        st.divider()
        card = ss.cards[ss.card_idx]
        st.caption(f"Card {ss.card_idx + 1} of {len(ss.cards)}")
        with st.container(border=True):
            if ss.card_flipped:
                st.markdown("##### Answer")
                st.markdown(f"### {card['back']}")
            else:
                st.markdown("##### Question")
                st.markdown(f"### {card['front']}")

        c1, c2, c3, c4 = st.columns(4)
        c1.button("⬅️ Previous", on_click=_go, args=(-1,))
        c2.button("🔄 Flip", on_click=_flip, type="primary")
        c3.button("Next ➡️", on_click=_go, args=(1,))
        c4.button("🔀 Shuffle", on_click=_shuffle)
