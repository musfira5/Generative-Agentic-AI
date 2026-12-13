import json
import os
from datetime import datetime
from typing import Any

import streamlit as st
from dotenv import load_dotenv
from groq import APIStatusError, Groq

load_dotenv()

LINKEDIN_CHAR_LIMIT = 3000

DEFAULT_MODELS: list[str] = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-120b",
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "qwen/qwen3-32b",
]

TONE_PRESETS: dict[str, str] = {
    "Practical": (
        "Direct, field-tested, and actionable. Focus on concrete steps, trade-offs, "
        "and lessons someone can apply today."
    ),
    "Story-driven": (
        "Grounded narrative arc: context, tension, turning point, and takeaway. "
        "Keep it human and understated without melodrama."
    ),
    "Contrarian": (
        "Challenge a common industry assumption with clear reasoning and boundaries. "
        "Stay sharp and credible rather than combative."
    ),
    "Technical": (
        "Precision-first engineering or domain depth. Explain mechanisms, constraints, "
        "and failure modes clearly without unnecessary jargon."
    ),
}

LENGTH_PRESETS: dict[str, tuple[int, str]] = {
    "Short (~100 words)": (100, "Keep the post concise: roughly 80-120 words."),
    "Medium (~200 words)": (200, "Aim for a balanced post: roughly 170-230 words."),
    "Long (~300 words)": (300, "Develop a deeper post: roughly 270-340 words."),
}

HOOK_STRATEGIST_SYSTEM_PROMPT = """You are a LinkedIn Hook & Angle Strategist.
Given raw notes or a topic, return strictly valid JSON with this schema:
{
  "hooks": [
    {"style": "Contrarian", "hook": "..."},
    {"style": "Story", "hook": "..."},
    {"style": "Actionable", "hook": "..."}
  ],
  "recommended_index": 0
}
Rules:
- Each hook must be 1-2 punchy lines designed to stop scrolling.
- Never use clichés like "I'm thrilled to announce", "Excited to share", or "Agree?".
- Never invent statistics, revenue numbers, or benchmarks not present in the notes.
"""

COPYWRITER_SYSTEM_PROMPT = """You are a LinkedIn Copywriter.
Write a high-signal LinkedIn post grounded strictly in the user's raw notes and the chosen hook.
Rules:
- Start with the chosen hook (1-2 lines).
- Use short, scannable paragraphs and clean line breaks.
- Match the requested tone preset and target audience.
- Respect the target length guidance.
- Never invent metrics, percentages, or case-study results absent from the input.
- Avoid corporate buzzwords, hype, and engagement bait ("Agree?", "Thoughts?").
- Include a specific, natural call-to-action ONLY if requested; otherwise omit any CTA.
- End with 3-5 targeted hashtags on their own final line.
"""

EDITOR_SYSTEM_PROMPT = """You are a ruthless LinkedIn Editor & Refiner.
Review the draft post and return strictly valid JSON with this schema:
{
  "final_post": "...",
  "critique_notes": [
    "..."
  ]
}
Rules:
- Remove fluff, filler transitions, and clichés.
- Tighten spacing and line breaks for mobile readability.
- Preserve factual accuracy; do not introduce fabricated metrics.
- Keep 3-5 targeted hashtags at the bottom.
- Provide 2-5 concise, actionable critique notes explaining what changed.
"""


def resolve_api_key(sidebar_override: str) -> str:
    if sidebar_override and sidebar_override.strip():
        return sidebar_override.strip()

    env_key = os.getenv("GROQ_API_KEY", "").strip()
    if env_key:
        return env_key

    try:
        secret_key = str(st.secrets.get("GROQ_API_KEY", "")).strip()
        if secret_key:
            return secret_key
    except Exception:
        pass

    return ""


def fetch_available_models(client: Groq) -> list[str]:
    try:
        response = client.models.list()
        model_ids = sorted(
            {
                m.id
                for m in getattr(response, "data", [])
                if getattr(m, "id", None)
            }
        )
        if not model_ids:
            return DEFAULT_MODELS.copy()
        ordered = [m for m in DEFAULT_MODELS if m in model_ids]
        remainder = [m for m in model_ids if m not in ordered]
        return ordered + remainder if ordered else model_ids
    except Exception:
        return DEFAULT_MODELS.copy()


def parse_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]

    return json.loads(cleaned)


def call_groq_chat(
    client: Groq,
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.6,
    json_mode: bool = False,
) -> str:
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    try:
        completion = client.chat.completions.create(**kwargs)
    except APIStatusError:
        if not json_mode:
            raise
        kwargs.pop("response_format", None)
        completion = client.chat.completions.create(**kwargs)

    content = completion.choices[0].message.content if completion.choices else ""
    return (content or "").strip()


def format_groq_error(exc: Exception) -> str:
    if isinstance(exc, APIStatusError):
        status = getattr(exc, "status_code", None)
        if status == 429:
            return (
                "Groq rate limit reached (HTTP 429). Wait a moment, switch to another "
                "free-tier model in the sidebar, or shorten your input notes."
            )
        if status in (400, 404):
            return (
                f"Model or request rejected by Groq (HTTP {status}). Check your selected "
                "or custom model ID in the sidebar."
            )
        if status in (401, 403):
            return "Authentication failed. Verify that your GROQ_API_KEY is valid."
        return f"Groq API error (HTTP {status}): {exc.message}"
    return f"Unexpected error while calling Groq: {exc}"


