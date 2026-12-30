import httpx
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from rag import index_pdf, search_chunks

app = FastAPI(title="ResearchMate AI")

# Allow the React frontend (port 5173) to call this backend (port 8001)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
MODEL_NAME = "qwen2.5:0.5b"
SYSTEM_PROMPT = {
    "role": "system",
    "content": "You are ResearchMate AI, a patient machine learning tutor. Explain concepts clearly and concisely.",
}
MAX_HISTORY_MESSAGES = 10

conversations: dict[str, list[dict]] = {}


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


class AskPdfRequest(BaseModel):
    question: str
    top_k: int = 3


@app.get("/")
def health_check():
    return {
        "status": "running",
        "service": "ResearchMate AI backend",
        "layer": "Backend (FastAPI)",
    }


@app.post("/chat")
async def chat(request: ChatRequest):
    history = conversations.setdefault(request.session_id, [])
    history.append({"role": "user", "content": request.message})
    recent_history = history[-MAX_HISTORY_MESSAGES:]

    payload = {
        "model": MODEL_NAME,
        "messages": [SYSTEM_PROMPT, *recent_history],
        "stream": False,
    }

    try:
        async with httpx.AsyncClient(timeout=120.0, trust_env=False) as client:
            response = await client.post(OLLAMA_URL, json=payload)
            response.raise_for_status()
    except httpx.RequestError as exc:
        history.pop()
        raise HTTPException(
            status_code=503,
            detail=f"Could not reach Ollama at {OLLAMA_URL}: {exc}",
        )

    reply = response.json()["message"]["content"]
    history.append({"role": "assistant", "content": reply})

    return {
        "reply": reply,
        "model": MODEL_NAME,
        "session_id": request.session_id,
        "history_length": len(history),
        "window_sent": len(recent_history),
    }


@app.delete("/chat/{session_id}")
def clear_chat(session_id: str):
    conversations.pop(session_id, None)
    return {"status": "cleared", "session_id": session_id}


@app.post("/upload-pdf")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a .pdf file.")

    file_bytes = await file.read()
    result = await index_pdf(file.filename, file_bytes)
    return result


@app.post("/ask-pdf")
async def ask_pdf(request: AskPdfRequest):
    matches = await search_chunks(request.question, top_k=request.top_k)
    if not matches:
        raise HTTPException(
            status_code=400,
            detail="No PDF chunks indexed yet. Upload a PDF first via /upload-pdf.",
        )

    context = "\n\n".join(
        f"[Page {m['page']} | {m['filename']}]\n{m['text']}" for m in matches
    )

    grounded_prompt = (
        "Answer the student's question using ONLY the PDF excerpts below. "
        "Cite the page number in brackets like [Page 2]. "
        "If the excerpts do not contain the answer, say you could not find it in the PDF.\n\n"
        f"PDF EXCERPTS:\n{context}\n\n"
        f"QUESTION: {request.question}"
    )

    payload = {
        "model": MODEL_NAME,
        "messages": [SYSTEM_PROMPT, {"role": "user", "content": grounded_prompt}],
        "stream": False,
    }

    async with httpx.AsyncClient(timeout=120.0, trust_env=False) as client:
        response = await client.post(OLLAMA_URL, json=payload)
        response.raise_for_status()

    answer = response.json()["message"]["content"]

    return {
        "answer": answer,
        "model": MODEL_NAME,
        "sources": [
            {
                "filename": m["filename"],
                "page": m["page"],
                "score": m["score"],
                "preview": m["text"][:160] + "...",
            }
            for m in matches
        ],
    }