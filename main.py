import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="ResearchMate AI")

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
MODEL_NAME = "qwen2.5:0.5b"


class ChatRequest(BaseModel):
    message: str


@app.get("/")
def health_check():
    return {
        "status": "running",
        "service": "ResearchMate AI backend",
        "layer": "Backend (FastAPI)",
    }


@app.post("/chat")
async def chat(request: ChatRequest):
    payload = {
        "model": MODEL_NAME,
        "messages": [
            {
                "role": "system",
                "content": "You are ResearchMate AI, a patient machine learning tutor. Explain concepts clearly and concisely.",
            },
            {"role": "user", "content": request.message},
        ],
        "stream": False,
    }

    try:
        async with httpx.AsyncClient(timeout=120.0, trust_env=False) as client:
            response = await client.post(OLLAMA_URL, json=payload)
            response.raise_for_status()
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Could not reach Ollama at {OLLAMA_URL}: {exc}",
        )

    data = response.json()
    return {
        "reply": data["message"]["content"],
        "model": data["model"],
        "layer": "AI Processing (Ollama) via Backend (FastAPI)",
    }