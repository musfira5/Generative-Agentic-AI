import os
import re
import urllib.parse
from typing import Any
from urllib.parse import quote

import requests
import streamlit as st
from groq import Groq

# ---------------------------------------------------------------------------
# App & API Constants
# ---------------------------------------------------------------------------
APP_TITLE = "LinkedIn Post Agent"
GROQ_MODEL = "openai/gpt-oss-120b"

LINKEDIN_AUTH_URL = "https://www.linkedin.com/oauth/v2/authorization"
LINKEDIN_TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
LINKEDIN_USERINFO_URL = "https://api.linkedin.com/v2/userinfo"
LINKEDIN_POSTS_URL = "https://api.linkedin.com/rest/posts"
LINKEDIN_SCOPES = "openid profile w_member_social"
LINKEDIN_API_VERSION = "202606"

MAX_LINKEDIN_CHARS = 3000
CHUNK_MAX_CHARS = 2950

SYSTEM_PROMPT = """You are an elite LinkedIn SEO copywriter and inbound lead-generation strategist.
Write high-performing, human, authoritative LinkedIn posts that earn saves, thoughtful comments, and qualified DMs.

Structure every post with:
1. A strong 2-line keyword-rich hook (no clickbait fluff, clear outcome or tension).
2. Scannable practical insights using short paragraphs and concise bullet points (- ) with real frameworks, metrics, or examples.
3. A low-friction CTA inviting readers to comment a keyword or DM for a breakdown.
4. 3 to 5 relevant, niche-specific hashtags at the bottom.

Formatting rules:
- Keep paragraphs 1–2 sentences max.
- Avoid corporate buzzwords, emojis on every line, and markdown code fences.
- Write directly in plain text/markdown so the app's LinkedIn formatter can convert emphasis cleanly."""


# ---------------------------------------------------------------------------
# Configuration & ASCII Guardrails
# ---------------------------------------------------------------------------
def _clean_ascii_secret(value: Any) -> str:
    """Strip non-ASCII characters and whitespace to prevent httpx/requests header crashes."""
    if value is None:
        return ""
    text = str(value)
    return "".join(ch for ch in text if ord(ch) < 128).strip()


def get_secret(key: str) -> str:
    """Read configuration strictly from st.secrets with os.environ fallback."""
    try:
        if key in st.secrets:
            val = _clean_ascii_secret(st.secrets[key])
            if val:
                return val
    except Exception:
        pass
    return _clean_ascii_secret(os.environ.get(key, ""))


def load_config() -> dict[str, str]:
    return {
        "GROQ_API_KEY": get_secret("GROQ_API_KEY"),
        "LINKEDIN_CLIENT_ID": get_secret("LINKEDIN_CLIENT_ID"),
        "LINKEDIN_CLIENT_SECRET": get_secret("LINKEDIN_CLIENT_SECRET"),
        "LINKEDIN_REDIRECT_URI": get_secret("LINKEDIN_REDIRECT_URI"),
    }


# ---------------------------------------------------------------------------
# LinkedIn Native Unicode Formatting Engine
# ---------------------------------------------------------------------------
def _to_unicode_math(text: str, upper_base: int, lower_base: int, digit_base: int | None = None) -> str:
    """Convert ASCII letters (and optionally digits) to Unicode Mathematical blocks."""
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if 65 <= code <= 90:  # A-Z
            out.append(chr(upper_base + (code - 65)))
        elif 97 <= code <= 122:  # a-z
            out.append(chr(lower_base + (code - 97)))
        elif digit_base is not None and 48 <= code <= 57:  # 0-9
            out.append(chr(digit_base + (code - 48)))
        else:
            out.append(ch)
    return "".join(out)


def to_bold_unicode(text: str) -> str:
    return _to_unicode_math(text, upper_base=0x1D5D4, lower_base=0x1D5EE, digit_base=0x1D7EC)


def to_italic_unicode(text: str) -> str:
    return _to_unicode_math(text, upper_base=0x1D608, lower_base=0x1D622, digit_base=None)


def to_bold_italic_unicode(text: str) -> str:
    return _to_unicode_math(text, upper_base=0x1D63C, lower_base=0x1D656, digit_base=None)


