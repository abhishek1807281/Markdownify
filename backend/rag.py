"""
RAG (Retrieval-Augmented Generation) module for DocMind.

Handles:
- Splitting large Markdown into smart chunks
- Embedding chunks with OpenAI embeddings
- Retrieving the most relevant chunks for a given question
"""

import os
import re
import numpy as np
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

EMBED_MODEL = "text-embedding-3-small"
CHUNK_SIZE = 800       # target tokens per chunk (roughly 4 chars = 1 token)
CHUNK_OVERLAP = 100    # overlap between chunks in tokens
TOP_K = 10             # number of chunks to retrieve per question
MAX_CONTEXT_CHARS = 60000  # safety cap: ~15K tokens of context


def get_client():
    return OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


# ── Chunking ────────────────────────────────────────────

def _estimate_tokens(text: str) -> int:
    """Rough token estimate: 1 token ≈ 4 chars for English."""
    return len(text) // 4


def chunk_markdown(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[dict]:
    """
    Split Markdown into chunks intelligently:
    1. First, split by headings (##, ###)
    2. If a section is too long, split by paragraphs
    3. If still too long, split by sentences
    
    Returns list of {"text": ..., "index": ..., "heading": ...}
    """
    if not text.strip():
        return []

    # Split by headings (## and ### level)
    heading_pattern = r'((?:^|\n)#{1,3}\s+[^\n]+)'
    parts = re.split(heading_pattern, text)

    # Reassemble into sections: (heading, content)
    sections = []
    current_heading = "Introduction"
    current_content = ""

    for part in parts:
        part = part.strip()
        if not part:
            continue
        if re.match(r'^#{1,3}\s+', part):
            # Save previous section
            if current_content.strip():
                sections.append((current_heading, current_content.strip()))
            current_heading = part.strip().lstrip('#').strip()
            current_content = ""
        else:
            current_content += "\n" + part

    # Don't forget the last section
    if current_content.strip():
        sections.append((current_heading, current_content.strip()))

    # Now split sections that are too large
    chunks = []
    chunk_idx = 0

    for heading, content in sections:
        section_tokens = _estimate_tokens(content)

        if section_tokens <= chunk_size:
            # Section fits in one chunk
            chunks.append({
                "text": f"[Section: {heading}]\n\n{content}",
                "index": chunk_idx,
                "heading": heading,
            })
            chunk_idx += 1
        else:
            # Split by paragraphs
            paragraphs = re.split(r'\n\n+', content)
            current_chunk = ""

            for para in paragraphs:
                para_tokens = _estimate_tokens(para)

                if _estimate_tokens(current_chunk) + para_tokens <= chunk_size:
                    current_chunk += "\n\n" + para
                else:
                    # Save current chunk
                    if current_chunk.strip():
                        chunks.append({
                            "text": f"[Section: {heading}]\n\n{current_chunk.strip()}",
                            "index": chunk_idx,
                            "heading": heading,
                        })
                        chunk_idx += 1

                    # Handle paragraph itself being too large
                    if para_tokens > chunk_size:
                        # Split by sentences
                        sentences = re.split(r'(?<=[.!?])\s+', para)
                        current_chunk = ""
                        for sent in sentences:
                            if _estimate_tokens(current_chunk) + _estimate_tokens(sent) <= chunk_size:
                                current_chunk += " " + sent
                            else:
                                if current_chunk.strip():
                                    chunks.append({
                                        "text": f"[Section: {heading}]\n\n{current_chunk.strip()}",
                                        "index": chunk_idx,
                                        "heading": heading,
                                    })
                                    chunk_idx += 1
                                # Start new chunk with overlap from end of previous
                                current_chunk = sent
                    else:
                        current_chunk = para

            # Don't forget remaining content
            if current_chunk.strip():
                chunks.append({
                    "text": f"[Section: {heading}]\n\n{current_chunk.strip()}",
                    "index": chunk_idx,
                    "heading": heading,
                })
                chunk_idx += 1

    return chunks


# ── Embedding ───────────────────────────────────────────

def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts using OpenAI embeddings."""
    client = get_client()
    
    # OpenAI allows up to 2048 texts per batch
    all_embeddings = []
    batch_size = 100

    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        response = client.embeddings.create(
            model=EMBED_MODEL,
            input=batch
        )
        all_embeddings.extend([item.embedding for item in response.data])

    return all_embeddings


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two vectors."""
    a = np.array(a)
    b = np.array(b)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-10))


# ── Document Store (in-memory per session) ──────────────

class DocumentStore:
    """
    In-memory vector store for a session's document chunks.
    Simple and effective — no external DB needed.
    """

    def __init__(self):
        self.chunks: list[dict] = []        # [{text, index, heading, source_file}]
        self.embeddings: list[list[float]] = []
        self.total_chars: int = 0

    def add_document(self, filename: str, markdown: str):
        """Chunk a document and embed all chunks."""
        self.total_chars += len(markdown)
        
        doc_chunks = chunk_markdown(markdown)

        # Tag each chunk with its source file
        for chunk in doc_chunks:
            chunk["source_file"] = filename

        # Embed all chunks
        texts = [c["text"] for c in doc_chunks]
        if texts:
            embeddings = embed_texts(texts)
            self.chunks.extend(doc_chunks)
            self.embeddings.extend(embeddings)
            print(f"  📦 Indexed {len(doc_chunks)} chunks from '{filename}'")

    def needs_rag(self) -> bool:
        """
        Decide whether RAG is needed.
        If total content is small enough to fit in context, just use it directly.
        """
        return self.total_chars > MAX_CONTEXT_CHARS

    def retrieve(self, question: str, top_k: int = TOP_K) -> list[dict]:
        """
        Find the top_k most relevant chunks for a question.
        Returns chunks sorted by relevance (highest first).
        """
        if not self.chunks:
            return []

        # Embed the question
        q_embedding = embed_texts([question])[0]

        # Score all chunks
        scored = []
        for i, chunk in enumerate(self.chunks):
            score = cosine_similarity(q_embedding, self.embeddings[i])
            scored.append({**chunk, "score": score})

        # Sort by score descending
        scored.sort(key=lambda x: x["score"], reverse=True)

        # Return top_k, but also limit total chars
        result = []
        total_len = 0
        for item in scored[:top_k]:
            total_len += len(item["text"])
            if total_len > MAX_CONTEXT_CHARS:
                break
            result.append(item)

        return result

    def get_all_content(self) -> str:
        """Return all chunk texts concatenated (for small docs)."""
        return "\n\n".join(c["text"] for c in self.chunks)
