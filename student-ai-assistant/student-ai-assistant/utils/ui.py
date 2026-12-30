"""Look & feel: custom CSS and small HTML helpers.

Change the colors by editing --c1, --c2 and --c3 at the top of the CSS below.
"""
import html

import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap');

:root {
    --c1: #4F46E5;   /* indigo  */
    --c2: #7C3AED;   /* violet  */
    --c3: #EC4899;   /* pink    */
    --ink: #1F2340;
    --muted: #5B6082;
    --soft: #F4F5FF;
}

/* ---------- Fonts (text only, so icons keep working) ---------- */
h1, h2, h3, h4, h5, h6,
.stMarkdown p, .stMarkdown li, label p, button p,
textarea, input { font-family: 'Poppins', sans-serif; }

/* ---------- Page background & layout ---------- */
.stApp {
    background:
        radial-gradient(1100px 500px at 90% -10%, rgba(124, 58, 237, .10), transparent 60%),
        radial-gradient(900px 500px at -10% 5%, rgba(79, 70, 229, .08), transparent 60%),
        #FFFFFF;
}
.block-container { padding-top: 2rem; max-width: 1000px; }
[data-testid="stHeader"] { background: transparent; }
footer { visibility: hidden; }
.stAppDeployButton { display: none; }

/* ---------- Page titles (st.header) ---------- */
[data-testid="stHeading"] h2 {
    font-weight: 700;
    color: var(--ink);
    padding-left: .8rem;
    border-left: 5px solid;
    border-image: linear-gradient(180deg, var(--c1), var(--c3)) 1;
}

/* ---------- Sidebar ---------- */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #EEF0FF 0%, #F8F1FF 100%);
    border-right: 1px solid rgba(79, 70, 229, .12);
}
[data-testid="stSidebar"] h1 {
    font-size: 1.5rem;
    font-weight: 700;
    background: linear-gradient(90deg, var(--c1), var(--c2));
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
[data-testid="stSidebar"] [role="radiogroup"] { gap: .25rem; }
[data-testid="stSidebar"] [role="radiogroup"] label {
    width: 100%;
    padding: .55rem .85rem;
    border-radius: 12px;
    cursor: pointer;
    transition: background .15s ease;
}
[data-testid="stSidebar"] [role="radiogroup"] label:hover { background: rgba(79, 70, 229, .09); }
[data-testid="stSidebar"] [role="radiogroup"] label > div:not(:has(p)) { display: none; }  /* hide radio dot */
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
    background: linear-gradient(90deg, var(--c1), var(--c2));
    box-shadow: 0 6px 14px rgba(79, 70, 229, .30);
}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {
    color: #fff !important;
    font-weight: 600;
}

/* ---------- Buttons ---------- */
button[kind="primary"],
button[data-testid="stBaseButton-primary"],
button[data-testid="stBaseButton-primaryFormSubmit"] {
    background: linear-gradient(90deg, var(--c1), var(--c2));
    border: none;
    color: #fff;
    font-weight: 600;
    border-radius: 12px;
    padding: .55rem 1.3rem;
    box-shadow: 0 6px 16px rgba(79, 70, 229, .30);
    transition: transform .15s ease, box-shadow .15s ease;
}
button[kind="primary"]:hover,
button[data-testid="stBaseButton-primary"]:hover,
button[data-testid="stBaseButton-primaryFormSubmit"]:hover {
    transform: translateY(-2px);
    box-shadow: 0 10px 22px rgba(79, 70, 229, .40);
    color: #fff;
}
button[kind="secondary"],
button[data-testid="stBaseButton-secondary"],
.stDownloadButton button {
    border-radius: 12px;
    border: 1.5px solid rgba(79, 70, 229, .35);
    font-weight: 500;
    transition: all .15s ease;
}
button[kind="secondary"]:hover,
button[data-testid="stBaseButton-secondary"]:hover,
.stDownloadButton button:hover {
    border-color: var(--c1);
    color: var(--c1);
    background: rgba(79, 70, 229, .06);
}

/* ---------- Inputs ---------- */
.stTextInput input, .stTextArea textarea, .stNumberInput input { border-radius: 12px; }
[data-baseweb="select"] > div { border-radius: 12px; }
[data-testid="stFileUploaderDropzone"] {
    border-radius: 14px;
    border: 2px dashed rgba(79, 70, 229, .35);
    background: rgba(79, 70, 229, .03);
}
[data-testid="stAlert"] { border-radius: 14px; }
[data-testid="stExpander"] { border-radius: 14px; }

/* ---------- Tabs ---------- */
.stTabs [data-baseweb="tab-list"] {
    gap: .4rem;
    background: var(--soft);
    padding: .35rem;
    border-radius: 14px;
    border-bottom: none;
}
.stTabs [data-baseweb="tab"] { border-radius: 10px; padding: .4rem 1rem; height: auto; }
.stTabs [aria-selected="true"] {
    background: #fff;
    color: var(--c1);
    box-shadow: 0 2px 8px rgba(79, 70, 229, .15);
}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }

