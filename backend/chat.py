from openai import OpenAI
import os
from dotenv import load_dotenv
from rag import DocumentStore

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

SYSTEM_PROMPT = """You are a precise and trustworthy document analyst.

The user has uploaded one or more documents. These documents have been converted from their original format (PDF, Word, Excel, PowerPoint) into clean Markdown so you can read them properly.

Your job:
- Answer questions accurately based ONLY on the document content provided.
- Be specific and cite your sources naturally (e.g., "According to the annual report...").
- DO NOT expose the internal markdown formatting used to provide you context (e.g. do not output lines like `### Document:` or `---`).
- If data or numbers are mentioned, be precise.
- If images were in the documents, a text description was provided. Treat those descriptions as your own observation.
- If tables were present, they have been provided as Markdown tables. Use them accurately but format your answer naturally.
- If something is NOT in the documents, say so clearly — never guess or make things up.
- Keep answers professional, conversational, and clean.

The documents are provided to you wrapped in internal formatting. Treat them as your source of truth, but answer as a helpful assistant."""

SYSTEM_PROMPT_RAG = """You are a precise and trustworthy document analyst.

The user has uploaded one or more large documents. You are being shown only the MOST RELEVANT sections based on the user's question, retrieved via semantic search.

Your job:
- Answer questions accurately based ONLY on the document sections provided.
- Be specific and cite relevant sections naturally in your text.
- NEVER expose our internal chunk tracking metadata. Do NOT output strings like `**[Chunk 1...` or mention "Relevance scores".
- Do not output the internal dividers `---`. Answer conversationally.
- If data or numbers are mentioned, be precise.
- If images were in the documents, their descriptions have been extracted as text.
- If the retrieved sections don't contain enough information to fully answer the question, say so clearly and suggest the user rephrase.
- Never guess or make things up.
- Keep answers professional and clean.

Each section is labeled with its source. Use this to inform your answer naturally."""


def chat_with_documents(
    doc_store: DocumentStore,
    documents: dict,
    conversation_history: list,
    question: str,
) -> tuple[str, list]:
    """
    Smart chat that automatically uses RAG for large documents
    and direct context for small ones.
    
    doc_store: DocumentStore with embedded chunks
    documents: { filename: markdown_content } (raw, for small-doc fallback)
    conversation_history: [ { role, content }, ... ]
    question: the new user question
    """

    use_rag = doc_store.needs_rag()
    messages = []

    if use_rag:
        # ── RAG mode: retrieve only relevant chunks ──
        messages.append({"role": "system", "content": SYSTEM_PROMPT_RAG})

        if not conversation_history:
            # First question — retrieve relevant chunks
            relevant_chunks = doc_store.retrieve(question)
            context = _build_rag_context(relevant_chunks)

            user_msg = (
                f"Here are the most relevant sections from the uploaded documents:\n\n"
                f"{context}\n\n---\n\n"
                f"My question: {question}"
            )
            messages.append({"role": "user", "content": user_msg})
        else:
            # Follow-up — retrieve fresh chunks for new question, include history
            relevant_chunks = doc_store.retrieve(question)
            context = _build_rag_context(relevant_chunks)

            # Include recent history (last 6 messages max to save context)
            recent_history = conversation_history[-6:]
            messages.extend([m for m in recent_history if m["role"] != "system"])

            user_msg = (
                f"[Updated relevant sections for this question]:\n\n"
                f"{context}\n\n---\n\n"
                f"My question: {question}"
            )
            messages.append({"role": "user", "content": user_msg})

        print(f"  🔍 RAG mode: retrieved {len(relevant_chunks)} chunks for question")

    else:
        # ── Direct mode: all content fits in context ──
        messages.append({"role": "system", "content": SYSTEM_PROMPT})

        if not conversation_history:
            doc_context = ""
            for filename, content in documents.items():
                doc_context += f"\n\n---\n### Document: {filename}\n\n{content}\n"

            user_msg = f"Here are my documents:\n{doc_context}\n\n---\n\nMy question: {question}"
            messages.append({"role": "user", "content": user_msg})
        else:
            messages.extend([m for m in conversation_history if m["role"] != "system"])
            messages.append({"role": "user", "content": question})

        print(f"  📄 Direct mode: documents fit in context")

    # ── Call GPT-4o ──
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        max_tokens=2048,
    )

    answer = response.choices[0].message.content

    # ── Update history ──
    if not conversation_history:
        if use_rag:
            # Store a condensed version in history (don't repeat full chunks)
            updated_history = [
                {"role": "user", "content": f"[RAG context provided]\n\nMy question: {question}"},
                {"role": "assistant", "content": answer},
            ]
        else:
            doc_context = ""
            for filename, content in documents.items():
                doc_context += f"\n\n---\n### Document: {filename}\n\n{content}\n"
            updated_history = [
                {"role": "user", "content": f"Here are my documents:\n{doc_context}\n\n---\n\nMy question: {question}"},
                {"role": "assistant", "content": answer},
            ]
    else:
        updated_history = conversation_history + [
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer},
        ]

    return answer, updated_history


def _build_rag_context(chunks: list[dict]) -> str:
    """Format retrieved chunks into a clean context block."""
    context_parts = []
    for i, chunk in enumerate(chunks, 1):
        source = chunk.get("source_file", "Unknown")
        heading = chunk.get("heading", "")
        score = chunk.get("score", 0)
        text = chunk["text"]

        part = (
            f"**[Chunk {i} — from '{source}' | Section: {heading} | Relevance: {score:.2f}]**\n\n"
            f"{text}\n"
        )
        context_parts.append(part)

    return "\n\n---\n\n".join(context_parts)
