
import streamlit as st
import json
import os
from datetime import date
from groq import Groq

# ==========================================
# 1. PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="AI Roadmap Generator",
    page_icon="🎓",
    layout="wide"
)

MODEL = "openai/gpt-oss-20b"

st.title("🎓 AI Personalized Roadmap Generator")
st.write(
    "Generate a personalized learning roadmap based on "
    "your goals, skills, and available study time."
)

# ==========================================
# 2. GET GROQ API KEY
# ==========================================

def get_api_key():

    try:
        key = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        key = ""

    return key or os.getenv("GROQ_API_KEY", "")


# ==========================================
# 3. GENERATE ROADMAP USING GROQ
# ==========================================

def generate_roadmap(goal, level, hours, duration):

    api_key = get_api_key()

    if not api_key:
        raise ValueError(
            "Groq API key not found. Add GROQ_API_KEY "
            "in Streamlit Secrets."
        )

    client = Groq(api_key=api_key)

    prompt = f"""
You are an expert learning roadmap generator.

Create a personalized learning roadmap using:

Learning Goal: {goal}
Skill Level: {level}
Daily Study Hours: {hours}
Duration: {duration} months

Return ONLY valid JSON. Do not use Markdown code blocks.

Follow this exact structure:

{{
    "title": "Roadmap title",
    "overview": "Short roadmap overview",
    "months": [
        {{
            "month": 1,
            "title": "Month title",
            "objective": "Monthly learning objective",
            "weeks": [
                {{
                    "week": 1,
                    "focus": "Weekly learning focus",
                    "daily_tasks": [
                        "Day 1 task",
                        "Day 2 task",
                        "Day 3 task",
                        "Day 4 task",
                        "Day 5 task",
                        "Day 6 task",
                        "Day 7 task"
                    ]
                }}
            ]
        }}
    ],
    "resources": [
        {{
            "name": "Resource name",
            "url": "Official resource URL",
            "description": "Why this resource is useful"
        }}
    ],
    "projects": [
        {{
            "name": "Project name",
            "description": "Project explanation"
        }}
    ],
    "final_milestone": "Final achievement"
}}

IMPORTANT RULES:

1. Generate exactly {duration} months.
2. Generate exactly 4 weeks per month.
3. Generate exactly 7 daily tasks per week.
4. Tasks must be realistic for someone studying
   {hours} hours daily.
5. Start from the selected skill level.
6. Include theory, practice and projects.
7. Give practical tasks, not vague instructions.
8. Include useful learning resources.
9. Only provide URLs you are confident are real
   official resource URLs. Never invent URLs.
10. Make the final milestone measurable.
11. Keep the roadmap organized and achievable.
"""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a professional learning planner. "
                    "Return valid JSON only."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        response_format={"type": "json_object"},
        temperature=0.4,
        max_completion_tokens=8000
    )

    result = response.choices[0].message.content

    return json.loads(result)


# ==========================================
# 4. USER INPUT SECTION
# ==========================================

st.header("📝 Create Your Learning Plan")

with st.form("roadmap_form"):

    goal = st.text_input(
        "What do you want to learn?",
        placeholder="Example: Data Analyst"
    )

    level = st.selectbox(
        "Select your current skill level",
        ["Beginner", "Intermediate"]
    )

    col1, col2 = st.columns(2)

    with col1:

        hours = st.slider(
            "Daily study hours",
            min_value=1,
            max_value=8,
            value=2
        )

    with col2:

        duration = st.selectbox(
            "Select roadmap duration",
            [1, 2, 3, 4, 5, 6, 9, 12],
            index=2,
            format_func=lambda x: f"{x} Months"
        )

    submitted = st.form_submit_button(
        "✨ Generate My Roadmap",
        use_container_width=True
    )


# ==========================================
# 5. GENERATE AND SAVE ROADMAP
# ==========================================

if submitted:

    if not goal.strip():

        st.warning("Please enter your learning goal.")

    else:

        try:

            with st.spinner(
                "🤖 AI is creating your personalized roadmap..."
            ):

                roadmap = generate_roadmap(
                    goal,
                    level,
                    hours,
                    duration
                )

            st.session_state.roadmap = roadmap

            st.session_state.roadmap_details = {
                "goal": goal,
                "level": level,
                "hours": hours,
                "duration": duration
            }

            st.session_state.completed_tasks = []

            st.success("Your roadmap has been generated!")

        except json.JSONDecodeError:

            st.error(
                "The AI returned an invalid response. "
                "Please try generating again."
            )

        except Exception as e:

            st.error(f"Error: {e}")