def run_hook_strategist(client: Groq, model: str, notes: str, audience: str, tone: str) -> list[dict[str, str]]:
    user_prompt = (
        f"Target Audience: {audience}\n"
        f"Tone Preset: {tone} — {TONE_PRESETS[tone]}\n"
        f"Raw Topic / Notes:\n{notes}"
    )
    raw = call_groq_chat(
        client=client,
        model=model,
        system_prompt=HOOK_STRATEGIST_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.75,
        json_mode=True,
    )
    try:
        payload = parse_json_object(raw)
        hooks = payload.get("hooks", [])
        normalized: list[dict[str, str]] = []
        for idx, item in enumerate(hooks[:3]):
            if isinstance(item, dict):
                style = str(item.get("style") or ["Contrarian", "Story", "Actionable"][idx % 3])
                hook = str(item.get("hook") or "").strip()
                if hook:
                    normalized.append({"style": style, "hook": hook})
        if normalized:
            return normalized
    except Exception:
        pass

    return [{"style": "Draft Hook", "hook": line.strip("-• ") for line in raw.splitlines() if line.strip()][:3] or [
        {"style": "Actionable", "hook": raw}
    ]


def run_copywriter(
    client: Groq,
    model: str,
    notes: str,
    audience: str,
    tone: str,
    length_label: str,
    include_cta: bool,
    chosen_hook: str,
) -> str:
    _, length_rule = LENGTH_PRESETS[length_label]
    cta_instruction = (
        "Include one specific, thoughtful question or takeaway CTA near the end before hashtags."
        if include_cta
        else "Do NOT include a call-to-action question or sign-off prompt."
    )
    user_prompt = (
        f"Target Audience: {audience}\n"
        f"Tone: {tone} — {TONE_PRESETS[tone]}\n"
        f"Length Rule: {length_rule}\n"
        f"CTA Rule: {cta_instruction}\n"
        f"Opening Hook to Use:\n{chosen_hook}\n\n"
        f"Source Notes:\n{notes}"
    )
    return call_groq_chat(
        client=client,
        model=model,
        system_prompt=COPYWRITER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.65,
        json_mode=False,
    )


def run_editor(client: Groq, model: str, draft: str, audience: str, tone: str, include_cta: bool) -> tuple[str, list[str]]:
    user_prompt = (
        f"Target Audience: {audience}\n"
        f"Tone: {tone}\n"
        f"Include CTA: {'Yes' if include_cta else 'No'}\n\n"
        f"Draft Post:\n{draft}"
    )
    raw = call_groq_chat(
        client=client,
        model=model,
        system_prompt=EDITOR_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.35,
        json_mode=True,
    )
    try:
        payload = parse_json_object(raw)
        final_post = str(payload.get("final_post") or draft).strip()
        notes = [str(n).strip() for n in payload.get("critique_notes", []) if str(n).strip()]
        return final_post or draft, notes or ["Polished formatting and tightened opening lines."]
    except Exception:
        return draft, ["Editor returned non-JSON output; kept cleaned draft fallback.", raw]


def init_session_state() -> None:
    if "history" not in st.session_state:
        st.session_state.history = []
    if "active_result" not in st.session_state:
        st.session_state.active_result = None
    if "models_cache" not in st.session_state:
        st.session_state.models_cache = DEFAULT_MODELS.copy()


def render_result(result: dict[str, Any]) -> None:
    final_post: str = result["final_post"]
    hooks: list[dict[str, str]] = result["hooks"]
    critique_notes: list[str] = result["critique_notes"]
    char_count = len(final_post)

    st.caption(
        f"Generated at {result['timestamp']} · Model: `{result['model']}` · "
        f"Tone: {result['tone']} · Length: {result['length']}"
    )

    tab_post, tab_hooks, tab_notes = st.tabs(
        ["Final Post", "3 Hook Alternatives", "Editor Notes"]
    )

    with tab_post:
        metric_col, dl_col = st.columns([2, 1])
        with metric_col:
            remaining = LINKEDIN_CHAR_LIMIT - char_count
            status_label = "Within limit" if remaining >= 0 else "Over limit"
            st.metric(
                "Character Count",
                f"{char_count:,} / {LINKEDIN_CHAR_LIMIT:,}",
                delta=f"{remaining:+,} ({status_label})",
            )
        with dl_col:
            st.download_button(
                label="Download .txt",
                data=final_post,
                file_name=f"linkedin_post_{result['id']}.txt",
                mime="text/plain",
                use_container_width=True,
            )
        st.code(final_post, language=None)

    with tab_hooks:
        if not hooks:
            st.info("No hook alternatives recorded for this run.")
        for idx, item in enumerate(hooks, start=1):
            st.markdown(f"**{idx}. {item.get('style', 'Angle')}**")
            st.write(item.get("hook", ""))
            if idx < len(hooks):
                st.divider()

    with tab_notes:
        if critique_notes:
            for note in critique_notes:
                st.markdown(f"- {note}")
        else:
            st.info("No editor notes returned.")


def main() -> None:
    st.set_page_config(
        page_title="LinkedIn Post Agent",
        page_icon="💼",
        layout="wide",
    )
    init_session_state()

    st.title("LinkedIn Post Agent")
    st.write(
        "Turn raw notes into a polished LinkedIn post using a 3-step Groq agent pipeline: "
        "**Hook Strategist → Copywriter → Editor**."
    )

    with st.sidebar:
        st.header("Groq Configuration")
        api_key_override = st.text_input(
            "Groq API Key (optional override)",
            type="password",
            help="Leave blank to use GROQ_API_KEY from environment variables or Streamlit Secrets.",
        )
        api_key = resolve_api_key(api_key_override)

        refresh_models = st.button("Refresh Model List", use_container_width=True)
        if refresh_models:
            if not api_key:
                st.warning("Enter a GROQ_API_KEY first to fetch live models.")
            else:
                try:
                    client = Groq(api_key=api_key)
                    st.session_state.models_cache = fetch_available_models(client)
                    st.success("Model list updated.")
                except Exception as exc:
                    st.warning(format_groq_error(exc))

        selected_model = st.selectbox(
            "Free-Tier Model",
            options=st.session_state.models_cache,
            index=0,
        )
        custom_model = st.text_input(
            "Custom Model ID Override",
            placeholder="e.g. llama-3.3-70b-versatile",
            help="Optional. Overrides the dropdown if Groq rotates model IDs.",
        ).strip()
        active_model = custom_model or selected_model

        st.divider()
        st.subheader("Session History")
        if not st.session_state.history:
            st.caption("No posts generated yet.")
        else:
            for entry in reversed(st.session_state.history):
                label = f"{entry['timestamp']} — {entry['topic_preview']}"
                if st.button(label, key=f"hist_{entry['id']}", use_container_width=True):
                    st.session_state.active_result = entry

    with st.form("post_agent_form"):
        notes = st.text_area(
            "Topic / Raw Notes",
            height=180,
            placeholder="Paste bullet points, lessons learned, architecture notes, or a rough idea...",
        )
        col1, col2 = st.columns(2)
        with col1:
            audience = st.text_input(
                "Target Audience",
                value="Software engineers and technical founders",
            )
            tone = st.selectbox("Tone", options=list(TONE_PRESETS.keys()))
        with col2:
            length_label = st.radio(
                "Post Length",
                options=list(LENGTH_PRESETS.keys()),
                horizontal=True,
            )
            include_cta = st.checkbox("Include Call-to-Action (CTA)", value=True)

        submitted = st.form_submit_button("Generate LinkedIn Post", type="primary")

    if submitted:
        if not notes.strip():
            st.error("Please enter a topic or raw notes before generating.")
        elif not api_key:
            st.error(
                "Missing GROQ_API_KEY. Set it in your environment, `.streamlit/secrets.toml`, "
                "or in the sidebar override field."
            )
        else:
            client = Groq(api_key=api_key)
            try:
                with st.status("Running 3-step LinkedIn Post Agent...", expanded=True) as status:
                    st.write("Step 1/3: Generating 3 hook options...")
                    hooks = run_hook_strategist(
                        client=client,
                        model=active_model,
                        notes=notes.strip(),
                        audience=audience.strip() or "Professionals",
                        tone=tone,
                    )
                    chosen_hook = hooks[0]["hook"] if hooks else notes.strip()[:160]

                    st.write("Step 2/3: Drafting LinkedIn post...")
                    draft_post = run_copywriter(
                        client=client,
                        model=active_model,
                        notes=notes.strip(),
                        audience=audience.strip() or "Professionals",
                        tone=tone,
                        length_label=length_label,
                        include_cta=include_cta,
                        chosen_hook=chosen_hook,
                    )

                    st.write("Step 3/3: Editing and refining post...")
                    final_post, critique_notes = run_editor(
                        client=client,
                        model=active_model,
                        draft=draft_post,
                        audience=audience.strip() or "Professionals",
                        tone=tone,
                        include_cta=include_cta,
                    )
                    status.update(label="Post ready.", state="complete", expanded=False)

                timestamp = datetime.now().strftime("%H:%M:%S")
                result = {
                    "id": f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{len(st.session_state.history) + 1}",
                    "timestamp": timestamp,
                    "topic_preview": notes.strip().splitlines()[0][:36],
                    "model": active_model,
                    "tone": tone,
                    "length": length_label,
                    "hooks": hooks,
                    "draft_post": draft_post,
                    "final_post": final_post,
                    "critique_notes": critique_notes,
                }
                st.session_state.history.append(result)
                st.session_state.active_result = result
            except Exception as exc:
                st.error(format_groq_error(exc))

    if st.session_state.active_result is not None:
        st.divider()
        render_result(st.session_state.active_result)


if __name__ == "__main__":
    main()