def format_for_linkedin(text: str) -> str:
    """Convert Markdown/slash emphasis into LinkedIn-safe Unicode formatting."""
    if not text:
        return ""

    # Protect URLs (http:// or https://) from //highlight// conversion
    url_placeholders: dict[str, str] = {}

    def _stash_url(match: re.Match[str]) -> str:
        token = f"__URLTOKEN{len(url_placeholders)}__"
        url_placeholders[token] = match.group(0)
        return token

    formatted = re.sub(r"https?://[^\s<>()]+", _stash_url, text)

    # Remove fenced code blocks (keep inner text) and horizontal rules
    formatted = re.sub(r"```[a-zA-Z0-9_-]*\n?", "", formatted)
    formatted = re.sub(r"```", "", formatted)
    formatted = re.sub(r"(?m)^[ \t]*([-*_]){3,}[ \t]*$\n?", "", formatted)

    # Convert ATX headings (# Heading) to Unicode Bold
    formatted = re.sub(
        r"(?m)^[ \t]*#{1,6}[ \t]+(.+?)[ \t]*$",
        lambda m: to_bold_unicode(m.group(1).strip()),
        formatted,
    )

    # Bold + Italic (***text***)
    formatted = re.sub(
        r"\*\*\*([^\n*]+?)\*\*\*",
        lambda m: to_bold_italic_unicode(m.group(1).strip()),
        formatted,
    )

    # Bold (**text** or __text__)
    formatted = re.sub(
        r"\*\*([^\n*]+?)\*\*",
        lambda m: to_bold_unicode(m.group(1).strip()),
        formatted,
    )
    formatted = re.sub(
        r"__([^\n_]+?)__",
        lambda m: to_bold_unicode(m.group(1).strip()),
        formatted,
    )

    # Highlighted slashes (//text//) -> Unicode Bold
    formatted = re.sub(
        r"(?<!:)//([^\n/]+?)//",
        lambda m: to_bold_unicode(m.group(1).strip()),
        formatted,
    )

    # Italic (*text* or _text_)
    formatted = re.sub(
        r"(?<!\*)\*([^\n*]+?)\*(?!\*)",
        lambda m: to_italic_unicode(m.group(1).strip()),
        formatted,
    )
    formatted = re.sub(
        r"(?<!_)_([^\n_]+?)_(?!_)",
        lambda m: to_italic_unicode(m.group(1).strip()),
        formatted,
    )

    # Bullets (- item or * item) -> clean bullet symbol
    formatted = re.sub(r"(?m)^[ \t]*[-*][ \t]+", "• ", formatted)

    # Collapse excessive blank lines
    formatted = re.sub(r"\n{3,}", "\n\n", formatted).strip()

    # Restore URLs
    for token, original_url in url_placeholders.items():
        formatted = formatted.replace(token, original_url)

    return formatted


