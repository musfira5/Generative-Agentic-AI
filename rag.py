import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

def chunk_text(text, source="uploaded file", size=900, overlap=150):
    text=re.sub(r"\s+"," ",text or "").strip()
    if not text: return []
    chunks=[]; start=0
    while start < len(text):
        end=min(start+size,len(text))
        piece=text[start:end].strip()
        if piece: chunks.append({"text":piece,"source":source,"index":len(chunks)+1})
        if end==len(text): break
        start=end-overlap
    return chunks

def retrieve_chunks(query, chunks, top_k=4):
    if not chunks or not query.strip(): return []
    corpus=[x["text"] for x in chunks]
    try:
        vectorizer=TfidfVectorizer(stop_words="english")
        matrix=vectorizer.fit_transform(corpus+[query])
        scores=cosine_similarity(matrix[-1],matrix[:-1]).flatten()
        ranked=scores.argsort()[::-1][:top_k]
        return [dict(chunks[i],score=float(scores[i])) for i in ranked if scores[i]>0]
    except ValueError:
        return []
