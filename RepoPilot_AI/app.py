import os
import json
import re
import streamlit as st
import pandas as pd
import plotly.express as px

from agent import ask_repository_agent, GEMINI_MODELS
from github_client import GitHubClient, parse_repo_url, GitHubAPIError
from memory_store import MemoryStore
from tools import RepositoryInfoTool, LanguageAnalyzerTool, READMEReaderTool

st.set_page_config(page_title="RepoPilot AI", page_icon="🧭", layout="wide")

st.markdown("""
<style>
:root { color-scheme: light; }
.stApp { background: #f6f8fa; color: #1f2328; }
.block-container { padding-top: 1.5rem; max-width: 1450px; }
[data-testid="stSidebar"] { background: #eef2f6; border-right: 1px solid #d0d7de; }
.hero { background: linear-gradient(110deg,#1f2328,#24292f); color: white; padding: 1.35rem 1.6rem;
        border-radius: 14px; margin-bottom: 1.1rem; }
.hero p { color: #d1d9e0; margin-bottom: 0; }
.metric-card { background: white; border: 1px solid #d0d7de; border-radius: 12px;
               padding: 16px; min-height: 104px; }
.metric-label { color: #59636e; font-size: .85rem; }
.metric-value { font-size: 1.7rem; font-weight: 700; color: #1f2328; }
.panel { background: white; border: 1px solid #d0d7de; border-radius: 12px; padding: 16px; }
.stButton>button { border-radius: 9px; }
.small-muted { color: #59636e; font-size: .88rem; }
</style>
""", unsafe_allow_html=True)

if "repo" not in st.session_state: st.session_state.repo = None
if "repo_url" not in st.session_state: st.session_state.repo_url = ""
if "languages" not in st.session_state: st.session_state.languages = None
if "readme" not in st.session_state: st.session_state.readme = None
if "analysis" not in st.session_state: st.session_state.analysis = ""
if "messages" not in st.session_state: st.session_state.messages = []
if "activity" not in st.session_state: st.session_state.activity = []
if "user_key" not in st.session_state: st.session_state.user_key = "local-session"

def add_activity(message):
    st.session_state.activity.append(message)
    st.session_state.activity = st.session_state.activity[-80:]

