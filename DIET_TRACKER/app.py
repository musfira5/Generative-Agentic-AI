"""
Diet & Fitness Tracker - single-file Streamlit app.
Run:  streamlit run app.py
Needs a free Groq API key (https://console.groq.com) in st.secrets["GROQ_API_KEY"] or a .env file.
"""
import json
import os
import re
import sqlite3
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Diet & Fitness Tracker", page_icon="🥗", layout="wide")


# ======================================================================
# DATABASE (SQLite, stored next to app.py in data/tracker.db)
# ======================================================================
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "tracker.db")

# Whitelist of tables/columns (protects the f-string SQL below)
COLUMNS = {
    "food": ["date", "meal", "food", "quantity", "calories", "protein", "carbs", "fat"],
    "exercise": ["date", "activity", "duration_min", "calories_burned"],
    "water": ["date", "ml"],
    "weight": ["date", "weight_kg"],
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT, age INTEGER, gender TEXT, height_cm REAL, weight_kg REAL,
    activity TEXT, goal TEXT, water_goal_ml INTEGER
);
CREATE TABLE IF NOT EXISTS food (
    id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, meal TEXT, food TEXT,
    quantity TEXT, calories REAL, protein REAL, carbs REAL, fat REAL
);
CREATE TABLE IF NOT EXISTS exercise (
    id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, activity TEXT,
    duration_min REAL, calories_burned REAL
);
CREATE TABLE IF NOT EXISTS water (
    id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, ml REAL
);
CREATE TABLE IF NOT EXISTS weight (
    id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, weight_kg REAL
);
"""


def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)


# ---------- Profile ----------
def load_profile():
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
    return dict(row) if row else None


def save_profile(p: dict):
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO profile (id, name, age, gender, height_cm, weight_kg, activity, goal, water_goal_ml)
               VALUES (1, :name, :age, :gender, :height_cm, :weight_kg, :activity, :goal, :water_goal_ml)
               ON CONFLICT(id) DO UPDATE SET name=:name, age=:age, gender=:gender,
               height_cm=:height_cm, weight_kg=:weight_kg, activity=:activity,
               goal=:goal, water_goal_ml=:water_goal_ml""",
            p,
        )


# ---------- Generic CRUD ----------
def add_row(table: str, data: dict):
    cols = COLUMNS[table]
    vals = [data[c] for c in cols]
    with get_conn() as conn:
        conn.execute(
            f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", vals
        )


def update_row(table: str, row_id: int, data: dict):
    cols = COLUMNS[table]
    sets = ",".join(f"{c}=?" for c in cols)
    with get_conn() as conn:
        conn.execute(f"UPDATE {table} SET {sets} WHERE id=?", [data[c] for c in cols] + [row_id])


def delete_rows(table: str, ids):
    if not ids:
        return
    with get_conn() as conn:
        conn.executemany(f"DELETE FROM {table} WHERE id=?", [(int(i),) for i in ids])


def fetch_df(table: str, start=None, end=None) -> pd.DataFrame:
    q, params = f"SELECT * FROM {table}", []
    conds = []
    if start:
        conds.append("date >= ?"); params.append(str(start))
    if end:
        conds.append("date <= ?"); params.append(str(end))
    if conds:
        q += " WHERE " + " AND ".join(conds)
    q += " ORDER BY date DESC, id DESC"
    with get_conn() as conn:
        return pd.read_sql_query(q, conn, params=params)


def upsert_weight(day, kg: float):
    """One weight entry per day."""
    with get_conn() as conn:
        conn.execute("DELETE FROM weight WHERE date=?", (str(day),))
    add_row("weight", {"date": str(day), "weight_kg": kg})


# ======================================================================
# HEALTH CALCULATIONS (BMI, BMR, TDEE, calorie target, MET)
# ======================================================================
ACTIVITY_LEVELS = {
    "Sedentary (little/no exercise)": 1.2,
    "Lightly active (1-3 days/week)": 1.375,
    "Moderately active (3-5 days/week)": 1.55,
    "Very active (6-7 days/week)": 1.725,
    "Extra active (physical job + training)": 1.9,
}

GOALS = ["Lose weight", "Maintain weight", "Gain weight"]