# ---------------------------------------------------------------------------
# Post Chunking (LinkedIn 3,000-Character Limit)
# ---------------------------------------------------------------------------
def split_into_linkedin_chunks(text: str, max_chars: int = CHUNK_MAX_CHARS) -> list[str]:
    """Split text into LinkedIn-safe chunks along paragraph or sentence boundaries."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= MAX_LINKEDIN_CHARS and len(cleaned) <= max_chars:
        return [cleaned]

    paragraphs = cleaned.split("\n\n")
    chunks: list[str] = []
    current = ""

    def _flush() -> None:
        nonlocal current
        if current.strip():
            chunks.append(current.strip())
            current = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        # If a single paragraph exceeds max_chars, split by sentences then hard-wrap
        if len(para) > max_chars:
            _flush()
            sentences = re.split(r"(?<=[.!?])\s+", para)
            sub_current = ""
            for sent in sentences:
                if len(sent) > max_chars:
                    if sub_current:
                        chunks.append(sub_current.strip())
                        sub_current = ""
                    for idx in range(0, len(sent), max_chars):
                        chunks.append(sent[idx : idx + max_chars].strip())
                elif len(sub_current) + len(sent) + 1 <= max_chars:
                    sub_current = f"{sub_current} {sent}".strip()
                else:
                    chunks.append(sub_current.strip())
                    sub_current = sent
            if sub_current.strip():
                current = sub_current.strip()
            continue

        candidate = para if not current else f"{current}\n\n{para}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            _flush()
            current = para

    _flush()

    if len(chunks) <= 1:
        return chunks

    total = len(chunks)
    numbered: list[str] = []
    for i, chunk in enumerate(chunks, start=1):
        prefix = f"({i}/{total})\n\n"
        budget = MAX_LINKEDIN_CHARS - len(prefix)
        trimmed = chunk[:budget].rstrip() if len(chunk) > budget else chunk
        numbered.append(f"{prefix}{trimmed}")
    return numbered


# ---------------------------------------------------------------------------
# LinkedIn OAuth 2.0 & REST API Helpers
# ---------------------------------------------------------------------------
def build_linkedin_auth_url(client_id: str, redirect_uri: str) -> str:
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": LINKEDIN_SCOPES,
    }
    return f"{LINKEDIN_AUTH_URL}?{urllib.parse.urlencode(params)}"


def exchange_code_for_token(code: str, cfg: dict[str, str]) -> tuple[bool, str, str]:
    payload = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": cfg["LINKEDIN_REDIRECT_URI"],
        "client_id": cfg["LINKEDIN_CLIENT_ID"],
        "client_secret": cfg["LINKEDIN_CLIENT_SECRET"],
    }
    resp = requests.post(
        LINKEDIN_TOKEN_URL,
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=30,
    )
    if resp.status_code != 200:
        return False, "", f"Token exchange failed ({resp.status_code}): {resp.text}"

    data = resp.json()
    token = _clean_ascii_secret(data.get("access_token", ""))
    if not token:
        return False, "", f"Token response missing access_token: {resp.text}"
    return True, token, ""


def fetch_linkedin_profile(access_token: str) -> tuple[bool, str, str, str]:
    headers = {"Authorization": f"Bearer {access_token}"}
    resp = requests.get(LINKEDIN_USERINFO_URL, headers=headers, timeout=30)
    if resp.status_code != 200:
        return False, "", "", f"Userinfo request failed ({resp.status_code}): {resp.text}"

    data = resp.json()
    sub = str(data.get("sub", "")).strip()
    if not sub:
        return False, "", "", f"Userinfo missing 'sub': {resp.text}"

    name = (
        data.get("name")
        or " ".join(
            part for part in [data.get("given_name", ""), data.get("family_name", "")] if part
        ).strip()
        or "LinkedIn Member"
    )
    return True, f"urn:li:person:{sub}", str(name), ""


def publish_linkedin_post(
    access_token: str,
    author_urn: str,
    commentary: str,
) -> tuple[bool, int, str]:
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Linkedin-Version": LINKEDIN_API_VERSION,
        "X-Restli-Protocol-Version": "2.0.0",
        "Content-Type": "application/json",
    }
    payload = {
        "author": author_urn,
        "commentary": commentary,
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    resp = requests.post(LINKEDIN_POSTS_URL, headers=headers, json=payload, timeout=30)
    if resp.status_code in (200, 201):
        post_urn = resp.headers.get("x-restli-id") or resp.headers.get("X-RestLi-Id") or "Published"
        return True, resp.status_code, str(post_urn)
    return False, resp.status_code, resp.text


# ---------------------------------------------------------------------------
# Groq Generation
# ---------------------------------------------------------------------------
def generate_post_with_groq(topic: str, api_key: str) -> str:
    client = Groq(api_key=api_key)
    completion = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Create a LinkedIn post about: {topic}\n"
                    "Focus on actionable clarity, high retention, and inbound leads."
                ),
            },
        ],
        temperature=0.7,
        max_tokens=1800,
    )
    raw_content = completion.choices[0].message.content or ""
    return format_for_linkedin(raw_content)


# ---------------------------------------------------------------------------
# Session State & OAuth Callback Handling
# ---------------------------------------------------------------------------
def init_session_state() -> None:
    st.session_state.setdefault("li_token", "")
    st.session_state.setdefault("li_author_urn", "")
    st.session_state.setdefault("li_name", "")
    st.session_state.setdefault("post_draft", "")
    st.session_state.setdefault("publish_results", [])


def handle_oauth_callback(cfg: dict[str, str]) -> None:
    query_params = st.query_params
    if "error" in query_params:
        err_desc = query_params.get("error_description", query_params.get("error", "OAuth error"))
        st.error(f"LinkedIn OAuth error: {err_desc}")
        st.query_params.clear()
        return

    code = query_params.get("code")
    if not code:
        return

    if not cfg["LINKEDIN_CLIENT_ID"] or not cfg["LINKEDIN_CLIENT_SECRET"] or not cfg["LINKEDIN_REDIRECT_URI"]:
        st.error("Missing LinkedIn OAuth secrets in st.secrets / environment.")
        return

    with st.spinner("Completing LinkedIn connection..."):
        ok_tok, token, tok_err = exchange_code_for_token(str(code), cfg)
        if not ok_tok:
            st.error(tok_err)
            st.query_params.clear()
            return

        ok_prof, author_urn, display_name, prof_err = fetch_linkedin_profile(token)
        if not ok_prof:
            st.error(prof_err)
            st.query_params.clear()
            return

    st.session_state["li_token"] = token
    st.session_state["li_author_urn"] = author_urn
    st.session_state["li_name"] = display_name
    st.query_params.clear()
    st.rerun()


# ---------------------------------------------------------------------------
# UI Rendering
# ---------------------------------------------------------------------------
def render_connection_bar(cfg: dict[str, str]) -> None:
    is_connected = bool(st.session_state["li_token"] and st.session_state["li_author_urn"])

    if not is_connected:
        missing = [
            k
            for k in ("LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET", "LINKEDIN_REDIRECT_URI")
            if not cfg[k]
        ]
        if missing:
            st.warning(f"Developer config missing: {', '.join(missing)}. Add them to Secrets.")
            return

        auth_url = build_linkedin_auth_url(cfg["LINKEDIN_CLIENT_ID"], cfg["LINKEDIN_REDIRECT_URI"])
        st.link_button(
            "Connect LinkedIn (Sign in with Google)",
            url=auth_url,
            use_container_width=True,
            type="primary",
        )
        st.caption(
            "Tip: On LinkedIn's login screen, you can choose **Sign in with Google** to authorize."
        )
    else:
        col_status, col_disconnect = st.columns([4, 1], vertical_alignment="center")
        with col_status:
            st.success(f"Connected to LinkedIn as **{st.session_state['li_name']}**")
        with col_disconnect:
            if st.button("Disconnect", use_container_width=True):
                st.session_state["li_token"] = ""
                st.session_state["li_author_urn"] = ""
                st.session_state["li_name"] = ""
                st.session_state["publish_results"] = []
                st.rerun()


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, page_icon="💼", layout="centered")
    init_session_state()

    cfg = load_config()
    handle_oauth_callback(cfg)

    st.title(APP_TITLE)
    render_connection_bar(cfg)

    st.divider()

    # Topic Input & Generation
    topic = st.text_input(
        "Enter your topic",
        placeholder="e.g., How B2B agencies turn technical case studies into inbound calls",
    )

    if st.button("Generate LinkedIn Post", type="primary", use_container_width=True):
        if not topic.strip():
            st.warning("Please enter a topic first.")
        elif not cfg["GROQ_API_KEY"]:
            st.error("GROQ_API_KEY is not configured in st.secrets or environment.")
        else:
            with st.spinner("Drafting and formatting for LinkedIn..."):
                try:
                    draft = generate_post_with_groq(topic.strip(), cfg["GROQ_API_KEY"])
                    st.session_state["post_draft"] = draft
                    st.session_state["publish_results"] = []
                except Exception as exc:
                    st.error(f"Generation failed: {exc}")

    # Editable Draft + Live Character Counter + Publishing
    if st.session_state["post_draft"] or st.session_state.get("show_editor"):
        draft_value = st.text_area(
            "Editable LinkedIn Draft",
            value=st.session_state["post_draft"],
            height=340,
            key="draft_editor",
        )
        st.session_state["post_draft"] = draft_value

        char_count = len(draft_value)
        chunks_preview = split_into_linkedin_chunks(draft_value)
        chunk_count = max(1, len(chunks_preview))
        st.caption(
            f"Characters: **{char_count:,}** · "
            f"Will publish as: **{'1 single post' if chunk_count == 1 else f'{chunk_count} sequential posts'}** "
            f"(LinkedIn limit: {MAX_LINKEDIN_CHARS:,}/post)"
        )

        is_connected = bool(st.session_state["li_token"] and st.session_state["li_author_urn"])
        publish_disabled = (not is_connected) or (not draft_value.strip())

        if st.button(
            "Publish to LinkedIn",
            type="primary",
            use_container_width=True,
            disabled=publish_disabled,
        ):
            formatted_final = format_for_linkedin(draft_value)
            st.session_state["post_draft"] = formatted_final
            chunks = split_into_linkedin_chunks(formatted_final)

            results: list[dict[str, Any]] = []
            all_ok = True

            with st.spinner(f"Publishing {len(chunks)} post(s) to LinkedIn..."):
                for idx, chunk in enumerate(chunks, start=1):
                    ok, status_code, detail = publish_linkedin_post(
                        access_token=st.session_state["li_token"],
                        author_urn=st.session_state["li_author_urn"],
                        commentary=chunk,
                    )
                    results.append(
                        {
                            "part": idx,
                            "total": len(chunks),
                            "ok": ok,
                            "status": status_code,
                            "detail": detail,
                        }
                    )
                    if not ok:
                        all_ok = False
                        break

            st.session_state["publish_results"] = results
            if all_ok:
                st.success(
                    f"Published successfully ({len(results)} post{'s' if len(results) > 1 else ''})."
                )
            else:
                failed = results[-1]
                st.error(
                    f"Publish failed on part {failed['part']}/{failed['total']} "
                    f"(HTTP {failed['status']}):\n\n{failed['detail']}"
                )

        if not is_connected:
            st.info("Connect LinkedIn above to enable one-click publishing.")

        if st.session_state["publish_results"]:
            with st.expander("Publishing Log", expanded=False):
                for entry in st.session_state["publish_results"]:
                    encoded_urn = quote(entry["detail"], safe="")
                    st.write(
                        f"- Part {entry['part']}/{entry['total']}: "
                        f"{'OK' if entry['ok'] else 'ERROR'} (HTTP {entry['status']}) — "
                        f"`{entry['detail']}`"
                    )
                    if entry["ok"] and entry["detail"].startswith("urn:li:"):
                        st.caption(f"URN (URL-encoded): `{encoded_urn}`")


if __name__ == "__main__":
    main()
