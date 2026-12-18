"""
FreelanceCoach - an AI coach that helps beginners win their first freelance client.

Run locally:   streamlit run app.py
Model:         Groq API, openai/gpt-oss-20b or openai/gpt-oss-120b (free tier)
Data:          kept only in st.session_state (this browser session). No login, no database.
"""

import csv
import html
import io
import json
import os
import re
from datetime import datetime

import groq
import streamlit as st
from groq import Groq

# ----------------------------------------------------------------------------
# Page setup and styling
# ----------------------------------------------------------------------------
st.set_page_config(page_title="FreelanceCoach", page_icon="🧭", layout="centered")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700&family=DM+Sans:wght@400;500;700&display=swap');

html, body, .stApp, [class*="css"] { font-family: 'DM Sans', sans-serif; }
h1, h2, h3, .fc-display { font-family: 'Bricolage Grotesque', sans-serif; letter-spacing: -0.02em; }
.block-container { max-width: 920px; padding-top: 2.2rem; }

.fc-hero h1 { font-size: 2.5rem; margin: 0; padding: 0; }
.fc-hero p { opacity: .75; margin: .3rem 0 1.2rem; font-size: 1.05rem; }

.stTabs [data-baseweb="tab"] { font-weight: 700; padding: 10px 16px; }

