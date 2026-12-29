from fastapi import FastAPI

app = FastAPI(title="ResearchMate AI")

@app.get("/")
def health_check():
    return {
        "status": "running",
        "service": "ResearchMate AI backend",
        "layer": "Backend (FastAPI)",
    }