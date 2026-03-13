import os
import uuid
import shutil
from pathlib import Path
from typing import Dict, List

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from converter import convert_to_markdown
from chat import chat_with_documents
from rag import DocumentStore

load_dotenv()

app = FastAPI(title="DocMind API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path("../uploads")
MARKDOWN_DIR = Path("../markdown_store")
UPLOAD_DIR.mkdir(exist_ok=True)
MARKDOWN_DIR.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".pptx", ".png", ".jpg", ".jpeg", ".mp3", ".wav"}

# In-memory session store
# { session_id: { "documents": {filename: markdown}, "history": [...], "doc_store": DocumentStore } }
sessions: Dict[str, dict] = {}


# ── Models ──────────────────────────────────────────────

class ChatRequest(BaseModel):
    session_id: str
    question: str


class ChatResponse(BaseModel):
    answer: str
    session_id: str


class FileInfo(BaseModel):
    filename: str
    original_size: int
    markdown_size: int
    preview: str


class UploadResponse(BaseModel):
    session_id: str
    files: List[FileInfo]
    rag_enabled: bool
    total_chunks: int


# ── Routes ──────────────────────────────────────────────

@app.get("/")
def root():
    return FileResponse("../frontend/index.html")


@app.post("/upload", response_model=UploadResponse)
async def upload_files(files: List[UploadFile] = File(...)):
    session_id = str(uuid.uuid4())
    files_info = []

    # Initialize session with a DocumentStore
    sessions[session_id] = {
        "documents": {},
        "history": [],
        "doc_store": DocumentStore(),
    }

    for file in files:
        ext = Path(file.filename).suffix.lower()

        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"File '{file.filename}' is not supported. Allowed: PDF, DOCX, XLSX, PPTX"
            )

        # Get original size
        file.file.seek(0, os.SEEK_END)
        original_size = file.file.tell()
        file.file.seek(0)

        # Save uploaded file
        save_path = UPLOAD_DIR / f"{session_id}_{file.filename}"
        with open(save_path, "wb") as f:
            shutil.copyfileobj(file.file, f)

        try:
            # Enhanced conversion: text + images (described) + tables
            markdown = await convert_to_markdown(str(save_path), session_id=session_id)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to convert '{file.filename}': {str(e)}")

        markdown_size = len(markdown.encode('utf-8'))

        # Save the enriched Markdown
        md_path = MARKDOWN_DIR / f"{session_id}_{Path(file.filename).stem}.md"
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(markdown)

        # Store raw markdown in session
        sessions[session_id]["documents"][file.filename] = markdown

        # Add to DocumentStore (chunk + embed for RAG)
        try:
            sessions[session_id]["doc_store"].add_document(file.filename, markdown)
        except Exception as e:
            print(f"⚠ RAG indexing failed for '{file.filename}': {e}")
            # Non-fatal: chat can still work in direct mode

        files_info.append(FileInfo(
            filename=file.filename,
            original_size=original_size,
            markdown_size=markdown_size,
            preview=markdown[:600] + "..." if len(markdown) > 600 else markdown
        ))

        # Clean up upload
        os.remove(save_path)

    doc_store = sessions[session_id]["doc_store"]

    return UploadResponse(
        session_id=session_id,
        files=files_info,
        rag_enabled=doc_store.needs_rag(),
        total_chunks=len(doc_store.chunks),
    )


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    if req.session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found. Please upload documents first.")

    session = sessions[req.session_id]

    if not session["documents"]:
        raise HTTPException(status_code=400, detail="No documents in this session.")

    try:
        answer, updated_history = chat_with_documents(
            doc_store=session["doc_store"],
            documents=session["documents"],
            conversation_history=session["history"],
            question=req.question,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI error: {str(e)}")

    sessions[req.session_id]["history"] = updated_history

    return ChatResponse(answer=answer, session_id=req.session_id)


@app.delete("/session/{session_id}")
def clear_session(session_id: str):
    if session_id in sessions:
        del sessions[session_id]
        # Clean up markdown files
        for f in MARKDOWN_DIR.glob(f"{session_id}_*"):
            f.unlink()
        # Clean up extracted images
        img_dir = Path("../extracted_images") / session_id
        if img_dir.exists():
            shutil.rmtree(img_dir)
    return {"status": "cleared"}


@app.get("/health")
def health():
    api_key_set = bool(os.getenv("OPENAI_API_KEY"))
    return {
        "status": "ok",
        "api_key_configured": api_key_set,
        "active_sessions": len(sessions),
    }