# MET values (Compendium of Physical Activities, approximate)
MET_VALUES = {
    "Walking (moderate)": 3.5,
    "Brisk walking": 4.3,
    "Running (8 km/h)": 8.3,
    "Running (10 km/h)": 10.0,
    "Cycling (leisure)": 6.8,
    "Cycling (fast)": 10.0,
    "Swimming": 6.0,
    "Yoga": 2.5,
    "Weight training": 5.0,
    "HIIT": 8.0,
    "Football / Soccer": 7.0,
    "Cricket": 4.8,
    "Badminton": 5.5,
    "Dancing": 4.8,
    "Skipping rope": 11.0,
    "Housework": 3.3,
}


def bmi(weight_kg: float, height_cm: float) -> float:
    m = height_cm / 100
    return round(weight_kg / (m * m), 1) if m > 0 else 0.0


def bmi_category(value: float):
    """Returns (label, hex colour)."""
    if value < 18.5:
        return "Underweight", "#3498db"
    if value < 25:
        return "Normal", "#2ecc71"
    if value < 30:
        return "Overweight", "#f39c12"
    return "Obese", "#e74c3c"


def bmr(weight_kg, height_cm, age, gender) -> float:
    base = 10 * weight_kg + 6.25 * height_cm - 5 * age
    return round(base + (5 if gender == "Male" else -161))


def tdee(bmr_value: float, activity: str) -> float:
    return round(bmr_value * ACTIVITY_LEVELS[activity])


def calorie_target(tdee_value: float, goal: str, gender: str) -> int:
    """Safe target: max ~20% deficit, modest surplus, never below a sensible floor."""
    if goal == "Lose weight":
        target = tdee_value - min(500, tdee_value * 0.20)
    elif goal == "Gain weight":
        target = tdee_value + 300
    else:
        target = tdee_value
    floor = 1500 if gender == "Male" else 1200
    return int(round(max(target, floor)))


def calories_burned(met: float, weight_kg: float, minutes: float) -> float:
    return round(met * weight_kg * (minutes / 60), 0)


# ======================================================================
# AI HELPERS (Groq)
# ======================================================================
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ---- Model config: change models in ONE place ----
# openai/gpt-oss-* are OpenAI's open-weight "ChatGPT-style" models hosted free on Groq.
MODELS = [
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "llama-3.1-8b-instant",
    "llama-3.3-70b-versatile",
]
DEFAULT_MODEL = MODELS[0]


def _extra(model: str) -> dict:
    """gpt-oss models always reason; 'low' effort keeps replies fast and saves free-tier tokens."""
    return {"reasoning_effort": "low"} if model.startswith("openai/gpt-oss") else {}


def get_api_key():
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return os.getenv("GROQ_API_KEY")


def _client():
    key = get_api_key()
    if not key:
        raise RuntimeError("No GROQ_API_KEY found. Add it to .streamlit/secrets.toml or a .env file.")
    from groq import Groq
    return Groq(api_key=key)


def _friendly_error(e: Exception) -> str:
    msg = str(e).lower()
    if "rate" in msg or "429" in msg:
        return "Groq rate limit reached (free tier). Please wait a minute and try again."
    if "401" in msg or "api key" in msg or "invalid" in msg:
        return "Your Groq API key looks invalid. Check your secrets / .env file."
    if "model" in msg and ("not found" in msg or "decommission" in msg):
        return "That model is unavailable. Pick another model in the sidebar (see console.groq.com/docs/models)."
    return f"AI request failed: {e}"


