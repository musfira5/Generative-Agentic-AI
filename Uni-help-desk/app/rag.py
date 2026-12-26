
import faiss
import json
import numpy as np

from sentence_transformers import SentenceTransformer

from config import (
    INDEX_PATH,
    CHUNKS_PATH,
    EMBEDDING_MODEL,
    TOP_K,
    MIN_SIMILARITY,
    BLOCKED_SOURCE_KEYWORDS
)


class UniversityRAG:

    def __init__(self):

        # Load FAISS index
        self.index = faiss.read_index(INDEX_PATH)

        # Load document chunks
        with open(
            CHUNKS_PATH, "r", encoding="utf-8"
        ) as file:
            self.chunks = json.load(file)

        # Load embedding model
        self.model = SentenceTransformer(
            EMBEDDING_MODEL
        )

    def search(self, question):

        # Convert question into embedding
        query_embedding = self.model.encode(
            [question],
            normalize_embeddings=True
        )

        query_embedding = np.asarray(
            query_embedding,
            dtype="float32"
        )

        # Search more results so blocked documents
        # can be excluded before selecting top results
        search_count = min(
            20, self.index.ntotal
        )

        scores, indices = self.index.search(
            query_embedding,
            search_count
        )

        results = []

        for score, idx in zip(
            scores[0], indices[0]
        ):

            if idx == -1:
                continue

            chunk = self.chunks[int(idx)]

            source = chunk.get(
                "source",
                chunk.get("source_file", "Unknown")
            )

            text = chunk.get("text", "")

            # Exclude staff-only documents
            if any(
                keyword.lower() in source.lower()
                for keyword in BLOCKED_SOURCE_KEYWORDS
            ):
                continue

            # Check relevance
            if float(score) < MIN_SIMILARITY:
                continue

            results.append({
                "text": text,
                "source": source,
                "score": float(score)
            })

            if len(results) >= TOP_K:
                break

        return results
