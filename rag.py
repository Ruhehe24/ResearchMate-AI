import io
import math
import httpx
from pypdf import PdfReader

OLLAMA_EMBED_URL = "http://127.0.0.1:11434/api/embeddings"
EMBED_MODEL = "all-minilm"

document_chunks: list[dict] = []


def extract_pdf_pages(file_bytes: bytes) -> list[dict]:
    reader = PdfReader(io.BytesIO(file_bytes))
    pages = []
    for index, page in enumerate(reader.pages):
        text = (page.extract_text() or "").strip()
        if text:
            pages.append({"page": index + 1, "text": text})
    return pages


def chunk_pages(
    pages: list[dict], chunk_size: int = 500, overlap: int = 100
) -> list[dict]:
    chunks = []
    step = chunk_size - overlap
    for page_item in pages:
        text = page_item["text"]
        for start in range(0, len(text), step):
            chunk_text = text[start : start + chunk_size].strip()
            if chunk_text:
                chunks.append({"page": page_item["page"], "text": chunk_text})
    return chunks


async def get_embedding(text: str) -> list[float]:
    payload = {"model": EMBED_MODEL, "prompt": text}
    async with httpx.AsyncClient(timeout=60.0, trust_env=False) as client:
        response = await client.post(OLLAMA_EMBED_URL, json=payload)
        response.raise_for_status()
        return response.json()["embedding"]


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


async def index_pdf(filename: str, file_bytes: bytes) -> dict:
    pages = extract_pdf_pages(file_bytes)
    chunks = chunk_pages(pages)

    stored = 0
    for chunk in chunks:
        embedding = await get_embedding(chunk["text"])
        document_chunks.append(
            {
                "filename": filename,
                "page": chunk["page"],
                "text": chunk["text"],
                "embedding": embedding,
            }
        )
        stored += 1

    return {
        "filename": filename,
        "pages_read": len(pages),
        "chunks_indexed": stored,
        "total_chunks_in_memory": len(document_chunks),
    }


async def search_chunks(question: str, top_k: int = 3) -> list[dict]:
    if not document_chunks:
        return []

    query_vec = await get_embedding(question)
    scored = []
    for item in document_chunks:
        score = cosine_similarity(query_vec, item["embedding"])
        scored.append(
            {
                "filename": item["filename"],
                "page": item["page"],
                "text": item["text"],
                "score": round(score, 4),
            }
        )

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]