def _parse_json(text: str) -> dict:
    """Parse JSON even if the model wrapped it in markdown fences."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


FOOD_SYSTEM = (
    "You are a nutrition estimator. Given a meal description, return ONLY a JSON object: "
    '{"items":[{"food":str,"quantity":str,"calories":number,"protein_g":number,'
    '"carbs_g":number,"fat_g":number}]}. One item per distinct food. Use realistic average '
    "portion values. No commentary, no markdown."
)


def lookup_food(description: str, model: str = DEFAULT_MODEL):
    """Returns (items, error). items is a list of dicts; error is a string or None."""
    try:
        resp = _client().chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": FOOD_SYSTEM},
                {"role": "user", "content": description},
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
            **_extra(model),
        )
        data = _parse_json(resp.choices[0].message.content)
        items = []
        for it in data.get("items", []):
            items.append({
                "food": str(it.get("food", "Unknown")),
                "quantity": str(it.get("quantity", "1 serving")),
                "calories": float(it.get("calories", 0)),
                "protein": float(it.get("protein_g", 0)),
                "carbs": float(it.get("carbs_g", 0)),
                "fat": float(it.get("fat_g", 0)),
            })
        if not items:
            return [], "The AI returned no food items. Try describing the meal differently."
        return items, None
    except (json.JSONDecodeError, ValueError, TypeError):
        return [], "The AI returned a response I couldn't read. Please try again."
    except Exception as e:
        return [], _friendly_error(e)


def coach_reply(history: list, context: str, model: str = DEFAULT_MODEL):
    """history: list of {"role","content"}. Returns (reply, error)."""
    system = (
        "You are a friendly, practical diet and fitness coach. Keep answers concise and actionable. "
        "Use the user's data below. Do not give medical diagnoses; suggest seeing a doctor or "
        "dietitian for medical concerns. Never recommend extreme dieting.\n\n" + context
    )
    try:
        resp = _client().chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}] + history[-10:],
            temperature=0.6,
            **_extra(model),
        )
        return resp.choices[0].message.content, None
    except Exception as e:
        return "", _friendly_error(e)


# ======================================================================
# CHARTS (Plotly)
# ======================================================================
_LAYOUT = dict(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
               margin=dict(l=10, r=10, t=40, b=10))


def bmi_gauge(value: float):
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=value, title={"text": "BMI"},
        gauge={
            "axis": {"range": [10, 40]},
            "bar": {"color": "#34495e"},
            "steps": [
                {"range": [10, 18.5], "color": "#3498db"},
                {"range": [18.5, 25], "color": "#2ecc71"},
                {"range": [25, 30], "color": "#f39c12"},
                {"range": [30, 40], "color": "#e74c3c"},
            ],
        },
    ))
    fig.update_layout(height=250, **_LAYOUT)
    return fig


def macro_pie(protein_g, carbs_g, fat_g):
    fig = px.pie(
        names=["Protein", "Carbs", "Fat"],
        values=[protein_g * 4, carbs_g * 4, fat_g * 9],
        hole=0.45, title="Macros (by calories)",
        color_discrete_sequence=["#e74c3c", "#f1c40f", "#3498db"],
    )
    fig.update_layout(height=320, **_LAYOUT)
    return fig


def weekly_bar(df, target: float):
    """df columns: date, calories"""
    fig = px.bar(df, x="date", y="calories", title="Last 7 days: calories eaten")
    fig.add_hline(y=target, line_dash="dash", line_color="#2ecc71",
                  annotation_text="Target")
    fig.update_layout(height=320, **_LAYOUT)
    return fig


def weight_line(df):
    """df columns: date, weight_kg"""
    fig = px.line(df, x="date", y="weight_kg", markers=True, title="Weight trend (kg)")
    fig.update_layout(height=320, **_LAYOUT)
    return fig


# ======================================================================
# APP UI
# ======================================================================
init_db()

today = date.today()
MEALS = ["Breakfast", "Lunch", "Dinner", "Snack"]

# ---------------------------------------------------------------- Sidebar
st.sidebar.title("🥗 Your Profile")
saved = load_profile() or {
    "name": "", "age": 25, "gender": "Male", "height_cm": 170.0, "weight_kg": 70.0,
    "activity": list(ACTIVITY_LEVELS)[1], "goal": GOALS[1], "water_goal_ml": 2500,
}

with st.sidebar.form("profile"):
    name = st.text_input("Name", saved["name"] or "")
    age = st.number_input("Age", 10, 100, int(saved["age"]))
    gender = st.selectbox("Gender", ["Male", "Female"], index=["Male", "Female"].index(saved["gender"]))
    height = st.number_input("Height (cm)", 100.0, 250.0, float(saved["height_cm"]), step=0.5)
    weight = st.number_input("Weight (kg)", 25.0, 300.0, float(saved["weight_kg"]), step=0.1)
    activity = st.selectbox("Activity level", list(ACTIVITY_LEVELS),
                            index=list(ACTIVITY_LEVELS).index(saved["activity"]))
    goal = st.selectbox("Goal", GOALS, index=GOALS.index(saved["goal"]))
    water_goal = st.number_input("Daily water goal (ml)", 500, 6000, int(saved["water_goal_ml"]), step=250)
    if st.form_submit_button("Save profile"):
        save_profile({"name": name, "age": age, "gender": gender, "height_cm": height,
                         "weight_kg": weight, "activity": activity, "goal": goal,
                         "water_goal_ml": water_goal})
        upsert_weight(today, weight)
        st.success("Profile saved!")
        st.rerun()

st.sidebar.divider()
st.session_state.setdefault("model", DEFAULT_MODEL)
st.session_state["model"] = st.sidebar.selectbox(
    "AI model (Groq)", MODELS, index=MODELS.index(st.session_state["model"]))
if not get_api_key():
    st.sidebar.warning("No GROQ_API_KEY found. AI features are disabled until you add one.")

# Use saved profile values for calculations (falls back to defaults on first run)
p = load_profile() or saved
bmi_val = bmi(p["weight_kg"], p["height_cm"])
bmi_label, bmi_color = bmi_category(bmi_val)
bmr_val = bmr(p["weight_kg"], p["height_cm"], p["age"], p["gender"])
tdee_val = tdee(bmr_val, p["activity"])
target = calorie_target(tdee_val, p["goal"], p["gender"])

# ---------------------------------------------------------------- Data for today
food_today = fetch_df("food", today, today)
ex_today = fetch_df("exercise", today, today)
water_today = fetch_df("water", today, today)

eaten = float(food_today["calories"].sum()) if not food_today.empty else 0.0
burned = float(ex_today["calories_burned"].sum()) if not ex_today.empty else 0.0
water_ml = float(water_today["ml"].sum()) if not water_today.empty else 0.0
protein = float(food_today["protein"].sum()) if not food_today.empty else 0.0
carbs = float(food_today["carbs"].sum()) if not food_today.empty else 0.0
fat = float(food_today["fat"].sum()) if not food_today.empty else 0.0


def logging_streak() -> int:
    """Consecutive days with at least one food entry (today may still be empty)."""
    df = fetch_df("food")
    if df.empty:
        return 0
    days = set(df["date"])
    d = today if str(today) in days else today - timedelta(days=1)
    n = 0
    while str(d) in days:
        n += 1
        d -= timedelta(days=1)
    return n


def editable_table(table: str, df: pd.DataFrame, config: dict, key: str):
    """Show an editable table with a Delete checkbox and a Save button."""
    if df.empty:
        st.info("Nothing logged yet.")
        return
    view = df.copy()
    view["date"] = pd.to_datetime(view["date"]).dt.date
    view["Delete"] = False
    edited = st.data_editor(view, hide_index=True, disabled=["id"], key=key,
                            column_config=config)
    if st.button("💾 Save changes", key=key + "_save"):
        cols = COLUMNS[table]
        to_delete = edited.loc[edited["Delete"], "id"].tolist()
        delete_rows(table, to_delete)
        for _, row in edited[~edited["Delete"]].iterrows():
            data = {c: (str(row[c]) if c == "date" else row[c]) for c in cols}
            data = {k: (None if pd.isna(v) else v) for k, v in data.items()}
            update_row(table, int(row["id"]), data)
        st.success("Saved.")
        st.rerun()


tab_dash, tab_food, tab_ex, tab_prog, tab_coach = st.tabs(
    ["📊 Dashboard", "🍽️ Food Log", "🏃 Exercise & Water", "📈 Progress", "🤖 AI Coach"])

# ---------------------------------------------------------------- Dashboard
with tab_dash:
    st.header(f"Hello{', ' + p['name'] if p['name'] else ''}! 👋")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Eaten", f"{eaten:.0f} kcal")
    c2.metric("Burned", f"{burned:.0f} kcal")
    c3.metric("Target", f"{target} kcal")
    c4.metric("🔥 Logging streak", f"{logging_streak()} days")

    remaining = target - eaten + burned
    st.progress(min(eaten / target, 1.0) if target else 0.0,
                text=f"{eaten:.0f} / {target} kcal eaten  •  {remaining:.0f} kcal remaining (incl. exercise)")
    st.progress(min(water_ml / p["water_goal_ml"], 1.0),
                text=f"💧 {water_ml:.0f} / {p['water_goal_ml']} ml water")

    g1, g2 = st.columns(2)
    with g1:
        st.plotly_chart(bmi_gauge(bmi_val), key="dash_bmi")
        st.markdown(f"**BMI {bmi_val}: :{'green' if bmi_label == 'Normal' else 'orange'}[{bmi_label}]**  \n"
                    f"BMR: **{bmr_val:.0f}** kcal  •  TDEE: **{tdee_val:.0f}** kcal  •  Goal: **{p['goal']}**")
    with g2:
        if eaten > 0:
            st.plotly_chart(macro_pie(protein, carbs, fat), key="dash_macro")
            st.caption(f"Protein {protein:.0f} g • Carbs {carbs:.0f} g • Fat {fat:.0f} g")
        else:
            st.info("Log some food to see today's macros.")

    w1, w2 = st.columns(2)
    week_df = fetch_df("food", today - timedelta(days=6), today)
    days = [str(today - timedelta(days=i)) for i in range(6, -1, -1)]
    daily = (week_df.groupby("date")["calories"].sum() if not week_df.empty
             else pd.Series(dtype=float)).reindex(days, fill_value=0).reset_index()
    daily.columns = ["date", "calories"]
    w1.plotly_chart(weekly_bar(daily, target), key="dash_weekly")
    wt = fetch_df("weight").sort_values("date")
    if len(wt) >= 1:
        w2.plotly_chart(weight_line(wt), key="dash_weight")
    else:
        w2.info("Log your weight in the Progress tab.")
    st.caption("BMI is a rough screening tool, not a diagnosis. Targets are estimates.")

# ---------------------------------------------------------------- Food log
with tab_food:
    st.subheader("✨ AI food lookup")
    desc = st.text_input("Describe what you ate", placeholder="2 rotis with dal and a cup of rice")
    if st.button("Estimate calories") and desc.strip():
        with st.spinner("Asking Groq..."):
            items, err = lookup_food(desc.strip(), st.session_state["model"])
        if err:
            st.error(err)
        else:
            st.session_state["ai_items"] = items

    if st.session_state.get("ai_items"):
        st.write("Review and edit the estimate, then confirm:")
        ai_df = st.data_editor(pd.DataFrame(st.session_state["ai_items"]), num_rows="dynamic",
                               key="ai_editor", hide_index=True)
        a1, a2, a3 = st.columns(3)
        ai_meal = a1.selectbox("Meal", MEALS, key="ai_meal")
        ai_date = a2.date_input("Date", today, key="ai_date")
        if a3.button("✅ Add to log"):
            for _, r in ai_df.dropna(subset=["food"]).iterrows():
                add_row("food", {"date": str(ai_date), "meal": ai_meal, "food": r["food"],
                                    "quantity": str(r["quantity"]), "calories": float(r["calories"] or 0),
                                    "protein": float(r["protein"] or 0), "carbs": float(r["carbs"] or 0),
                                    "fat": float(r["fat"] or 0)})
            st.session_state["ai_items"] = []
            st.success("Added to your food log!")
            st.rerun()

    st.divider()
    st.subheader("➕ Add food manually")
    with st.form("food_form", clear_on_submit=True):
        f1, f2, f3 = st.columns(3)
        f_date = f1.date_input("Date", today)
        f_meal = f2.selectbox("Meal", MEALS)
        f_name = f3.text_input("Food name")
        f4, f5, f6, f7, f8 = st.columns(5)
        f_qty = f4.text_input("Quantity", "1 serving")
        f_cal = f5.number_input("Calories", 0.0, 5000.0, 0.0, step=10.0)
        f_pro = f6.number_input("Protein (g)", 0.0, 500.0, 0.0)
        f_carb = f7.number_input("Carbs (g)", 0.0, 1000.0, 0.0)
        f_fat = f8.number_input("Fat (g)", 0.0, 500.0, 0.0)
        if st.form_submit_button("Add"):
            if not f_name.strip():
                st.error("Please enter a food name.")
            elif f_cal <= 0:
                st.error("Calories must be greater than 0.")
            else:
                add_row("food", {"date": str(f_date), "meal": f_meal, "food": f_name.strip(),
                                    "quantity": f_qty, "calories": f_cal, "protein": f_pro,
                                    "carbs": f_carb, "fat": f_fat})
                st.success("Food added!")
                st.rerun()

    st.divider()
    st.subheader("📒 Your food log (last 30 days)")
    editable_table("food", fetch_df("food", today - timedelta(days=30)), {
        "date": st.column_config.DateColumn("Date"),
        "meal": st.column_config.SelectboxColumn("Meal", options=MEALS),
    }, "food_editor")

# ---------------------------------------------------------------- Exercise & water
with tab_ex:
    st.subheader("🏃 Log exercise")
    with st.form("ex_form", clear_on_submit=True):
        e1, e2, e3 = st.columns(3)
        e_date = e1.date_input("Date", today)
        e_act = e2.selectbox("Activity", list(MET_VALUES))
        e_min = e3.number_input("Duration (min)", 1, 600, 30)
        if st.form_submit_button("Add exercise"):
            kcal = calories_burned(MET_VALUES[e_act], p["weight_kg"], e_min)
            add_row("exercise", {"date": str(e_date), "activity": e_act,
                                    "duration_min": e_min, "calories_burned": kcal})
            st.success(f"Logged! Estimated burn: {kcal:.0f} kcal")
            st.rerun()
    editable_table("exercise", fetch_df("exercise", today - timedelta(days=30)), {
        "date": st.column_config.DateColumn("Date"),
    }, "ex_editor")

    st.divider()
    st.subheader("💧 Water intake")
    st.progress(min(water_ml / p["water_goal_ml"], 1.0),
                text=f"{water_ml:.0f} / {p['water_goal_ml']} ml today")
    wc = st.columns(4)
    for col, amt in zip(wc, [250, 500, 750, 1000]):
        if col.button(f"+{amt} ml"):
            add_row("water", {"date": str(today), "ml": amt})
            st.rerun()
    if st.button("↩️ Undo last water entry") and not water_today.empty:
        delete_rows("water", [int(water_today.iloc[0]["id"])])
        st.rerun()

# ---------------------------------------------------------------- Progress
with tab_prog:
    st.subheader("⚖️ Weight tracker")
    with st.form("w_form", clear_on_submit=True):
        w1c, w2c = st.columns(2)
        w_date = w1c.date_input("Date", today)
        w_kg = w2c.number_input("Weight (kg)", 25.0, 300.0, float(p["weight_kg"]), step=0.1)
        if st.form_submit_button("Log weight"):
            upsert_weight(w_date, w_kg)
            st.success("Weight logged!")
            st.rerun()
    wdf = fetch_df("weight").sort_values("date")
    if not wdf.empty:
        st.plotly_chart(weight_line(wdf), key="prog_weight")
        if len(wdf) >= 2:
            change = wdf["weight_kg"].iloc[-1] - wdf["weight_kg"].iloc[0]
            st.metric("Total change", f"{change:+.1f} kg")
    editable_table("weight", fetch_df("weight"), {"date": st.column_config.DateColumn("Date")}, "w_editor")

    st.divider()
    st.subheader("📦 Export your data")
    ex_cols = st.columns(4)
    for col, table in zip(ex_cols, ["food", "exercise", "water", "weight"]):
        col.download_button(f"⬇️ {table}.csv", fetch_df(table).to_csv(index=False),
                            file_name=f"{table}.csv", mime="text/csv")

# ---------------------------------------------------------------- AI coach
with tab_coach:
    st.subheader("🤖 AI Coach")
    st.caption("⚠️ General wellness guidance only, not medical advice. Consult a doctor or dietitian for health concerns.")
    context = (
        f"User profile: {p['name'] or 'User'}, {p['age']} y, {p['gender']}, {p['height_cm']} cm, "
        f"{p['weight_kg']} kg, BMI {bmi_val} ({bmi_label}), activity: {p['activity']}, goal: {p['goal']}.\n"
        f"Daily calorie target: {target} kcal.\n"
        f"Today so far: eaten {eaten:.0f} kcal (protein {protein:.0f} g, carbs {carbs:.0f} g, fat {fat:.0f} g), "
        f"exercise burned {burned:.0f} kcal, water {water_ml:.0f} ml. "
        f"Calories remaining: {target - eaten + burned:.0f}."
    )
    st.session_state.setdefault("chat", [])
    for m in st.session_state["chat"]:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

    if st.button("🗑️ Clear chat"):
        st.session_state["chat"] = []
        st.rerun()

    if q := st.chat_input("e.g. What should I eat for dinner with 500 calories left?"):
        st.session_state["chat"].append({"role": "user", "content": q})
        with st.chat_message("user"):
            st.markdown(q)
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                reply, err = coach_reply(st.session_state["chat"], context, st.session_state["model"])
            if err:
                st.error(err)
                st.session_state["chat"].pop()
            else:
                st.markdown(reply)
                st.session_state["chat"].append({"role": "assistant", "content": reply})