/* ---------- Chat ---------- */
[data-testid="stChatMessage"] {
    background: #fff;
    border: 1px solid rgba(79, 70, 229, .10);
    border-radius: 16px;
    padding: 1rem 1.2rem;
    margin-bottom: .6rem;
    box-shadow: 0 2px 10px rgba(31, 35, 64, .05);
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    background: linear-gradient(135deg, rgba(79, 70, 229, .08), rgba(124, 58, 237, .08));
}
[data-testid="stChatInput"] { border-radius: 16px; }

/* ---------- Metrics & bordered containers ---------- */
[data-testid="stMetric"] {
    background: #fff;
    border: 1px solid rgba(79, 70, 229, .12);
    border-radius: 16px;
    padding: 1rem 1.2rem;
    box-shadow: 0 4px 14px rgba(31, 35, 64, .05);
}
[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 18px; }

/* ---------- Home: hero banner ---------- */
.hero {
    position: relative;
    overflow: hidden;
    background: linear-gradient(135deg, #4F46E5 0%, #7C3AED 55%, #EC4899 100%);
    border-radius: 24px;
    padding: 2.4rem 2.2rem;
    margin-bottom: 1.6rem;
    color: #fff;
    box-shadow: 0 18px 40px rgba(79, 70, 229, .30);
}
.hero::after {
    content: "";
    position: absolute;
    right: -60px; top: -60px;
    width: 240px; height: 240px;
    border-radius: 50%;
    background: rgba(255, 255, 255, .12);
}
.hero .badge {
    display: inline-block;
    background: rgba(255, 255, 255, .22);
    padding: .25rem .85rem;
    border-radius: 999px;
    font-size: .8rem;
    margin-bottom: .8rem;
}
.hero h1 { color: #fff; margin: 0; padding: 0 !important; font-size: 2.1rem; font-weight: 700; line-height: 1.2; }
.hero p { color: rgba(255, 255, 255, .92); margin: .7rem 0 0; font-size: 1.05rem; max-width: 620px; }

/* ---------- Home: feature cards ---------- */
.feature-card {
    background: #fff;
    border: 1px solid rgba(79, 70, 229, .12);
    border-radius: 18px;
    padding: 1.3rem 1.2rem;
    min-height: 175px;
    margin-bottom: .5rem;
    box-shadow: 0 4px 16px rgba(31, 35, 64, .06);
    transition: transform .2s ease, box-shadow .2s ease, border-color .2s ease;
}
.feature-card:hover {
    transform: translateY(-4px);
    box-shadow: 0 14px 30px rgba(79, 70, 229, .18);
    border-color: rgba(124, 58, 237, .45);
}
.feature-card .ico {
    width: 3.2rem; height: 3.2rem;
    display: flex; align-items: center; justify-content: center;
    font-size: 1.8rem;
    border-radius: 14px;
    margin-bottom: .7rem;
    background: linear-gradient(135deg, rgba(79, 70, 229, .12), rgba(236, 72, 153, .12));
}
.feature-card h4 { margin: 0 0 .3rem; padding: 0; color: var(--ink); font-size: 1.05rem; }
.feature-card p { margin: 0; color: var(--muted); font-size: .9rem; line-height: 1.45; }
[data-testid="stColumn"]:has(.feature-card) button,
[data-testid="column"]:has(.feature-card) button { width: 100%; }

/* ---------- Flashcards ---------- */
.flashcard {
    min-height: 210px;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    text-align: center;
    color: #fff;
    border-radius: 22px;
    padding: 2.6rem 2rem;
    margin: .5rem 0 1rem;
    box-shadow: 0 16px 36px rgba(79, 70, 229, .28);
}
.flashcard.front { background: linear-gradient(135deg, #4F46E5, #7C3AED); }
.flashcard.back  { background: linear-gradient(135deg, #059669, #10B981 60%, #34D399); box-shadow: 0 16px 36px rgba(16, 185, 129, .28); }
.flashcard .tag { font-size: .75rem; letter-spacing: .15em; text-transform: uppercase; opacity: .85; margin-bottom: .8rem; }
.flashcard .text { font-size: 1.5rem; font-weight: 600; line-height: 1.4; }

@media (max-width: 640px) {
    .hero { padding: 1.6rem 1.3rem; }
    .hero h1 { font-size: 1.6rem; }
    .flashcard .text { font-size: 1.2rem; }
}
</style>
"""


def inject_css():
    """Call once at the top of app.py."""
    st.markdown(CSS, unsafe_allow_html=True)


def hero(title: str, subtitle: str, badge: str = ""):
    """Big gradient banner (kept on one line so Markdown doesn't break the HTML)."""
    badge_html = f'<div class="badge">{html.escape(badge)}</div>' if badge else ""
    st.markdown(
        f'<div class="hero">{badge_html}<h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )


def feature_card(icon: str, title: str, description: str):
    st.markdown(
        f'<div class="feature-card"><div class="ico">{icon}</div>'
        f"<h4>{html.escape(title)}</h4><p>{html.escape(description)}</p></div>",
        unsafe_allow_html=True,
    )


def flashcard(side: str, text: str):
    """side is 'front' (question) or 'back' (answer)."""
    tag = "Answer" if side == "back" else "Question"
    safe = html.escape(text).replace("\n", "<br>")
    st.markdown(
        f'<div class="flashcard {side}"><div class="tag">{tag}</div><div class="text">{safe}</div></div>',
        unsafe_allow_html=True,
    )
