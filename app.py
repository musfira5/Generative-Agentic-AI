import time

import streamlit as st

from agent import search_web, write_report

st.set_page_config(page_title="Research Desk", page_icon="🔎", layout="centered")
st.markdown("""<style>
.hero{background:linear-gradient(135deg,#123c45,#1f6f6b);color:#fff;
padding:2.2rem;border-radius:18px 18px 4px 18px;margin-bottom:1.5rem}
.hero h1{color:#fff;font-family:Georgia,serif;font-size:2.4rem;padding:0 0 .4rem}
.hero p{margin:0;color:#e4f2ee}
</style>
<div class="hero"><h1>Research Desk</h1>
<p>Type a topic. Get a clear report with sources you can check.</p></div>""",
            unsafe_allow_html=True)

with st.sidebar:
    st.header("Settings")
    style = st.radio("Report style", ["Simple and short", "Detailed", "Academic"])
    count = st.slider("Sources to read", 4, 12, 8)
    own_key = st.text_input("Your Gemini API key (optional)", type="password",
                            help="Use your own free quota from Google AI Studio.")

try:
    shared_key = st.secrets.get("GEMINI_API_KEY", "")
except FileNotFoundError:
    shared_key = ""


@st.cache_data(ttl=6 * 3600, max_entries=100, show_spinner=False)
def research(topic, style, count, _api_key):
    """Repeated topics are served from cache, which saves free quota."""
    sources = search_web(topic, count)
    if not sources:
        raise RuntimeError("No search results. Try different words.")
    report, model = write_report(topic, sources, style, _api_key)
    return report, model, sources


with st.form("research"):
    topic = st.text_input("Research topic", max_chars=200,
                          placeholder="e.g. How is AI changing farming in Pakistan?")
    go = st.form_submit_button("Write report", type="primary",
                               use_container_width=True)

if go:
    key = own_key or shared_key
    wait = 30 - (time.time() - st.session_state.get("last", 0))
    if not topic.strip():
        st.warning("Enter a topic first.")
    elif not key:
        st.error("Add a Gemini API key in the sidebar.")
    elif wait > 0 and not own_key:
        st.info(f"Please wait {int(wait) + 1} seconds before the next report.")
    else:
        st.session_state["last"] = time.time()
        try:
            with st.spinner("Searching and writing. This can take a minute."):
                st.session_state["result"] = research(topic.strip(), style, count, key)
        except RuntimeError as error:
            st.error(str(error))
        except Exception as error:
            print(error)  # visible in Streamlit logs only
            st.error("Could not finish the report. Check your API key and try again.")

if "result" in st.session_state:
    report, model, sources = st.session_state["result"]
    links = "\n".join(f"{i}. [{s['title']}]({s['href']})"
                      for i, s in enumerate(sources, 1))
    tab_report, tab_sources = st.tabs(["Report", "Sources"])
    with tab_report:
        st.caption(f"Written by {model}. AI can make mistakes, so check the sources.")
        st.markdown(report)
        st.download_button("Download report", f"{report}\n\n## Sources\n{links}",
                           "report.md", "text/markdown")
    with tab_sources:
        st.markdown(links)
else:
    st.caption("Your report will appear here.")
