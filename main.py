import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="ResearchMate AI")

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