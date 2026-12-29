import os, json, re
from datetime import date, timedelta
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv
from pypdf import PdfReader
from openai import OpenAI
from rag import chunk_text, retrieve_chunks
from tools import build_study_plan, make_quiz, grade_quiz, save_memory, load_memory

load_dotenv()
st.set_page_config(page_title="AI Student Academic Assistant", page_icon="🎓", layout="wide")
st.title("🎓 AI Student Academic Assistant")
st.caption("Upload your lecture notes, ask questions, plan revision and test your knowledge.")

if "chunks" not in st.session_state: st.session_state.chunks=[]
if "chat" not in st.session_state: st.session_state.chat=[]
if "quiz" not in st.session_state: st.session_state.quiz=None
if "memory" not in st.session_state: st.session_state.memory=load_memory()

api_key=os.getenv("OPENAI_API_KEY","").strip()
client=OpenAI(api_key=api_key) if api_key else None
model=os.getenv("OPENAI_MODEL","gpt-4o-mini")

with st.sidebar:
    st.header("📚 Your workspace")
    student_id=st.text_input("Student profile ID", value="student1", help="Use the same ID to load your saved learning memory.")
    uploaded=st.file_uploader("Upload lecture notes (PDF or TXT)", type=["pdf","txt"])
    if uploaded and st.button("Process notes", type="primary"):
        try:
            if uploaded.name.lower().endswith(".pdf"):
                reader=PdfReader(uploaded)
                raw="\n".join(p.extract_text() or "" for p in reader.pages)
            else: raw=uploaded.getvalue().decode("utf-8", errors="ignore")
            st.session_state.chunks=chunk_text(raw, source=uploaded.name)
            st.success(f"Processed {len(st.session_state.chunks)} text chunks.")
        except Exception as e: st.error(f"Could not read file: {e}")
    st.divider()
    st.write("**Memory**")
    st.write(st.session_state.memory.get(student_id, {}))
    if st.button("Reload saved memory"):
        st.session_state.memory=load_memory()
        st.rerun()

def ask_llm(prompt, system="You are a careful academic study assistant. Use the supplied notes when available. Do not invent citations or claim content is in notes if it is not."):
    if client is None:
        return "OpenAI API key is not configured. Add OPENAI_API_KEY to your .env file. The retrieval and planning tools still work without it."
    try:
        response=client.chat.completions.create(
            model=model, temperature=0.3,
            messages=[{"role":"system","content":system},{"role":"user","content":prompt}]
        )
        return response.choices[0].message.content or ""
    except Exception as e:
        return f"LLM request failed: {e}"

tabs=st.tabs(["💬 Ask my notes","🗓️ Study planner","📝 Quiz & progress","🧠 Learning memory","ℹ️ About"])

with tabs[0]:
    st.subheader("Ask questions about your uploaded notes")
    if not st.session_state.chunks:
        st.info("Upload a PDF or TXT file in the sidebar and click Process notes. You can still ask general study questions.")
    for msg in st.session_state.chat:
        with st.chat_message(msg["role"]): st.markdown(msg["content"])
    question=st.chat_input("Ask about your lecture notes or study topic...")
    if question:
        st.session_state.chat.append({"role":"user","content":question})
        # Agent step 1: retrieve relevant evidence; step 2: use LLM to answer.
        found=retrieve_chunks(question, st.session_state.chunks, top_k=4) if st.session_state.chunks else []
        evidence="\n\n".join(f"[{x['source']} | chunk {x['index']}]\n{x['text']}" for x in found)
        with st.chat_message("assistant"):
            with st.status("Agent working: retrieving notes → preparing answer...", expanded=True) as status:
                st.write("Step 1: Searching the uploaded knowledge base.")
                st.write(f"Step 2: Retrieved {len(found)} relevant passage(s).")
                prompt=f"Student question: {question}\n\nRetrieved passages:\n{evidence or 'No uploaded-note passages found.'}\n\nAnswer clearly. If the passages do not contain the answer, say so and then distinguish any general explanation from note-based information."
                answer=ask_llm(prompt)
                status.update(label="Agent completed the task", state="complete")
            st.markdown(answer)
            if found:
                st.markdown("**Retrieved note passages**")
                for x in found: st.caption(f"{x['source']} — {x['text'][:450]}...")
        st.session_state.chat.append({"role":"assistant","content":answer})
        st.rerun()

