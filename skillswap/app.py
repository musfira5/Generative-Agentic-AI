import os
from datetime import datetime

import streamlit as st
import pandas as pd
from groq import Groq

# ------------------------------------------------------------
# SkillSwap - peer-to-peer skill exchange platform
# Run locally: streamlit run app.py
# ------------------------------------------------------------

st.set_page_config(
    page_title="SkillSwap | Exchange Skills, Grow Together",
    page_icon="🔁",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------- Styling -----------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');
    html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
    .stApp { background: linear-gradient(135deg, #f8f7ff 0%, #f5f7ff 55%, #fbfaff 100%); }
    [data-testid="stSidebar"] { background: #17152b; }
    [data-testid="stSidebar"] * { color: #f5f3ff !important; }
    .hero { padding: 2rem 2.2rem; border-radius: 24px; color: white;
            background: linear-gradient(115deg, #5b45c6, #8068e8 60%, #a18af5);
            box-shadow: 0 14px 35px rgba(91,69,198,.18); margin-bottom: 1.2rem; }
    .hero h1 { color: white; font-size: 2.45rem; margin: 0 0 .35rem 0; }
    .hero p { color: #f0edff; font-size: 1.05rem; margin: 0; }
    .eyebrow { text-transform: uppercase; letter-spacing: 2px; font-size: .72rem;
               font-weight: 800; opacity: .85; margin-bottom: .5rem; }
    .metric-card { background: white; padding: 1.1rem 1.2rem; border-radius: 17px;
                   border: 1px solid #ece9fb; box-shadow: 0 5px 18px rgba(38,30,82,.045); }
    .metric-label { color: #77738e; font-size: .85rem; }
    .metric-value { color: #292447; font-size: 1.8rem; font-weight: 800; }
    .person-card { background: white; border: 1px solid #ece9fb; border-radius: 18px;
                   padding: 1.1rem; margin-bottom: .7rem; }
    .tag { display: inline-block; background: #f0edff; color: #624dc4;
           border-radius: 20px; padding: .22rem .62rem; margin: .15rem .12rem;
           font-size: .78rem; font-weight: 600; }
    .muted { color: #77738e; }
    div.stButton > button { border-radius: 11px; font-weight: 700; }
    .small-note { color: #77738e; font-size: .82rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------- Demo data ---------------------
SAMPLE_USERS = [
    {
        "id": 1, "name": "Ayesha Khan", "location": "Lahore", "bio": "Creative designer who loves helping beginners build confidence.",
        "teach": ["Canva", "Graphic Design"], "learn": ["Excel", "Python"], "level": "Intermediate", "availability": "Evenings",
    },
    {
        "id": 2, "name": "Ali Ahmed", "location": "Gujranwala", "bio": "A spreadsheet enthusiast interested in creative tools and design.",
        "teach": ["Excel", "Google Sheets"], "learn": ["Canva", "Public Speaking"], "level": "Advanced", "availability": "Weekends",
    },
    {
        "id": 3, "name": "Sara Malik", "location": "Islamabad", "bio": "Python learner and beginner-friendly coding mentor.",
        "teach": ["Python", "Data Analysis"], "learn": ["UI/UX Design", "English"], "level": "Intermediate", "availability": "Afternoons",
    },
    {
        "id": 4, "name": "Hamza Noor", "location": "Karachi", "bio": "Enjoys building websites and sharing practical coding tips.",
        "teach": ["HTML", "CSS", "JavaScript"], "learn": ["Python", "Video Editing"], "level": "Advanced", "availability": "Evenings",
    },
    {
        "id": 5, "name": "Mariam Shah", "location": "Lahore", "bio": "Language learner who enjoys communication and presentation skills.",
        "teach": ["English", "Public Speaking"], "learn": ["Graphic Design", "Excel"], "level": "Intermediate", "availability": "Weekends",
    },
]

SKILL_OPTIONS = sorted(set([
    "Canva", "Graphic Design", "Excel", "Google Sheets", "Python", "Data Analysis",
    "UI/UX Design", "English", "Public Speaking", "HTML", "CSS", "JavaScript",
    "Video Editing", "SQL", "Digital Marketing", "Content Writing", "PowerPoint",
]))

if "users" not in st.session_state:
    st.session_state.users = [dict(u) for u in SAMPLE_USERS]
if "current_user_id" not in st.session_state:
    st.session_state.current_user_id = 1
if "requests" not in st.session_state:
    st.session_state.requests = [
        {"id": 1, "sender": 2, "receiver": 1, "offered": "Excel", "wanted": "Canva", "status": "Pending"}
    ]
if "sessions" not in st.session_state:
    st.session_state.sessions = []
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []


def get_user(user_id):
    return next((u for u in st.session_state.users if u["id"] == user_id), None)


def current_user():
    return get_user(st.session_state.current_user_id)


def clean_skills(values):
    return sorted(set(v.strip() for v in values if v and v.strip()))


def mutual_match_score(me, person):
    """Return complementary skills and a simple explainable match score."""
    i_can_teach = sorted(set(me["teach"]) & set(person["learn"]))
    they_can_teach = sorted(set(person["teach"]) & set(me["learn"]))
    if not i_can_teach or not they_can_teach:
        return 0, [], []
    # A simple score based on the number of complementary skill directions.
    score = min(100, 60 + 10 * (len(i_can_teach) + len(they_can_teach) - 2))
    return score, i_can_teach, they_can_teach


def get_groq_client(api_key):
    return Groq(api_key=api_key)


def ask_groq(prompt, system_prompt="You are SkillSwap's friendly learning assistant. Give practical, safe, beginner-friendly advice."):
    api_key = st.session_state.get("groq_api_key", "").strip()
    if not api_key:
        return None, "Add your Groq API key in the sidebar to use AI features."
    try:
        client = get_groq_client(api_key)
        response = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            temperature=0.6,
            max_completion_tokens=1200,
        )
        return response.choices[0].message.content, None
    except Exception as exc:
        return None, f"AI request failed: {exc}"


def metric_card(label, value, icon):
    st.markdown(
        f'<div class="metric-card"><div class="metric-label">{icon} &nbsp;{label}</div>'
        f'<div class="metric-value">{value}</div></div>',
        unsafe_allow_html=True,
    )


def skill_tags(skills):
    if not skills:
        return '<span class="small-note">Not added yet</span>'
    return " ".join(f'<span class="tag">{s}</span>' for s in skills)

# ---------------------------- Sidebar -----------------------
with st.sidebar:
    st.markdown("# 🔁 SkillSwap")
    st.caption("Exchange skills. Grow together.")
    st.markdown("---")
    user_names = {u["id"]: u["name"] for u in st.session_state.users}
    selected_id = st.selectbox(
        "Demo account", options=list(user_names.keys()),
        format_func=lambda x: user_names[x],
        index=list(user_names.keys()).index(st.session_state.current_user_id),
    )
    st.session_state.current_user_id = selected_id
    page = st.radio(
        "NAVIGATION",
        ["Dashboard", "My Profile", "Find Skill Partners", "AI Skill Assistant", "Exchange Requests", "Learning Sessions", "Community Impact"],
        label_visibility="visible",
    )
    st.markdown("---")
    st.markdown("**🤖 Groq AI connection**")
    key_input = st.text_input(
        "Groq API key", type="password", placeholder="gsk_...",
        help="Your key is used for this app session only. Do not paste it into GitHub.",
    )
    if key_input:
        st.session_state.groq_api_key = key_input
    elif "groq_api_key" not in st.session_state:
        st.session_state.groq_api_key = os.getenv("GROQ_API_KEY", "")
    st.caption("Model: openai/gpt-oss-20b")
    st.markdown("---")
    st.caption("Hackathon prototype • Demo data")

me = current_user()

# ---------------------------- Header ------------------------
st.markdown(
    f'<div class="hero"><div class="eyebrow">YOUR COMMUNITY LEARNING SPACE</div>'
    f'<h1>Learn together. Grow together. ✨</h1>'
    f'<p>Welcome back, {me["name"].split()[0]}! Share what you know and discover what you can learn.</p></div>',
    unsafe_allow_html=True,
)

# ---------------------------- Dashboard ---------------------
if page == "Dashboard":
    st.subheader("Your learning dashboard")
    my_requests = [r for r in st.session_state.requests if r["sender"] == me["id"] or r["receiver"] == me["id"]]
    completed = len([r for r in my_requests if r["status"] == "Completed"])
    matches = sum(1 for u in st.session_state.users if u["id"] != me["id"] and mutual_match_score(me, u)[0] > 0)
    c1, c2, c3, c4 = st.columns(4)
    with c1: metric_card("Skills teaching", len(me["teach"]), "🎓")
    with c2: metric_card("Skills learning", len(me["learn"]), "📚")
    with c3: metric_card("Mutual matches", matches, "🤝")
    with c4: metric_card("Completed exchanges", completed, "🏆")

    st.markdown("### Your skill snapshot")
    left, right = st.columns(2)
    with left:
        st.markdown("**I can teach**")
        st.markdown(skill_tags(me["teach"]), unsafe_allow_html=True)
    with right:
        st.markdown("**I want to learn**")
        st.markdown(skill_tags(me["learn"]), unsafe_allow_html=True)

    st.markdown("### Recommended learning partners")
    recommended = []
    for person in st.session_state.users:
        if person["id"] == me["id"]:
            continue
        score, teach, learn = mutual_match_score(me, person)
        if score:
            recommended.append((score, person, teach, learn))
    recommended.sort(key=lambda x: x[0], reverse=True)
    if recommended:
        cols = st.columns(min(3, len(recommended)))
        for idx, (score, person, teach, learn) in enumerate(recommended[:3]):
            with cols[idx]:
                st.markdown(f'<div class="person-card"><h4>👤 {person["name"]}</h4><p class="muted">📍 {person["location"]} · {person["level"]}</p><b>{score}% mutual match</b><p class="small-note">They can teach you: {", ".join(learn)}</p><p class="small-note">You can teach them: {", ".join(teach)}</p></div>', unsafe_allow_html=True)
                if st.button("View in Find Partners", key=f"dash_{person['id']}"):
                    st.session_state["jump_to_partners"] = True
                    st.rerun()
    else:
        st.info("Add complementary teaching and learning skills to discover mutual matches.")

    st.markdown("### Quick start")
    st.write("1. Complete your profile.  2. Add skills you can teach and want to learn.  3. Find a mutual match.  4. Send an exchange request.")

# ---------------------------- Profile -----------------------
elif page == "My Profile":
    st.subheader("Build your learning profile")
    st.write("Tell the community what you know and what you would like to learn.")
    with st.form("profile_form"):
        name = st.text_input("Full name", value=me["name"])
        location = st.text_input("City", value=me["location"])
        bio = st.text_area("Short introduction", value=me["bio"], max_chars=250)
        teach = st.multiselect("Skills I can teach", SKILL_OPTIONS, default=[s for s in me["teach"] if s in SKILL_OPTIONS])
        learn = st.multiselect("Skills I want to learn", SKILL_OPTIONS, default=[s for s in me["learn"] if s in SKILL_OPTIONS])
        level = st.selectbox("Your experience level", ["Beginner", "Intermediate", "Advanced"], index=["Beginner", "Intermediate", "Advanced"].index(me["level"]))
        availability = st.selectbox("Availability", ["Mornings", "Afternoons", "Evenings", "Weekends", "Flexible"], index=["Mornings", "Afternoons", "Evenings", "Weekends", "Flexible"].index(me["availability"]) if me["availability"] in ["Mornings", "Afternoons", "Evenings", "Weekends", "Flexible"] else 0)
        submitted = st.form_submit_button("💾 Save my profile", type="primary", use_container_width=True)
    if submitted:
        if not name.strip() or not location.strip():
            st.error("Please enter your name and city.")
        elif set(teach) & set(learn):
            st.warning("A skill cannot be in both lists. Please adjust your selections.")
        else:
            me.update({"name": name.strip(), "location": location.strip(), "bio": bio.strip(), "teach": clean_skills(teach), "learn": clean_skills(learn), "level": level, "availability": availability})
            st.success("Your profile has been updated!")
            st.rerun()
    st.markdown("---")
    st.markdown("**Profile preview**")
    st.markdown(f'<div class="person-card"><h3>👤 {me["name"]}</h3><p class="muted">📍 {me["location"]} · {me["level"]} · {me["availability"]}</p><p>{me["bio"]}</p><b>Teaching</b><br>{skill_tags(me["teach"])}<br><br><b>Learning</b><br>{skill_tags(me["learn"])}</div>', unsafe_allow_html=True)

# ---------------------------- Find partners ---------------
elif page == "Find Skill Partners":
    st.subheader("Find your next learning partner 🤝")
    st.write("A mutual match means you can teach them something they want, and they can teach you something you want.")
    search = st.text_input("🔎 Search by name, city, or skill", placeholder="Try Canva, Excel, Lahore...")
    min_score = st.slider("Minimum mutual match score", 0, 100, 0, 10)
    results = []
    for person in st.session_state.users:
        if person["id"] == me["id"]:
            continue
        score, i_teach, they_teach = mutual_match_score(me, person)
        searchable = " ".join([person["name"], person["location"], *person["teach"], *person["learn"]]).lower()
        if (not search or search.lower() in searchable) and score >= min_score:
            results.append((score, person, i_teach, they_teach))
    results.sort(key=lambda x: x[0], reverse=True)
    if not results:
        st.info("No mutual partners found with these filters. Try another skill or update your profile.")
    for score, person, i_teach, they_teach in results:
        with st.container(border=True):
            a, b = st.columns([3, 1])
            with a:
                st.markdown(f"### 👤 {person['name']}")
                st.caption(f"📍 {person['location']} · {person['level']} · Available: {person['availability']}")
                st.write(person["bio"])
                st.markdown("**They can teach you:** " + ", ".join(they_teach))
                st.markdown("**You can teach them:** " + ", ".join(i_teach))
            with b:
                st.metric("Match score", f"{score}%" if score else "Not mutual")
                if score:
                    already = any(r["sender"] == me["id"] and r["receiver"] == person["id"] and r["status"] in ["Pending", "Accepted"] for r in st.session_state.requests)
                    if already:
                        st.button("Request already sent", key=f"disabled_{person['id']}", disabled=True, use_container_width=True)
                    else:
                        if st.button("Send exchange request", key=f"send_{person['id']}", type="primary", use_container_width=True):
                            st.session_state.requests.append({"id": max([r["id"] for r in st.session_state.requests], default=0) + 1, "sender": me["id"], "receiver": person["id"], "offered": i_teach[0], "wanted": they_teach[0], "status": "Pending"})
                            st.success(f"Request sent to {person['name']}!")
                            st.rerun()
                else:
                    st.caption("Not a two-way match yet")

# ---------------------------- AI Assistant ------------------
elif page == "AI Skill Assistant":
    st.subheader("Your personal AI learning assistant ✨")
    st.write("Ask for a learning roadmap, skill suggestions, or practical exercises. Responses are generated by Groq GPT-OSS.")
    tab1, tab2, tab3 = st.tabs(["Learning roadmap", "Skill recommendations", "Ask AI"])
    with tab1:
        goal = st.text_input("What do you want to achieve?", placeholder="Example: Become a junior data analyst")
        current_level = st.selectbox("Current level", ["Beginner", "Intermediate", "Advanced"], key="roadmap_level")
        hours = st.slider("Study hours per week", 1, 30, 5)
        weeks = st.slider("Plan duration (weeks)", 2, 24, 8)
        if st.button("✨ Generate my roadmap", type="primary", key="make_roadmap"):
            if not goal.strip():
                st.warning("Please enter a learning goal first.")
            else:
                with st.spinner("Creating your personalized roadmap..."):
                    answer, error = ask_groq(f"Create a realistic {weeks}-week learning roadmap for this goal: {goal}. Level: {current_level}. Available time: {hours} hours per week. Give weekly milestones, practice tasks, and a final mini-project. Keep it practical and beginner-friendly.")
                if error: st.error(error)
                else: st.markdown(answer)
    with tab2:
        career = st.text_input("Career or interest area", placeholder="Example: Web development")
        existing = st.text_area("Skills I already have", value=", ".join(me["teach"]))
        if st.button("Suggest skills for me", type="primary"):
            if not career.strip():
                st.warning("Enter a career or interest area.")
            else:
                with st.spinner("Finding useful skills..."):
                    answer, error = ask_groq(f"The learner is interested in {career}. Their current skills are: {existing}. Suggest 5 relevant next skills in priority order. Explain briefly why each matters and give one small project idea.")
                if error: st.error(error)
                else: st.markdown(answer)
    with tab3:
        question = st.text_area("Ask your learning question", placeholder="How can I start learning Excel for data analysis?")
        if st.button("Ask SkillSwap AI", type="primary"):
            if not question.strip():
                st.warning("Write a question first.")
            else:
                with st.spinner("Thinking..."):
                    answer, error = ask_groq(f"User profile: teaches {me['teach']}; wants to learn {me['learn']}; level {me['level']}. Question: {question}")
                if error: st.error(error)
                else: st.markdown(answer)

# ---------------------------- Requests ----------------------
elif page == "Exchange Requests":
    st.subheader("Manage exchange requests")
    received = [r for r in st.session_state.requests if r["receiver"] == me["id"]]
    sent = [r for r in st.session_state.requests if r["sender"] == me["id"]]
    incoming_tab, outgoing_tab = st.tabs([f"Received ({len(received)})", f"Sent ({len(sent)})"])
    with incoming_tab:
        if not received: st.info("You have no received requests yet.")
        for req in received:
            sender = get_user(req["sender"])
            with st.container(border=True):
                st.markdown(f"**{sender['name']}** wants to exchange skills with you.")
                st.write(f"They offer: **{req['offered']}** · They want: **{req['wanted']}**")
                st.caption(f"Status: {req['status']}")
                if req["status"] == "Pending":
                    x, y = st.columns(2)
                    with x:
                        if st.button("Accept", key=f"accept_{req['id']}", type="primary", use_container_width=True):
                            req["status"] = "Accepted"
                            st.success("Request accepted!")
                            st.rerun()
                    with y:
                        if st.button("Reject", key=f"reject_{req['id']}", use_container_width=True):
                            req["status"] = "Rejected"
                            st.rerun()
    with outgoing_tab:
        if not sent: st.info("You have not sent any requests yet.")
        for req in sent:
            receiver = get_user(req["receiver"])
            with st.container(border=True):
                st.markdown(f"**Request to {receiver['name']}**")
                st.write(f"You offer: **{req['offered']}** · You want: **{req['wanted']}**")
                st.caption(f"Status: {req['status']}")
                if req["status"] == "Pending":
                    if st.button("Cancel request", key=f"cancel_{req['id']}"):
                        req["status"] = "Cancelled"
                        st.rerun()
                elif req["status"] == "Accepted":
                    if st.button("Mark exchange completed", key=f"complete_{req['id']}", type="primary"):
                        req["status"] = "Completed"
                        st.session_state.sessions.append({"request_id": req["id"], "partner": receiver["name"], "topic": f"{req['offered']} ↔ {req['wanted']}", "status": "Completed", "date": datetime.now().strftime("%d %b %Y")})
                        st.success("Exchange marked as completed!")
                        st.rerun()

# ---------------------------- Sessions ----------------------
elif page == "Learning Sessions":
    st.subheader("Learning sessions 📅")
    st.write("Accepted exchanges can be planned and tracked here. This prototype stores session details during your app session.")
    accepted = [r for r in st.session_state.requests if r["status"] == "Accepted" and me["id"] in [r["sender"], r["receiver"]]]
    if accepted:
        with st.form("session_form"):
            request_choice = st.selectbox("Accepted exchange", accepted, format_func=lambda r: f"Request #{r['id']} — {get_user(r['sender'])['name']} / {get_user(r['receiver'])['name']}")
            session_date = st.date_input("Proposed date")
            session_time = st.time_input("Proposed time")
            learning_goal = st.text_input("Session learning goal", placeholder="Example: Create a simple Excel dashboard")
            save_session = st.form_submit_button("Save session plan", type="primary")
        if save_session:
            if not learning_goal.strip(): st.error("Please add a learning goal.")
            else:
                st.session_state.sessions.append({"request_id": request_choice["id"], "partner": get_user(request_choice["receiver"] if request_choice["sender"] == me["id"] else request_choice["sender"])["name"], "topic": learning_goal, "status": "Scheduled", "date": f"{session_date} at {session_time}"})
                st.success("Your session plan has been saved!")
                st.rerun()
    else:
        st.info("You need an accepted exchange request before scheduling a session.")
    st.markdown("### Your sessions")
    mine = [s for s in st.session_state.sessions if any(r["id"] == s["request_id"] and me["id"] in [r["sender"], r["receiver"]] for r in st.session_state.requests)]
    if mine:
        st.dataframe(pd.DataFrame(mine), use_container_width=True, hide_index=True)
    else:
        st.caption("No sessions planned yet.")

# ---------------------------- Community ---------------------
elif page == "Community Impact":
    st.subheader("Our community, growing together 🌱")
    all_completed = [r for r in st.session_state.requests if r["status"] == "Completed"]
    c1, c2, c3 = st.columns(3)
    with c1: metric_card("Community members", len(st.session_state.users), "👥")
    with c2: metric_card("Skills shared", sum(len(u["teach"]) for u in st.session_state.users), "💡")
    with c3: metric_card("Completed exchanges", len(all_completed), "🏆")
    st.markdown("### Popular teaching skills")
    counts = {}
    for user in st.session_state.users:
        for skill in user["teach"]:
            counts[skill] = counts.get(skill, 0) + 1
    if counts:
        chart_df = pd.DataFrame({"Skill": list(counts.keys()), "Members": list(counts.values())}).sort_values("Members", ascending=False)
        st.bar_chart(chart_df.set_index("Skill"))
    st.markdown("### Community members")
    community_df = pd.DataFrame([{"Name": u["name"], "City": u["location"], "Teaching skills": ", ".join(u["teach"]), "Learning skills": ", ".join(u["learn"])} for u in st.session_state.users])
    st.dataframe(community_df, use_container_width=True, hide_index=True)
    st.caption("All people and activity shown are sample/demo data. They do not represent verified real-world exchanges.")

# ---------------------------- Footer ------------------------
st.markdown("---")
st.markdown('<p class="small-note" style="text-align:center">SkillSwap · Exchange Skills. Grow Together. · Hackathon MVP prototype</p>', unsafe_allow_html=True)
