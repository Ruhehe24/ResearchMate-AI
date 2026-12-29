import io
import chromadb
import httpx
from pypdf import PdfReader

OLLAMA_EMBED_URL = "http://127.0.0.1:11434/api/embeddings"
EMBED_MODEL = "all-minilm"

# Persistent local vector database saved inside ./chroma_db
chroma_client = chromadb.PersistentClient(path="./chroma_db")
collection = chroma_client.get_or_create_collection(
    name="researchmate_docs",
    metadata={"hnsw:space": "cosine"},
)


def extract_pdf_pages(file_bytes: bytes) -> list[dict]:
    """Read raw text from each page of a PDF."""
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
    """Split each page into overlapping chunks."""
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
    """Ask local Ollama to turn text into a numeric meaning vector."""
    payload = {"model": EMBED_MODEL, "prompt": text}
    async with httpx.AsyncClient(timeout=60.0, trust_env=False) as client:
        response = await client.post(OLLAMA_EMBED_URL, json=payload)
        response.raise_for_status()
        return response.json()["embedding"]


async def index_pdf(filename: str, file_bytes: bytes) -> dict:
    """Extract, chunk, embed, and persist a PDF in ChromaDB."""
    pages = extract_pdf_pages(file_bytes)
    chunks = chunk_pages(pages)

    ids = []
    embeddings = []
    documents = []
    metadatas = []

    for i, chunk in enumerate(chunks):
        embedding = await get_embedding(chunk["text"])
        ids.append(f"{filename}_p{chunk['page']}_c{i}")
        embeddings.append(embedding)
        documents.append(chunk["text"])
        metadatas.append({"filename": filename, "page": chunk["page"]})

    if ids:
        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

    return {
        "filename": filename,
        "pages_read": len(pages),
        "chunks_indexed": len(ids),
        "total_chunks_in_db": collection.count(),
    }


async def search_chunks(question: str, top_k: int = 3) -> list[dict]:
    """Embed the question and query ChromaDB for the closest chunks."""
    total = collection.count()
    if total == 0:
        return []

    query_vec = await get_embedding(question)
    results = collection.query(
        query_embeddings=[query_vec],
        n_results=min(top_k, total),
    )

    matches = []
    for doc, meta, distance in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        matches.append(
            {
                "filename": meta["filename"],
                "page": meta["page"],
                "text": doc,
                "score": round(1 - distance, 4),
            }
        )
    return matches