with tabs[1]:
    st.subheader("Personal study timetable")
    c1,c2,c3=st.columns(3)
    with c1: subject=st.text_input("Subject", "Artificial Intelligence")
    with c2: exam_day=st.date_input("Exam date", value=date.today()+timedelta(days=5), min_value=date.today())
    with c3: hours=st.number_input("Available study hours per day", min_value=1, max_value=12, value=2)
    topics=st.text_area("Topics (one per line)", "Introduction to AI\nSearch algorithms\nKnowledge representation\nMachine learning\nNeural networks")
    weak=st.text_input("Topics you find difficult (optional)", "")
    if st.button("Generate my study plan"):
        plan=build_study_plan(subject, exam_day, int(hours), topics, weak)
        st.session_state["last_plan"]=plan
        st.markdown(plan)
        st.download_button("Download study plan", plan, file_name="study_plan.txt")

with tabs[2]:
    st.subheader("Generate a quiz from your notes")
    qtopic=st.text_input("Quiz topic", "Key concepts from my uploaded notes")
    nq=st.slider("Number of questions", 3, 10, 5)
    if st.button("Generate quiz"):
        context="\n\n".join(x["text"] for x in retrieve_chunks(qtopic, st.session_state.chunks, top_k=8)) if st.session_state.chunks else ""
        raw=ask_llm(f"Create exactly {nq} multiple-choice questions based ONLY on this material. Return valid JSON array. Each item must have keys question, options (array of 4 strings), answer (0-based integer), explanation.\nMaterial:\n{context or qtopic}", system="Return only valid JSON. Do not include markdown fences.")
        try:
            cleaned=re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.I).strip()
            quiz=json.loads(cleaned)
            if not isinstance(quiz,list): raise ValueError("Expected a JSON list")
            st.session_state.quiz=quiz
        except Exception:
            st.error("Quiz generation needs a working LLM/API key. Try again, or check your API key.")
            st.code(raw)
    if st.session_state.quiz:
        answers={}
        with st.form("quiz_form"):
            for i,q in enumerate(st.session_state.quiz):
                st.markdown(f"**{i+1}. {q['question']}**")
                answers[str(i)]=st.radio("Choose an answer", q["options"], key=f"q_{i}", index=None, label_visibility="collapsed")
            submitted=st.form_submit_button("Submit answers", type="primary")
        if submitted:
            result=grade_quiz(st.session_state.quiz, answers)
            st.success(f"Your score: {result['score']} / {result['total']} ({result['percent']}%)")
            for item in result["details"]:
                st.write(("✅ " if item["correct"] else "❌ ")+item["question"])
                st.caption(item["feedback"])
            memory=load_memory()
            prof=memory.get(student_id,{})
            prof.setdefault("quiz_history",[]).append({"date":str(date.today()),"topic":qtopic,"score":result["score"],"total":result["total"],"weak_topics": [qtopic] if result["percent"]<60 else []})
            prof["last_score"]=result["percent"]
            save_memory(student_id,prof)
            st.session_state.memory=load_memory()
            st.info("Your quiz result has been saved to learning memory.")

with tabs[3]:
    st.subheader("Persistent learning memory")
    st.write("The app stores quiz scores and weak-topic information locally in `data/memory.json` using your Student profile ID.")
    mem=load_memory().get(student_id,{})
    if mem:
        st.json(mem)
    else: st.info("No saved progress for this profile yet. Complete a quiz to create memory.")
    if st.button("Clear this profile's memory"):
        all_mem=load_memory(); all_mem.pop(student_id,None); Path("data").mkdir(exist_ok=True)
        Path("data/memory.json").write_text(json.dumps(all_mem,indent=2),encoding="utf-8")
        st.session_state.memory=all_mem
        st.success("Profile memory cleared.")

with tabs[4]:
    st.markdown("""
### Project features
- **AI agent workflow:** interprets the request, retrieves relevant material, chooses a response/action and returns a result.
- **LLM:** OpenAI chat model (configure an API key).
- **At least 3 tools:** PDF/TXT reader, RAG retrieval, timetable generator, quiz generator and score calculator, persistent memory.
- **RAG:** TF-IDF retrieval over chunks extracted from uploaded lecture notes.
- **Memory:** local JSON persistence for quiz history and weak topics.
- **Interface:** Streamlit web app.

### Important
This is a working academic project starter. Test it with your own lecture notes, verify generated questions, and be ready to explain the code. Keep API keys private.
""")