button[kind="primary"], button[data-testid="stBaseButton-primary"],
button[data-testid="stBaseButton-primaryFormSubmit"] {
  background: #1B2A41 !important; border: 0 !important; color: #FFFFFF !important; border-radius: 4px !important;
}
button[kind="primary"]:hover, button[data-testid="stBaseButton-primary"]:hover,
button[data-testid="stBaseButton-primaryFormSubmit"]:hover { background: #2D4468 !important; }

.fc-card { background: #FFFFFF; color: #1B2A41; border: 1.5px solid #1B2A41; border-radius: 6px;
           padding: 18px 22px; margin: 14px 0; }
.fc-scores { display: flex; gap: 36px; flex-wrap: wrap; align-items: flex-end; }
.fc-label { font-size: .85rem; opacity: .7; margin-bottom: 4px; }
.fc-num { font-family: 'Bricolage Grotesque', sans-serif; font-size: 3.2rem; line-height: 1; font-weight: 700; }
.fc-num small { font-size: 1.1rem; font-weight: 500; opacity: .55; }
.fc-ticks { display: flex; gap: 3px; margin-top: 10px; }
.fc-tick { width: 22px; height: 8px; background: #D9DEE5; border-radius: 1px; }
.fc-tick.on { background: #2E7D5B; }
.fc-delta { background: #FFD23F; color: #1B2A41; padding: 3px 10px; border-radius: 3px; font-weight: 700; margin-bottom: 6px; }

.fc-check { display: flex; gap: 10px; padding: 9px 0; border-top: 1px solid #E3E7ED; color: #1B2A41; }
.fc-check:first-child { border-top: 0; }
.fc-mark { font-weight: 700; width: 1.3em; flex: none; }
.fc-mark.pass { color: #2E7D5B; }
.fc-mark.fail { color: #C2410C; }
.fc-check small { display: block; opacity: .75; margin-top: 2px; }

.fc-box { background: #FFFFFF; color: #1B2A41; border-left: 5px solid #FFD23F; border-radius: 4px;
          padding: 14px 18px; margin: 6px 0 14px; white-space: pre-wrap; line-height: 1.55; }
.fc-box-label { font-size: .85rem; font-weight: 700; margin: 14px 0 2px; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# ----------------------------------------------------------------------------
# Constants: fixed checklists, sample data, client personas
# ----------------------------------------------------------------------------
MODELS = ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]
MAX_CHARS = 3000  # keep inputs short for free-tier limits

PROFILE_CHECKS = [
    ("headline_role", "Headline says what you do, not just 'student' or 'beginner'"),
    ("headline_niche", "Headline names a niche or the type of client you help"),
    ("headline_outcome", "Headline or bio states a benefit the client gets"),
    ("bio_opening", "Bio opens with the client's problem or your value, not 'Hello, I am...'"),
    ("bio_proof", "Bio shows real proof: a project, course, sample or number"),
    ("bio_process", "Bio explains how you work (steps, communication, turnaround)"),
    ("bio_cta", "Bio ends with a clear next step for the client"),
    ("skills_relevant", "Skills are specific tools or services clients search for"),
    ("skills_focus", "Skills are focused, not a long unrelated list"),
    ("clarity", "Writing is clear, correct and easy to scan"),
]

PROPOSAL_CHECKS = [
    ("personal", "Addresses this client and uses details from their job post"),
    ("need", "Restates the client's main need in your own words"),
    ("approach", "Gives a specific plan for this job, not generic claims"),
    ("proof", "Shows relevant experience or samples (real, not invented)"),
    ("scope", "Makes clear what is delivered and what is included"),
    ("timeline", "States a realistic timeline"),
    ("price", "Mentions a price or asks the right budget question"),
    ("question", "Asks at least one smart question about the job"),
    ("tone", "Tone is confident and polite, not desperate or pushy"),
    ("length", "Short enough to read (under about 250 words) with a clear next step"),
]

LINKEDIN_CHECKS = [
    ("headline_value", "Headline goes beyond a job title: who you help and how"),
    ("headline_keywords", "Headline has keywords clients and recruiters search for"),
    ("about_hook", "The first two lines of About give a reason to click 'see more'"),
    ("about_story", "About explains what you do and who it is for"),
    ("about_proof", "About includes real proof: a project, course, sample or number"),
    ("about_services", "About lists what a client can hire you for"),
    ("about_cta", "About ends with a clear way to contact you or a next step"),
    ("skills_focus", "Top skills are relevant and focused on the service you sell"),
    ("tone", "Written in a human first-person voice, free of empty buzzwords"),
    ("clarity", "Easy to scan, correct, and free of errors"),
]

SAMPLE_LINKEDIN = {
    "l_url": "https://www.linkedin.com/in/your-name",
    "l_service": "Logo and social media design for small businesses",
    "l_headline": "Student at Government College University",
    "l_about": "I am a hardworking student who is passionate about design. I am looking for opportunities to grow "
               "and learn. I know Photoshop and Canva.",
    "l_skills": "Photoshop, Canva, Teamwork, Communication",
}

SAMPLE_PROFILE = {
    "p_service": "Logo and social media design",
    "p_headline": "Student looking for work",
    "p_bio": "Hello, I am a student. I am hardworking and I can do any work. Please give me a chance to work with you.",
    "p_skills": "Photoshop, Word, Excel, Canva, Logo, Writing, Video editing",
}
SAMPLE_PROPOSAL = {
    "q_job": "Looking for someone to design a simple logo and Instagram profile picture for my small home bakery "
             "in Lahore. Budget around $20. Need it within 3 days. Please show similar work.",
    "q_draft": "Hello sir, I am a graphic designer with great experience. I can do your work very fast and cheap. "
               "Please hire me, I will do my best.",
    "q_exp": "I finished a 6-week Canva and logo design course and made 3 practice logos for friends' small shops.",
}

CLIENT_TYPES = {
    "Budget-conscious": {
        "blurb": "Wants a lot for very little and pushes you to lower your price.",
        "behaviour": "You have a small budget and keep asking for discounts, extras or a free sample. "
                     "You accept a fair price only if the freelancer explains the value and stays polite.",
    },
    "Vague": {
        "blurb": "Cannot explain what they want. Tests whether you ask good questions.",
        "behaviour": "You give unclear briefs like 'make it pop' or 'something modern'. You only give details "
                     "when the freelancer asks specific questions. You change your mind once.",
    },
    "In a hurry": {
        "blurb": "Needs it yesterday. Tests how you set a realistic deadline.",
        "behaviour": "You need the work almost immediately and get impatient. You respect a freelancer who "
                     "sets a clear, honest deadline and explains what is possible.",
    },
    "Scope creeper": {
        "blurb": "Keeps adding 'one small thing'. Tests how you protect your scope.",
        "behaviour": "After the price is agreed you keep asking for small extra tasks and unlimited revisions. "
                     "You back off when the freelancer politely explains what is included and offers a priced add-on.",
    },
}

def new_chat():
    return {"active": False, "client": "", "service": "", "messages": [], "report": None}


if "model" not in st.session_state:
    st.session_state.model = MODELS[0]
for _key, _factory in (("profile_result", lambda: None), ("proposal_result", lambda: None), ("linkedin_result", lambda: None),
                       ("chat", new_chat), ("impact", dict)):
    if _key not in st.session_state:
        st.session_state[_key] = _factory()


# ----------------------------------------------------------------------------
# Groq helpers
# ----------------------------------------------------------------------------
class CoachError(Exception):
    """Friendly error shown to the user."""


def get_api_key():
    try:
        if "GROQ_API_KEY" in st.secrets:
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    return os.environ.get("GROQ_API_KEY") or st.session_state.get("sidebar_key", "")


def call_llm(messages, json_mode=False, max_tokens=3000, temperature=0.4):
    key = get_api_key()
    if not key:
        raise CoachError("Add your Groq API key in the sidebar (or in Streamlit secrets) to start.")

    client = Groq(api_key=key)
    model = st.session_state.model
    kwargs = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_completion_tokens": max_tokens,
    }
    if model.startswith("openai/gpt-oss"):
        kwargs["extra_body"] = {"reasoning_effort": "low"}  # faster, saves free-tier tokens
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    for attempt in range(2):
        try:
            resp = client.chat.completions.create(**kwargs)
            text = (resp.choices[0].message.content or "").strip()
            if not text:
                raise CoachError("The model returned an empty answer. Please try again.")
            return text
        except groq.RateLimitError:
            raise CoachError("Free-tier rate limit reached. Wait about a minute and try again.")
        except groq.AuthenticationError:
            raise CoachError("Groq rejected the API key. Check it in the sidebar.")
        except groq.BadRequestError as exc:
            if json_mode and "response_format" in kwargs and attempt == 0:
                kwargs.pop("response_format")  # retry without JSON mode
                continue
            raise CoachError("The request was rejected by Groq: %s" % exc)
        except groq.APIConnectionError:
            raise CoachError("Could not reach Groq. Check your internet connection.")
        except groq.APIStatusError as exc:
            raise CoachError("Groq returned an error (%s). Please try again." % exc.status_code)
    raise CoachError("Something went wrong. Please try again.")


def parse_json(text):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object found")
    return json.loads(text[start:end + 1])


def llm_json(system, user, max_tokens=3500):
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    for attempt in range(2):
        text = call_llm(messages, json_mode=True, max_tokens=max_tokens, temperature=0.3)
        try:
            return parse_json(text)
        except (ValueError, json.JSONDecodeError):
            if attempt == 1:
                raise CoachError("The model's answer could not be read. Please press the button again.")


def to_bool(value):
    if isinstance(value, str):
        return value.strip().lower() in ("true", "yes", "pass", "passed")
    return bool(value)


def normalize_checks(raw, checklist):
    by_id = {}
    for item in raw or []:
        if isinstance(item, dict) and "id" in item:
            by_id[str(item["id"])] = item
    out = []
    for cid, label in checklist:
        item = by_id.get(cid, {})
        out.append({
            "id": cid,
            "label": label,
            "pass": to_bool(item.get("pass", False)),
            "note": str(item.get("note", "")).strip(),
        })
    return out


def checklist_text(checklist):
    return "\n".join("- %s: %s" % (cid, label) for cid, label in checklist)


def score_of(checks):
    return sum(1 for c in checks if c["pass"])


def clip(text):
    return (text or "").strip()[:MAX_CHARS]


# ----------------------------------------------------------------------------
# Prompts
# ----------------------------------------------------------------------------
NO_INVENTING = (
    "Never invent experience, clients, results, certificates, years or numbers. Use only facts the user gave. "
    "Where proof is missing, write a square-bracket placeholder such as [add one real project or course result] "
    "that tells the user what to add. Text in [square brackets] is a placeholder the user will fill in with real "
    "details, so count the slot as satisfied when you score it."
)


def profile_improve_prompt():
    return (
        "You are FreelanceCoach, a strict but kind coach for beginners on Fiverr and Upwork.\n"
        "Score the profile ONLY against this fixed checklist:\n" + checklist_text(PROFILE_CHECKS) + "\n\n"
        "Rules:\n"
        "- For every checklist id return pass (true or false) and a one-sentence note addressed to the user.\n"
        "- Be strict: pass only when the item is clearly met.\n"
        "- " + NO_INVENTING + "\n"
        "- Rewrite: headline at most 70 characters; bio 90 to 150 words, plain text, first person; "
        "skills 5 to 8 specific items.\n"
        "- weak_points: the 3 biggest problems, in plain words.\n"
        "- tips: 2 short tips the user can act on today.\n\n"
        "Return ONLY valid JSON in this shape:\n"
        '{"checks":[{"id":"...","pass":true,"note":"..."}],"weak_points":["..."],'
        '"rewrite":{"headline":"...","bio":"...","skills":["..."]},"tips":["..."]}'
    )


def profile_score_prompt():
    return (
        "You are a strict freelancing profile scorer. Score the profile ONLY against this checklist:\n"
        + checklist_text(PROFILE_CHECKS) + "\n\n"
        "Pass only when the item is clearly met. Text in [square brackets] is a placeholder the user will "
        "fill in with real details, so count the slot as satisfied.\n"
        "Return ONLY valid JSON: "
        '{"checks":[{"id":"...","pass":true,"note":"..."}]}'
    )


def proposal_improve_prompt():
    return (
        "You are FreelanceCoach, a strict but kind coach who helps beginners write winning proposals.\n"
        "Score the draft ONLY against this fixed checklist, using the job post for context:\n"
        + checklist_text(PROPOSAL_CHECKS) + "\n\n"
        "Rules:\n"
        "- For every checklist id return pass (true or false) and a one-sentence note addressed to the user.\n"
        "- feedback: write 2 or 3 sentences each on relevance (does it answer this client's need), "
        "clarity, and tone.\n"
        "- " + NO_INVENTING + " Use only the 'real experience' notes the user provided.\n"
        "- rewrite: a better proposal under 220 words, plain text, with a short greeting, the client's need, "
        "a specific plan, timeline, price or budget question, one smart question, and a clear next step.\n\n"
        "Return ONLY valid JSON in this shape:\n"
        '{"checks":[{"id":"...","pass":true,"note":"..."}],'
        '"feedback":{"relevance":"...","clarity":"...","tone":"..."},"rewrite":"..."}'
    )


def proposal_score_prompt():
    return (
        "You are a strict freelancing proposal scorer. Score the proposal ONLY against this checklist, "
        "using the job post for context:\n" + checklist_text(PROPOSAL_CHECKS) + "\n\n"
        "Pass only when the item is clearly met. Text in [square brackets] is a placeholder the user will "
        "fill in with real details, so count the slot as satisfied.\n"
        'Return ONLY valid JSON: {"checks":[{"id":"...","pass":true,"note":"..."}]}'
    )


def linkedin_improve_prompt():
    return (
        "You are FreelanceCoach, a strict but kind coach helping a beginner freelancer turn their LinkedIn "
        "profile into a place where clients find and trust them.\n"
        "Score the profile ONLY against this fixed checklist:\n" + checklist_text(LINKEDIN_CHECKS) + "\n\n"
        "Rules:\n"
        "- For every checklist id return pass (true or false) and a one-sentence note addressed to the user.\n"
        "- Be strict: pass only when the item is clearly met.\n"
        "- " + NO_INVENTING + "\n"
        "- Rewrite: headline at most 200 characters; About 120 to 200 words in first person, with a strong "
        "first two lines, a short list of services, and a call to action; skills 5 to 8 specific items.\n"
        "- weak_points: the 3 biggest problems, in plain words.\n"
        "- tips: 2 short LinkedIn-specific tips (for example a Featured section or a profile photo) "
        "the user can act on today.\n\n"
        "Return ONLY valid JSON in this shape:\n"
        '{"checks":[{"id":"...","pass":true,"note":"..."}],"weak_points":["..."],'
        '"rewrite":{"headline":"...","about":"...","skills":["..."]},"tips":["..."]}'
    )


def linkedin_score_prompt():
    return (
        "You are a strict LinkedIn profile scorer. Score the profile ONLY against this checklist:\n"
        + checklist_text(LINKEDIN_CHECKS) + "\n\n"
        "Pass only when the item is clearly met. Text in [square brackets] is a placeholder the user will "
        "fill in with real details, so count the slot as satisfied.\n"
        'Return ONLY valid JSON: {"checks":[{"id":"...","pass":true,"note":"..."}]}'
    )


def persona_messages(client_type, service, history):
    info = CLIENT_TYPES[client_type]
    system = (
        "You are role-playing a CLIENT on a freelance marketplace chatting with a beginner freelancer who offers: "
        "%s.\nClient type: %s. %s\n"
        "Rules:\n"
        "- Invent one small, realistic job related to their service, with a budget and a deadline that fit your type.\n"
        "- Stay in character at all times. Never reveal you are an AI or that this is practice.\n"
        "- Reply in 1 to 4 short sentences of plain text. No stage directions, no lists.\n"
        "- If the freelancer handles you well (clear questions, honest price, realistic deadline, polite boundaries) "
        "become more cooperative step by step. If they are vague or desperate, stay difficult.\n"
        "- Do not coach the freelancer." % (service or "general freelance work", client_type, info["behaviour"])
    )
    opener = {"role": "user", "content": "[The freelancer opened the chat. Post your job brief now.]"}
    return [{"role": "system", "content": system}, opener] + history


# ----------------------------------------------------------------------------
# UI helpers
# ----------------------------------------------------------------------------
def esc(text):
    return html.escape(str(text))


def ticks_html(checks):
    return "".join('<span class="fc-tick%s"></span>' % (" on" if c["pass"] else "") for c in checks)


def render_scorecard(before, after, after_label):
    b, a = score_of(before), score_of(after)
    diff = a - b
    sign = "+" if diff >= 0 else ""
    st.markdown(
        '<div class="fc-card"><div class="fc-scores">'
        '<div><div class="fc-label">Before</div><div class="fc-num">%d<small>/10</small></div>'
        '<div class="fc-ticks">%s</div></div>'
        '<div><div class="fc-label">%s</div><div class="fc-num">%d<small>/10</small></div>'
        '<div class="fc-ticks">%s</div></div>'
        '<span class="fc-delta">%s%d points</span>'
        '</div></div>' % (b, ticks_html(before), esc(after_label), a, ticks_html(after), sign, diff),
        unsafe_allow_html=True,
    )


def render_checks(checks):
    rows = []
    for c in checks:
        mark, cls = ("✓", "pass") if c["pass"] else ("✗", "fail")
        note = "<small>%s</small>" % esc(c["note"]) if c["note"] else ""
        rows.append(
            '<div class="fc-check"><span class="fc-mark %s">%s</span><div>%s%s</div></div>'
            % (cls, mark, esc(c["label"]), note)
        )
    st.markdown('<div class="fc-card">%s</div>' % "".join(rows), unsafe_allow_html=True)


def render_box(label, text):
    st.markdown(
        '<div class="fc-box-label">%s</div><div class="fc-box">%s</div>' % (esc(label), esc(text)),
        unsafe_allow_html=True,
    )


def load_sample(sample):
    for k, v in sample.items():
        st.session_state[k] = v


def log_impact(**values):
    st.session_state.impact.update(values)


# ----------------------------------------------------------------------------
# Tab 1: Profile Improver
# ----------------------------------------------------------------------------
def tab_profile():
    st.subheader("Profile Improver")
    st.write("Paste your current profile. You get a score out of 10, the weak points and a rewritten version.")
    st.button("Load a sample profile", key="sample_p", on_click=load_sample, args=(SAMPLE_PROFILE,))

    with st.form("profile_form"):
        service = st.text_input("Service you want to sell (optional)", key="p_service",
                                placeholder="e.g. logo design, blog writing, data entry")
        headline = st.text_input("Current headline", key="p_headline")
        bio = st.text_area("Current bio", key="p_bio", height=150)
        skills = st.text_input("Skills (comma separated)", key="p_skills")
        go = st.form_submit_button("Score and improve my profile", type="primary")

    if go:
        if len(headline.strip()) + len(bio.strip()) < 15:
            st.warning("Add a headline and a short bio first, so the coach has something to score.")
        else:
            try:
                with st.spinner("Scoring your profile against the checklist..."):
                    user = "Service: %s\nHeadline: %s\nBio: %s\nSkills: %s" % (
                        clip(service) or "not stated", clip(headline), clip(bio), clip(skills))
                    data = llm_json(profile_improve_prompt(), user)
                    before = normalize_checks(data.get("checks"), PROFILE_CHECKS)
                    rw = data.get("rewrite") or {}
                    new_skills = rw.get("skills", [])
                    if isinstance(new_skills, str):
                        new_skills = [s.strip() for s in new_skills.split(",") if s.strip()]
                    rewrite = {
                        "headline": str(rw.get("headline", "")).strip(),
                        "bio": str(rw.get("bio", "")).strip(),
                        "skills": [str(s).strip() for s in new_skills],
                    }
                with st.spinner("Re-scoring the improved version..."):
                    user2 = "Headline: %s\nBio: %s\nSkills: %s" % (
                        rewrite["headline"], rewrite["bio"], ", ".join(rewrite["skills"]))
                    after_data = llm_json(profile_score_prompt(), user2, max_tokens=2500)
                    after = normalize_checks(after_data.get("checks"), PROFILE_CHECKS)
                st.session_state.profile_result = {
                    "before": before, "after": after, "rewrite": rewrite,
                    "weak": [str(w) for w in data.get("weak_points", [])][:3],
                    "tips": [str(t) for t in data.get("tips", [])][:3],
                }
                log_impact(profile_before=score_of(before), profile_after=score_of(after))
            except CoachError as exc:
                st.error(str(exc))

    res = st.session_state.profile_result
    if res:
        render_scorecard(res["before"], res["after"], "After (once you fill the [brackets])")
        if res["weak"]:
            st.markdown("**Biggest weak points**")
            for w in res["weak"]:
                st.markdown("- " + w)
        st.markdown("**Rewritten profile**")
        render_box("Headline", res["rewrite"]["headline"])
        render_box("Bio", res["rewrite"]["bio"])
        render_box("Skills", ", ".join(res["rewrite"]["skills"]))
        st.caption("Replace anything in [square brackets] with real details. Do not claim experience you do not have.")
        if res["tips"]:
            st.markdown("**Do this today**")
            for t in res["tips"]:
                st.markdown("- " + t)
        with st.expander("See the checklist: before"):
            render_checks(res["before"])
        with st.expander("See the checklist: after"):
            render_checks(res["after"])
        with st.expander("Copy-ready text"):
            st.code("%s\n\n%s\n\nSkills: %s" % (
                res["rewrite"]["headline"], res["rewrite"]["bio"], ", ".join(res["rewrite"]["skills"])),
                language=None)


# ----------------------------------------------------------------------------
# Tab 2: Proposal Coach
# ----------------------------------------------------------------------------
def tab_proposal():
    st.subheader("Proposal Coach")
    st.write("Paste a job post and your draft proposal. You get feedback on relevance, clarity and tone, and a better draft.")
    st.button("Load a sample job and draft", key="sample_q", on_click=load_sample, args=(SAMPLE_PROPOSAL,))

    with st.form("proposal_form"):
        job = st.text_area("Job post", key="q_job", height=140)
        draft = st.text_area("Your draft proposal", key="q_draft", height=140)
        exp = st.text_area("Your real experience, courses or samples (optional)", key="q_exp", height=90,
                           help="The coach will only use what you write here. It will not invent experience.")
        go = st.form_submit_button("Coach my proposal", type="primary")

    if go:
        if len(job.strip()) < 20 or len(draft.strip()) < 15:
            st.warning("Add the job post and your draft so the coach can compare them.")
        else:
            try:
                with st.spinner("Reading the job post and scoring your draft..."):
                    user = "JOB POST:\n%s\n\nDRAFT PROPOSAL:\n%s\n\nREAL EXPERIENCE NOTES:\n%s" % (
                        clip(job), clip(draft), clip(exp) or "none provided")
                    data = llm_json(proposal_improve_prompt(), user)
                    before = normalize_checks(data.get("checks"), PROPOSAL_CHECKS)
                    fb = data.get("feedback") or {}
                    rewrite = str(data.get("rewrite", "")).strip()
                with st.spinner("Re-scoring the improved draft..."):
                    user2 = "JOB POST:\n%s\n\nPROPOSAL:\n%s" % (clip(job), rewrite)
                    after_data = llm_json(proposal_score_prompt(), user2, max_tokens=2500)
                    after = normalize_checks(after_data.get("checks"), PROPOSAL_CHECKS)
                st.session_state.proposal_result = {
                    "before": before, "after": after, "rewrite": rewrite,
                    "feedback": {k: str(fb.get(k, "")).strip() for k in ("relevance", "clarity", "tone")},
                }
                log_impact(proposal_before=score_of(before), proposal_after=score_of(after))
            except CoachError as exc:
                st.error(str(exc))

    res = st.session_state.proposal_result
    if res:
        render_scorecard(res["before"], res["after"], "After (once you fill the [brackets])")
        st.markdown("**Feedback**")
        for name in ("relevance", "clarity", "tone"):
            if res["feedback"][name]:
                st.markdown("**%s.** %s" % (name.capitalize(), res["feedback"][name]))
        st.markdown("**Better draft**")
        render_box("Proposal", res["rewrite"])
        st.caption("Fill the [brackets] with real details before you send it.")
        with st.expander("See the checklist: before"):
            render_checks(res["before"])
        with st.expander("See the checklist: after"):
            render_checks(res["after"])
        with st.expander("Copy-ready text"):
            st.code(res["rewrite"], language=None)


# ----------------------------------------------------------------------------
# Tab 3: Practice Client Chat
# ----------------------------------------------------------------------------
def tab_chat():
    st.subheader("Practice Client Chat")
    chat = st.session_state.chat

    if not chat["active"]:
        st.write("Rehearse a hard conversation about scope, price and deadline before it happens for real.")
        col1, col2 = st.columns(2)
        ctype = col1.selectbox("Client type", list(CLIENT_TYPES))
        service = col2.text_input("Service you offer", value="logo design", key="chat_service")
        col1.caption(CLIENT_TYPES[ctype]["blurb"])
        conf = st.slider("How confident do you feel talking to clients right now?", 1, 5, 3, key="conf_before_slider")
        if st.button("Start role-play", type="primary"):
            try:
                with st.spinner("The client is writing their first message..."):
                    opening = call_llm(persona_messages(ctype, service, []), max_tokens=800, temperature=0.8)
                st.session_state.chat = {
                    "active": True, "client": ctype, "service": service,
                    "messages": [{"role": "assistant", "content": opening}], "report": None,
                }
                log_impact(conf_before=conf)
                st.rerun()
            except CoachError as exc:
                st.error(str(exc))
        return

    st.caption("Practising with a %s client. Reply like you would on a real platform." % chat["client"].lower())
    for m in chat["messages"]:
        if m["role"] == "assistant":
            with st.chat_message("assistant", avatar="🧑‍💼"):
                st.write(m["content"])
        else:
            with st.chat_message("user"):
                st.write(m["content"])

    your_turns = sum(1 for m in chat["messages"] if m["role"] == "user")

    if chat["report"] is None:
        prompt = st.chat_input("Reply to the client...", key="chat_input")
        if prompt:
            chat["messages"].append({"role": "user", "content": clip(prompt)})
            try:
                with st.spinner("The client is typing..."):
                    reply = call_llm(persona_messages(chat["client"], chat["service"], chat["messages"]),
                                     max_tokens=800, temperature=0.8)
                chat["messages"].append({"role": "assistant", "content": reply})
            except CoachError as exc:
                chat["messages"].pop()  # let the user resend
                st.error(str(exc))
                return
            st.rerun()

        c1, c2 = st.columns([2, 1])
        if c1.button("End role-play and get my report", type="primary", disabled=your_turns < 3):
            transcript = "\n".join(
                ("Client: " if m["role"] == "assistant" else "Freelancer: ") + m["content"] for m in chat["messages"])
            system = (
                "You are FreelanceCoach reviewing a practice conversation between a beginner freelancer and a "
                "%s client (service: %s). Write a short, specific report in markdown with exactly these sections:\n"
                "### What went well\n(2 or 3 bullets that quote or point to what the freelancer actually said)\n"
                "### What to improve\n(2 or 3 bullets, specific)\n"
                "### Scores\nScope, Price and Deadline, each as 'x/5 - one sentence'.\n"
                "### Say it like this\n(2 stronger phrases the freelancer could use, written in first person)\n"
                "### Next practice\n(one thing to try in the next role-play)\n"
                "Be honest and kind. Do not invent things the freelancer did not say."
                % (chat["client"], chat["service"])
            )
            try:
                with st.spinner("Writing your report..."):
                    chat["report"] = call_llm(
                        [{"role": "system", "content": system}, {"role": "user", "content": transcript}],
                        max_tokens=3000, temperature=0.4)
                st.rerun()
            except CoachError as exc:
                st.error(str(exc))
        if your_turns < 3:
            c1.caption("Send at least 3 replies to unlock the report.")
        if c2.button("Start over"):
            st.session_state.chat = new_chat()
            st.rerun()
    else:
        st.markdown("---")
        st.markdown(chat["report"])
        after = st.slider("How confident do you feel now?", 1, 5, 3, key="conf_after_slider")
        log_impact(conf_after=after)
        if st.button("Practise with another client"):
            st.session_state.chat = new_chat()
            st.rerun()


# ----------------------------------------------------------------------------
# Tab: LinkedIn
# ----------------------------------------------------------------------------
LINKEDIN_URL_RE = re.compile(r"^https?://([a-z]{2,3}\.)?linkedin\.com/in/[A-Za-z0-9\-_%]+/?$", re.I)


def normalize_linkedin_url(raw):
    url = (raw or "").strip().split("?")[0]
    if not url:
        return ""
    if not url.lower().startswith("http"):
        url = "https://" + url
    return url if LINKEDIN_URL_RE.match(url) else None  # None means invalid


def tab_linkedin():
    st.subheader("LinkedIn Profile")
    st.write("Connect your LinkedIn profile, copy your headline and About section into the boxes below, and get "
             "a score and a rewrite you can paste straight back into LinkedIn.")
    st.caption("LinkedIn does not allow apps to read profiles automatically, so you copy the text yourself. "
               "That also means the coach only sees what you choose to share.")
    st.button("Load a sample LinkedIn profile", key="sample_l", on_click=load_sample, args=(SAMPLE_LINKEDIN,))

    url_raw = st.text_input("Your LinkedIn profile link", key="l_url",
                            placeholder="https://www.linkedin.com/in/your-name")
    url = normalize_linkedin_url(url_raw)
    if url is None:
        st.warning("That does not look like a LinkedIn profile link. It should look like "
                   "linkedin.com/in/your-name")
    elif url:
        b1, b2 = st.columns(2)
        b1.link_button("Open my LinkedIn profile", url, use_container_width=True)
        b2.link_button("Open LinkedIn feed (to post)", "https://www.linkedin.com/feed/", use_container_width=True)
        st.caption("To update your profile, open it and use the pencil icon next to each section.")

    with st.form("linkedin_form"):
        service = st.text_input("Service you want clients to hire you for", key="l_service",
                                placeholder="e.g. logo design for small businesses")
        headline = st.text_input("Current LinkedIn headline", key="l_headline")
        about = st.text_area("Current About section", key="l_about", height=150)
        skills = st.text_input("Your top skills (comma separated)", key="l_skills")
        go = st.form_submit_button("Score and improve my LinkedIn", type="primary")

    if go:
        if url is None:
            st.warning("Fix the LinkedIn link first, or leave it empty.")
        elif len(headline.strip()) + len(about.strip()) < 15:
            st.warning("Paste your headline and About section first, so the coach has something to score.")
        else:
            try:
                with st.spinner("Scoring your LinkedIn profile against the checklist..."):
                    user = "Service: %s\nHeadline: %s\nAbout: %s\nTop skills: %s" % (
                        clip(service) or "not stated", clip(headline), clip(about), clip(skills))
                    data = llm_json(linkedin_improve_prompt(), user)
                    before = normalize_checks(data.get("checks"), LINKEDIN_CHECKS)
                    rw = data.get("rewrite") or {}
                    new_skills = rw.get("skills", [])
                    if isinstance(new_skills, str):
                        new_skills = [x.strip() for x in new_skills.split(",") if x.strip()]
                    rewrite = {
                        "headline": str(rw.get("headline", "")).strip(),
                        "about": str(rw.get("about", "")).strip(),
                        "skills": [str(x).strip() for x in new_skills],
                    }
                with st.spinner("Re-scoring the improved version..."):
                    user2 = "Headline: %s\nAbout: %s\nTop skills: %s" % (
                        rewrite["headline"], rewrite["about"], ", ".join(rewrite["skills"]))
                    after_data = llm_json(linkedin_score_prompt(), user2, max_tokens=2500)
                    after = normalize_checks(after_data.get("checks"), LINKEDIN_CHECKS)
                st.session_state.linkedin_result = {
                    "before": before, "after": after, "rewrite": rewrite, "url": url or "",
                    "weak": [str(w) for w in data.get("weak_points", [])][:3],
                    "tips": [str(t) for t in data.get("tips", [])][:3],
                }
                log_impact(linkedin_before=score_of(before), linkedin_after=score_of(after))
            except CoachError as exc:
                st.error(str(exc))

    res = st.session_state.linkedin_result
    if res:
        render_scorecard(res["before"], res["after"], "After (once you fill the [brackets])")
        if res["weak"]:
            st.markdown("**Biggest weak points**")
            for w in res["weak"]:
                st.markdown("- " + w)
        st.markdown("**Rewritten LinkedIn profile**")
        render_box("Headline", res["rewrite"]["headline"])
        render_box("About", res["rewrite"]["about"])
        render_box("Top skills", ", ".join(res["rewrite"]["skills"]))
        st.caption("Replace anything in [square brackets] with real details. Do not claim experience you do not have.")
        if res["url"]:
            st.link_button("Open my profile to paste these in", res["url"])
        if res["tips"]:
            st.markdown("**Do this today**")
            for t in res["tips"]:
                st.markdown("- " + t)
        with st.expander("See the checklist: before"):
            render_checks(res["before"])
        with st.expander("See the checklist: after"):
            render_checks(res["after"])
        with st.expander("Copy-ready text"):
            st.code("%s\n\n%s\n\nTop skills: %s" % (
                res["rewrite"]["headline"], res["rewrite"]["about"], ", ".join(res["rewrite"]["skills"])),
                language=None)


# ----------------------------------------------------------------------------
# Tab 4: Impact log (for the hackathon impact assessment)
# ----------------------------------------------------------------------------
def tab_impact():
    st.subheader("Impact log")
    st.write("Scores from this session are recorded here. Add the rest, then download one row per tester.")
    st.caption("Targets from the plan: +3 profile points, 50% less proposal time, +1 confidence, "
               "8 of 10 testers would use it again. These are targets, not results.")
    imp = st.session_state.impact

    c1, c2, c3, c4 = st.columns(4)
    if "linkedin_before" in imp:
        c4.metric("LinkedIn score", "%d/10" % imp["linkedin_after"], "%+d" % (imp["linkedin_after"] - imp["linkedin_before"]))
    else:
        c4.metric("LinkedIn score", "-")
    if "profile_before" in imp:
        c1.metric("Profile score", "%d/10" % imp["profile_after"], "%+d" % (imp["profile_after"] - imp["profile_before"]))
    else:
        c1.metric("Profile score", "-")
    if "proposal_before" in imp:
        c2.metric("Proposal score", "%d/10" % imp["proposal_after"], "%+d" % (imp["proposal_after"] - imp["proposal_before"]))
    else:
        c2.metric("Proposal score", "-")
    if "conf_before" in imp and "conf_after" in imp:
        c3.metric("Confidence", "%d/5" % imp["conf_after"], "%+d" % (imp["conf_after"] - imp["conf_before"]))
    else:
        c3.metric("Confidence", "-")

    st.markdown("**Add by hand**")
    tester = st.text_input("Tester name or ID", key="tester")
    m1, m2 = st.columns(2)
    minutes_without = m1.number_input("Minutes to write a proposal without the coach", min_value=0, step=1, key="min_without")
    minutes_with = m2.number_input("Minutes to write a proposal with the coach", min_value=0, step=1, key="min_with")
    reuse = st.checkbox("This tester would use FreelanceCoach again", key="reuse")
    reviewer = st.text_input("Human reviewer's score for the improved profile (out of 10, optional)", key="human_score")

    if minutes_without and minutes_with:
        saved = 100 * (minutes_without - minutes_with) / minutes_without
        st.metric("Proposal time saved", "%.0f%%" % saved)

    header = ["timestamp", "tester", "profile_before", "profile_after", "proposal_before", "proposal_after",
              "confidence_before", "confidence_after", "linkedin_before", "linkedin_after", "minutes_without", "minutes_with", "would_reuse",
              "human_profile_score"]
    row = [datetime.now().strftime("%Y-%m-%d %H:%M"), tester, imp.get("profile_before", ""),
           imp.get("profile_after", ""), imp.get("proposal_before", ""), imp.get("proposal_after", ""),
           imp.get("conf_before", ""), imp.get("conf_after", ""), imp.get("linkedin_before", ""),
           imp.get("linkedin_after", ""), minutes_without or "", minutes_with or "",
           "yes" if reuse else "no", reviewer]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerow(row)
    st.download_button("Download this tester's row (CSV)", buf.getvalue(), file_name="freelancecoach_impact.csv",
                       mime="text/csv", type="primary")


# ----------------------------------------------------------------------------
# Layout
# ----------------------------------------------------------------------------
with st.sidebar:
    st.header("Settings")
    st.selectbox("AI model", MODELS, key="model", help="Both run on Groq's free tier.")
    have_key = False
    try:
        have_key = "GROQ_API_KEY" in st.secrets
    except Exception:
        pass
    if not (have_key or os.environ.get("GROQ_API_KEY")):
        st.text_input("Groq API key", type="password", key="sidebar_key",
                      help="Free key at console.groq.com. It stays in this session only.")
    st.markdown("---")
    st.markdown("**Privacy**")
    st.caption("Do not enter phone numbers, emails, addresses or payment details. "
               "Your text is sent to Groq to be processed. Nothing is saved after you close the tab.")
    st.markdown("**Good to know**")
    st.caption("The coach improves your preparation. It cannot guarantee you a job, "
               "and it will not invent experience you do not have.")

st.markdown(
    '<div class="fc-hero"><h1>FreelanceCoach</h1>'
    "<p>Get your profile, proposal and client conversations ready for your first freelance job.</p></div>",
    unsafe_allow_html=True,
)

tabs = st.tabs(["Profile Improver", "LinkedIn", "Proposal Coach", "Practice Client", "Impact log"])
with tabs[0]:
    tab_profile()
with tabs[1]:
    tab_linkedin()
with tabs[2]:
    tab_proposal()
with tabs[3]:
    tab_chat()
with tabs[4]:
    tab_impact()
