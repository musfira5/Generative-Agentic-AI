"""Groq client + helper functions used by every feature."""
import json
import os
import re

import streamlit as st
from dotenv import load_dotenv
from groq import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    Groq,
    RateLimitError,
)

load_dotenv()  # reads .env when running locally

# Free models available on Groq (names can change - check console.groq.com/docs/models)
AVAILABLE_MODELS = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "llama-3.1-8b-instant",
]
DEFAULT_MODEL = AVAILABLE_MODELS[0]


class LLMError(Exception):
    """An error with a message that is safe to show to the student."""


def get_api_key():
    """Look for the key in Streamlit secrets first, then in the environment/.env."""
    try:
        key = st.secrets.get("GROQ_API_KEY")
    except Exception:  # no secrets file locally
        key = None
    return key or os.getenv("GROQ_API_KEY")


@st.cache_resource(show_spinner=False)
def _make_client(api_key: str) -> Groq:
    return Groq(api_key=api_key)


def get_client() -> Groq:
    key = get_api_key()
    if not key:
        raise LLMError("No Groq API key found. Add GROQ_API_KEY to .env or Streamlit secrets.")
    return _make_client(key)


def _friendly(err: Exception) -> str:
    """Turn technical API errors into messages a student can understand."""
    if isinstance(err, AuthenticationError):
        return "Your Groq API key is invalid. Please check it and try again."
    if isinstance(err, RateLimitError):
        return "Rate limit reached (free tier). Wait a minute, or pick a different model in the sidebar."
    if isinstance(err, APIConnectionError):
        return "Could not connect to Groq. Check your internet connection."
    if isinstance(err, APIStatusError):
        return f"Groq returned an error (code {err.status_code}). Try another model from the sidebar."
    return f"Something went wrong: {err}"


def chat_completion(messages, model, temperature=0.4, max_tokens=4096) -> str:
    """Send messages and return the full reply as text."""
    try:
        resp = get_client().chat.completions.create(
            model=model, messages=messages, temperature=temperature, max_tokens=max_tokens
        )
        return (resp.choices[0].message.content or "").strip()
    except LLMError:
        raise
    except Exception as e:
        raise LLMError(_friendly(e)) from e


def ask(system: str, user: str, model: str, temperature=0.4, max_tokens=4096) -> str:
    """Shortcut: one system prompt + one user message."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    return chat_completion(messages, model, temperature, max_tokens)


def stream_chat(messages, model, temperature=0.5, max_tokens=4096):
    """Generator that yields the reply piece by piece (for st.write_stream)."""
    try:
        stream = get_client().chat.completions.create(
            model=model, messages=messages, temperature=temperature,
            max_tokens=max_tokens, stream=True,
        )
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
    except LLMError:
        raise
    except Exception as e:
        raise LLMError(_friendly(e)) from e


def extract_json(text: str):
    """Parse JSON even if the model wrapped it in ```json fences or added extra text."""
    text = re.sub(r"```(?:json)?", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Fall back to the outermost [...] or {...}
    starts = [i for i in (text.find("["), text.find("{")) if i != -1]
    if not starts:
        raise ValueError("No JSON found in the reply")
    start = min(starts)
    end = max(text.rfind("]"), text.rfind("}"))
    return json.loads(text[start:end + 1])


def ask_json(system: str, user: str, model: str, validator, retries: int = 2):
    """Ask for JSON, parse + validate it, and retry with feedback if it is invalid."""
    prompt = user
    for _ in range(retries + 1):
        raw = ask(system, prompt, model, temperature=0.3)
        try:
            return validator(extract_json(raw))
        except (ValueError, KeyError, TypeError) as e:  # JSONDecodeError is a ValueError
            prompt = (
                f"{user}\n\nYour previous reply was invalid ({e}). "
                "Return ONLY valid JSON in exactly the requested format."
            )
    raise LLMError("The AI returned an invalid format several times. Please try again.")