# ==========================================
# 6. DISPLAY GENERATED ROADMAP
# ==========================================

if "roadmap" in st.session_state:

    roadmap = st.session_state.roadmap
    details = st.session_state.roadmap_details

    st.divider()

    st.header("🗺️ " + roadmap.get("title", "Your Roadmap"))

    st.write(roadmap.get("overview", ""))

    st.markdown("### Your Learning Details")

    col1, col2, col3 = st.columns(3)

    col1.metric("Learning Goal", details["goal"])
    col2.metric("Daily Hours", f'{details["hours"]} hours')
    col3.metric("Duration", f'{details["duration"]} months')

    # ======================================
    # 7. PROGRESS TRACKING
    # ======================================

    st.divider()
    st.header("📊 Your Learning Progress")

    completed = st.session_state.completed_tasks

    all_tasks = []

    for month in roadmap.get("months", []):

        for week in month.get("weeks", []):

            for task_index, task in enumerate(
                week.get("daily_tasks", [])
            ):

                task_id = (
                    f'{month.get("month")}_'
                    f'{week.get("week")}_'
                    f'{task_index}'
                )

                all_tasks.append(task_id)

    total_tasks = len(all_tasks)

    completed_count = sum(
        1 for task_id in all_tasks
        if task_id in completed
    )

    progress = (
        completed_count / total_tasks
        if total_tasks > 0 else 0
    )

    st.progress(progress)

    st.write(
        f"**{completed_count} / {total_tasks} tasks completed**"
    )

    # ======================================
    # 8. MONTHLY AND WEEKLY ROADMAP
    # ======================================

    st.divider()
    st.header("📅 Monthly Learning Roadmap")

    for month in roadmap.get("months", []):

        month_number = month.get("month", "?")

        with st.expander(
            f"Month {month_number}: {month.get('title', '')}",
            expanded=False
        ):

            st.markdown("**Monthly Objective:**")

            st.write(month.get("objective", ""))

            for week in month.get("weeks", []):

                week_number = week.get("week", "?")

                st.markdown(
                    f"### Week {week_number}: "
                    f"{week.get('focus', '')}"
                )

                daily_tasks = week.get("daily_tasks", [])

                for task_index, task in enumerate(daily_tasks):

                    task_id = (
                        f'{month_number}_'
                        f'{week_number}_'
                        f'{task_index}'
                    )

                    checked = st.checkbox(
                        f"Day {task_index + 1}: {task}",
                        value=task_id in completed,
                        key=f"task_{task_id}"
                    )

                    if checked:

                        if task_id not in completed:
                            completed.append(task_id)

                    else:

                        if task_id in completed:
                            completed.remove(task_id)

    # ======================================
    # 9. LEARNING RESOURCES
    # ======================================

    st.divider()
    st.header("📚 Learning Resources")

    resources = roadmap.get("resources", [])

    if resources:

        for resource in resources:

            st.markdown(
                f"**{resource.get('name', 'Resource')}**"
            )

            st.write(resource.get("description", ""))

            url = resource.get("url", "")

            if url.startswith(("https://", "http://")):
                st.markdown(f"[Visit Resource]({url})")

    else:

        st.info("No resources were generated.")

    st.caption(
        "Check resource links before relying on them."
    )

    # ======================================
    # 10. PRACTICAL PROJECTS
    # ======================================

    st.divider()
    st.header("💻 Practical Projects")

    projects = roadmap.get("projects", [])

    for project in projects:

        with st.expander(project.get("name", "Project")):

            st.write(project.get("description", ""))

    # ======================================
    # 11. FINAL MILESTONE
    # ======================================

    st.divider()
    st.header("🏆 Final Milestone")

    st.success(
        roadmap.get(
            "final_milestone",
            "Complete your learning roadmap."
        )
    )

    # ======================================
    # 12. DOWNLOAD ROADMAP
    # ======================================

    st.divider()
    st.header("⬇️ Download Your Roadmap")

    export_data = {
        "created_on": str(date.today()),
        "user_details": details,
        "roadmap": roadmap,
        "completed_tasks": completed
    }

    st.download_button(
        label="Download Roadmap (JSON)",
        data=json.dumps(
            export_data,
            indent=4,
            ensure_ascii=False
        ),
        file_name="my_learning_roadmap.json",
        mime="application/json",
        use_container_width=True
    )

else:

    st.info(
        "Enter your learning details above "
        "and click Generate My Roadmap."
    )


# ==========================================
# 13. FOOTER
# ==========================================

st.divider()

st.caption(
    "AI Personalized Roadmap Generator | "
    "Built with Python, Streamlit and Groq API"
)
