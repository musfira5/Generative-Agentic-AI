# AI Student Academic Assistant

A Python + Streamlit Agentic AI course project. It includes lecture-note ingestion, TF-IDF RAG retrieval, LLM-powered question answering and quiz generation, study-plan generation, quiz scoring and persistent learning memory.

## 1. Requirements
- Python 3.10 or newer
- An OpenAI API key for LLM answers and quiz generation. API usage may incur charges.
- Internet connection for installing packages and calling the model.

## 2. Install and run

### Windows (PowerShell)
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```
Open `.env` in Notepad and add your API key:
```env
OPENAI_API_KEY=your_real_key
OPENAI_MODEL=gpt-4o-mini
```
Then run:
```powershell
streamlit run app.py
```

### macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your API key
streamlit run app.py
```

Streamlit will print a local URL, usually http://localhost:8501.

## 3. Demo sequence
1. Upload a lecture PDF or TXT in the sidebar and click **Process notes**.
2. Ask a question that is answered in the uploaded notes. Show the retrieved passages.
3. Open Study planner, enter exam date, available hours and topics; generate and download a timetable.
4. Open Quiz & progress and generate a quiz from the uploaded notes.
5. Submit answers and show the calculated score.
6. Open Learning memory and show the saved quiz history/weak-topic information. Use the same Student profile ID next time.

## 4. Agentic workflow
1. Perceive the user's goal (question, planning request or quiz request).
2. Retrieve relevant passages from the local knowledge base when the task needs notes.
3. Use a suitable tool: PDF extraction, RAG retrieval, timetable builder, quiz generation or grading.
4. Use the LLM to synthesize an answer or create quiz questions.
5. Save learning progress to persistent memory and present the result.

## 5. Tools and technologies
- PDF/TXT reader: `pypdf` and Python file handling.
- RAG retrieval: `TfidfVectorizer` and cosine similarity in `rag.py`.
- Study-plan tool: `build_study_plan()` in `tools.py`.
- Quiz scoring tool: `grade_quiz()` in `tools.py`.
- Memory tool: `load_memory()` and `save_memory()` in `tools.py`.
- LLM: OpenAI chat completions.
- UI: Streamlit.

## 6. Limitations and academic honesty
- TF-IDF is a lightweight local retrieval baseline, not a neural embedding model.
- Quiz quality depends on the selected LLM and the quality of extracted PDF text.
- Check generated study advice and quiz answers against your course material.
- This project stores local learning data in `data/memory.json`; do not use a shared public computer for private student data.
- Never upload your `.env` file or share your API key.
