import json
from pathlib import Path
from datetime import date, timedelta

MEMORY_FILE=Path("data/memory.json")

def build_study_plan(subject, exam_date, hours_per_day, topics_text, weak_topics=""):
    topics=[x.strip() for x in topics_text.splitlines() if x.strip()]
    if not topics: return "Please enter at least one topic."
    days=max(1,(exam_date-date.today()).days+1)
    weak=[x.strip().lower() for x in weak_topics.split(",") if x.strip()]
    ordered=sorted(topics,key=lambda t: (0 if any(w in t.lower() or t.lower() in w for w in weak) else 1))
    lines=[f"# Study plan: {subject}",f"Exam date: {exam_date}",f"Available time: {hours_per_day} hour(s) per day",""]
    for d in range(days):
        topic=ordered[d%len(ordered)]
        current=date.today()+timedelta(days=d)
        lines += [f"## Day {d+1} — {current}",f"- {hours_per_day*0.6:.1f} h: Study/revise {topic}",f"- {hours_per_day*0.25:.1f} h: Practice questions for {topic}",f"- {hours_per_day*0.15:.1f} h: Active recall and review"]
    lines += ["","## Final advice","Review difficult topics first, take short breaks, and reserve time for a full practice test."]
    return "\n".join(lines)

def make_quiz(topic, questions):
    """Quiz creation is handled by the configured LLM in app.py."""
    return {"topic":topic,"requested_questions":questions}

def grade_quiz(quiz, answers):
    details=[]; score=0
    for i,q in enumerate(quiz):
        selected=answers.get(str(i))
        try: chosen=q["options"].index(selected)
        except (ValueError,TypeError): chosen=-1
        correct=chosen==int(q["answer"])
        score += int(correct)
        details.append({"question":q["question"],"correct":correct,
                        "feedback":f"Correct answer: {q['options'][int(q['answer'])]}. {q.get('explanation','')}"})
    total=len(quiz)
    return {"score":score,"total":total,"percent":round(score*100/total) if total else 0,"details":details}

def load_memory():
    if not MEMORY_FILE.exists(): return {}
    try: return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError,OSError): return {}

def save_memory(student_id, profile):
    MEMORY_FILE.parent.mkdir(parents=True,exist_ok=True)
    data=load_memory(); data[student_id]=profile
    MEMORY_FILE.write_text(json.dumps(data,indent=2),encoding="utf-8")