with st.sidebar:
    st.markdown("## 🧭 RepoPilot AI")
    st.caption("GitHub Repository Analyst Agent")
    configured_key = st.secrets.get("GEMINI_API_KEY", os.getenv("GEMINI_API_KEY", ""))
    gemini_key = st.text_input("Gemini API key", type="password",
                               value=st.session_state.get("gemini_key", configured_key),
                               help="Stored only in this Streamlit session. Never commit it.")
    st.session_state.gemini_key = gemini_key.strip()
    if gemini_key:
        st.success("API key entered. It will be checked on the first agent request.")
    else:
        st.info("Add a Gemini API key to enable AI analysis and chat.")
    st.markdown("---")
    mongo_uri = st.text_input("MongoDB Atlas URI (optional)", type="password",
                              help="Optional. Leave blank to use session-only memory.")
    st.caption("Short-term memory is always on for this browser session.")
    memory = MemoryStore(mongo_uri or os.getenv("MONGODB_URI"))
    if memory.enabled:
        st.success("MongoDB Atlas connected")
    elif memory.error:
        st.warning(memory.error)
    else:
        st.caption("Long-term memory disabled.")
    st.markdown("---")
    if st.button("＋ New Chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.analysis = ""
        add_activity("Started a new chat; repository analysis retained.")
        st.rerun()
    if st.button("Clear Analysis", use_container_width=True):
        st.session_state.repo = None
        st.session_state.repo_url = ""
        st.session_state.languages = None
        st.session_state.readme = None
        st.session_state.analysis = ""
        st.session_state.messages = []
        st.session_state.activity = []
        st.rerun()
    st.markdown("---")
    st.caption("Public repositories only · No GitHub token required")

st.markdown("""
<div class="hero">
  <h1 style="margin:0;">🧭 RepoPilot AI</h1>
  <p>Explore public GitHub repositories with an AI-powered technical analyst.</p>
</div>
""", unsafe_allow_html=True)

left, right = st.columns([3, 1])
with left:
    repo_input = st.text_input("GitHub repository URL",
        value=st.session_state.repo_url,
        placeholder="https://github.com/owner/repository",
        label_visibility="visible")
with right:
    st.write("")
    st.write("")
    analyze_clicked = st.button("🔍 Analyze Repository", type="primary", use_container_width=True)

if analyze_clicked:
    try:
        owner, repo_name = parse_repo_url(repo_input)
        repository_url = f"https://github.com/{owner}/{repo_name}"
        with st.spinner("Running the three GitHub analysis tools…"):
            add_activity("Repository Info Tool: executing GitHub /repos/{owner}/{repo}")
            repo_data = json.loads(RepositoryInfoTool().run(repository_url=repository_url))
            add_activity("Repository Info Tool: completed successfully")
            add_activity("Language Analyzer Tool: executing GitHub /languages")
            language_data = json.loads(LanguageAnalyzerTool().run(repository_url=repository_url))
            add_activity("Language Analyzer Tool: completed successfully")
            add_activity("README Reader Tool: fetching and Base64-decoding README")
            readme_data = json.loads(READMEReaderTool().run(repository_url=repository_url))
            add_activity("README Reader Tool: completed successfully")
        st.session_state.repo = repo_data
        st.session_state.repo_url = f"https://github.com/{owner}/{repo_name}"
        st.session_state.languages = language_data
        st.session_state.readme = readme_data
        st.session_state.analysis = ""
        st.session_state.messages = []
        if st.session_state.gemini_key:
            try:
                with st.spinner("RepositoryAnalystAgent is preparing its technical overview…"):
                    answer = ask_repository_agent(
                        st.session_state.gemini_key, st.session_state.repo_url,
                        "Provide an executive technical overview: purpose, technologies, setup clues, and important limitations.",
                        st.session_state.activity
                    )
                st.session_state.analysis = answer
            except Exception as exc:
                st.warning(f"GitHub data loaded, but AI summary failed: {exc}")
        else:
            st.info("Repository data loaded. Add a Gemini API key in the sidebar to generate the AI overview.")
        if memory.enabled:
            memory.save_repository(st.session_state.user_key, st.session_state.repo_url, repo_data["name"])
        st.rerun()
    except (ValueError, GitHubAPIError, Exception) as exc:
        st.error(f"Could not analyze repository: {exc}")

repo = st.session_state.repo
if repo:
    st.markdown(f"### [{repo['name']}]({repo['html_url']})")
    st.write(repo["description"])
    
    # Repository metrics
    metrics = st.columns(4)

    values = [
        ("⭐ Stars", repo["stars"]),
        ("⑂ Forks", repo["forks"]),
        ("◉ Open issues", repo["open_issues"]),
        ("👤 Owner", repo["owner"]),
    ]

    for col, (label, value) in zip(metrics, values):
        with col:
            if isinstance(value, (int, float)):
                display_value = f"{value:,}"
            else:
                display_value = str(value)

            st.markdown(
                f'<div class="metric-card">'
                f'<div class="metric-label">{label}</div>'
                f'<div class="metric-value">{display_value}</div>'
                f'</div>',
                unsafe_allow_html=True
            )

    tab_overview, tab_languages, tab_readme, tab_chat = st.tabs(
        ["Overview", "Languages", "README & Docs", "Ask RepoPilot"]
    )
    with tab_overview:
        c1, c2 = st.columns([1.1, 1])
        with c1:
            st.markdown("#### Repository details")
            st.write(f"**Default branch:** `{repo['default_branch']}`")
            st.write(f"**License:** {repo['license']}")
            st.write(f"**Last updated:** {repo['updated_at'] or 'Not available'}")
            if repo["topics"]:
                st.write("**Topics:** " + ", ".join(f"`{x}`" for x in repo["topics"]))
        with c2:
            st.markdown("#### AI technical overview")
            if st.session_state.analysis:
                st.markdown(st.session_state.analysis)
            else:
                st.info("No AI overview yet. Add your Gemini key and analyze again.")
    with tab_languages:
        st.markdown("#### Programming language composition")
        percentages = st.session_state.languages["percentages"]
        if percentages:
            frame = pd.DataFrame({"Language": list(percentages.keys()),
                                  "Usage (%)": list(percentages.values())})
            chart_col, table_col = st.columns([1.3, 1])
            with chart_col:
                fig = px.pie(frame, names="Language", values="Usage (%)", hole=0.48)
                fig.update_layout(margin=dict(t=20,b=20,l=10,r=10), legend_title="")
                st.plotly_chart(fig, use_container_width=True)
            with table_col:
                st.dataframe(frame, hide_index=True, use_container_width=True)
            st.caption("GitHub reports language byte counts; percentages are calculated from those counts.")
        else:
            st.info("GitHub did not report language data for this repository.")
    with tab_readme:
        readme = st.session_state.readme
        st.markdown(f"#### {readme['path']}")
        if readme["html_url"]:
            st.link_button("Open README on GitHub", readme["html_url"])
        if st.session_state.analysis:
            st.markdown("**AI documentation overview is included in the Overview tab.**")
        with st.expander("View fetched README text"):
            st.markdown(readme["text"][:18000])
    with tab_chat:
        st.markdown("#### Ask technical follow-up questions")
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
        prompt = st.chat_input("Ask about architecture, setup, languages, dependencies…")
        if prompt:
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)
            if not st.session_state.gemini_key:
                response = "Please add your Gemini API key in the sidebar to enable the RepositoryAnalystAgent."
            else:
                context = (
                    f"Repository: {repo['name']}\nDescription: {repo['description']}\n"
                    f"Known metadata: stars={repo['stars']}, forks={repo['forks']}, issues={repo['open_issues']}.\n"
                    f"Language data: {st.session_state.languages['percentages']}.\n"
                    f"README excerpt:\n{st.session_state.readme['text'][:12000]}\n\n"
                    f"Conversation so far:\n" + "\n".join(
                        f"{m['role']}: {m['content']}" for m in st.session_state.messages[-8:]
                    )
                )
                try:
                    with st.spinner("RepositoryAnalystAgent is thinking…"):
                        response = ask_repository_agent(
                            st.session_state.gemini_key, st.session_state.repo_url,
                            context + "\n\nCurrent question: " + prompt,
                            st.session_state.activity
                        )
                except Exception as exc:
                    response = f"Agent request failed: {exc}"
            st.session_state.messages.append({"role": "assistant", "content": response})
            with st.chat_message("assistant"):
                st.markdown(response)
else:
    st.markdown("### Get started")
    st.markdown("Paste a public repository URL above and select **Analyze Repository**.")
    st.markdown("- Repository facts are fetched directly from GitHub's public REST API.")
    st.markdown("- Gemini powers the technical explanation and follow-up chat.")
    st.markdown("- MongoDB Atlas is optional; session memory works without it.")

with st.expander("⚙️ Agent Activity — real tool and agent events", expanded=bool(st.session_state.activity)):
    if st.session_state.activity:
        for event in reversed(st.session_state.activity[-30:]):
            st.markdown(f"- {event}")
    else:
        st.caption("Tool executions will appear here after repository analysis.")
