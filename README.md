# ResearchMate AI

A local-first, full-stack AI study and research assistant built with **React**, **FastAPI**, **Ollama**, and **ChromaDB**.

Upload PDFs, run semantic search with Retrieval-Augmented Generation (RAG), and chat with local LLMs with multi-turn session memory—no external API keys or paid subscriptions required.

---

## Architecture

ResearchMate AI is organized into four clean layers so each component can be understood, tested, and swapped independently:

```mermaid
flowchart TB
    subgraph L1["Layer 1 — Frontend (React + Vite :5173)"]
        UI["Chat & PDF Upload UI\n(Study Chat / Ask PDF Toggle)"]
    end

    subgraph L2["Layer 2 — Backend API (FastAPI :8001)"]
        API["REST Endpoints\n(/, /chat, /upload-pdf, /ask-pdf)"]
        MEM["Session Memory\n(Sliding Window: 10 msgs)"]
    end

    subgraph L3["Layer 3 — AI Processing (rag.py + Ollama :11434)"]
        LLM["Local LLM\n(qwen2.5:3b)"]
        EMB["Embeddings\n(all-minilm)"]
        CHUNK["PDF Extractor & Chunker\n(pypdf, 500 chars / 100 overlap)"]
    end

    subgraph L4["Layer 4 — Data Layer (ChromaDB)"]
        DB[("Persistent Vector DB\n(./chroma_db, cosine)")]
    end

    UI -->|"HTTP + CORS"| API
    API <--> MEM
    API -->|"Chat prompts"| LLM
    API -->|"Upload PDF"| CHUNK
    CHUNK -->|"Text chunks"| EMB
    EMB -->|"Vectors + metadata"| DB
    API -->|"Query embedding"| EMB
    EMB -->|"Top-k cosine search"| DB
    DB -->|"Relevant chunks"| LLM
    LLM -->|"Grounded reply + sources"| UI
```

---

## Features

- **Study Chat with Session Memory:** Multi-turn conversations powered by a sliding context window (`MAX_HISTORY_MESSAGES = 10`) keyed by `session_id`, plus one-click chat clearing (`DELETE /chat/{session_id}`).
- **PDF Upload & Indexing:** Extracts text page-by-page with `pypdf`, splits text into 500-character chunks with 100-character overlap, and generates vector embeddings locally via Ollama (`all-minilm`).
- **Persistent Vector Storage (RAG):** Stores chunks, page metadata, and deterministic IDs (`{filename}_p{page}_c{i}`) in a persistent ChromaDB collection (`researchmate_docs`) using cosine similarity (`hnsw:space: cosine`). Indexed documents persist across server restarts.
- **Grounded Answers with Inline Sources:** Switches seamlessly between **Study Chat** and **Ask PDF (RAG)** mode, displaying retrieved source citations with page number, cosine similarity score, and snippet preview.
- **100% Local & Private:** Runs completely on your machine using Ollama—no cloud API billing or document uploads to third-party servers.
- **Swappable Model Layer:** Switch local chat models by changing a single `MODEL_NAME` variable in `main.py` (currently `qwen2.5:3b`, upgraded from `qwen2.5:0.5b`).

---

## Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | React, Vite | Single-page UI with chat, mode toggle, PDF upload, and source previews |
| **Backend** | Python 3.12, FastAPI, Uvicorn, HTTPX | Async REST API, CORS handling, session memory, and Ollama integration |
| **AI Processing** | Ollama (`qwen2.5:3b`, `all-minilm`), `pypdf` | Local LLM generation, vector embeddings, and PDF text extraction |
| **Data Layer** | ChromaDB (`PersistentClient`) | Local persistent vector database with cosine similarity search |

---

## Project Structure

```text
ResearchMate-AI/
├── frontend/
│   ├── src/
│   │   ├── App.jsx          # Main React UI (Study Chat, Ask PDF, Upload, Sources)
│   │   └── index.css        # Clean light-mode styles
│   ├── package.json
│   └── vite.config.js
├── main.py                  # Layer 2: FastAPI server, CORS, chat & RAG endpoints
├── rag.py                   # Layer 3 & 4: PDF chunking, embeddings, ChromaDB storage
├── chroma_db/               # Local vector DB directory (auto-created, gitignored)
├── .gitignore
└── README.md
```

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Health check endpoint |
| `POST` | `/chat` | Multi-turn chat with `session_id` and sliding window (`reply`, `model`, `session_id`, `history_length`, `window_sent`) |
| `DELETE` | `/chat/{session_id}` | Clears stored conversation history for a session |
| `POST` | `/upload-pdf` | Extracts, chunks, embeds, and upserts a PDF into ChromaDB |
| `POST` | `/ask-pdf` | Queries ChromaDB via cosine similarity and generates a grounded answer with sources |

---

## Local Setup Instructions

### Prerequisites

- **Python 3.12** (Conda recommended)
- **Node.js & npm** (for the React + Vite frontend)
- **Ollama** installed and running locally

### 1. Clone the repository

```bash
git clone https://github.com/Ruhehe24/ResearchMate-AI.git
cd ResearchMate-AI
```

### 2. Pull the local Ollama models

```bash
ollama pull qwen2.5:3b
ollama pull all-minilm
```

Make sure Ollama is running locally on:

```text
http://127.0.0.1:11434
```

### 3. Set up the Python backend

Create and activate a Conda environment (using Python 3.12), then install dependencies:

```bash
conda create -n researchmate python=3.12 -y
conda activate researchmate
pip install fastapi uvicorn httpx pypdf python-multipart chromadb
```

Start the FastAPI backend:

```bash
uvicorn main:app --reload --port 8001
```

The backend runs at:

```text
http://127.0.0.1:8001
```

Interactive Swagger API docs are available at:

```text
http://127.0.0.1:8001/docs
```

### 4. Set up the React frontend

Open a second terminal, navigate to `frontend/`, install packages, and start the Vite dev server:

```bash
cd frontend
npm install
npm run dev
```

Open the app in your browser at:

```text
http://localhost:5173
```

---

## Troubleshooting

- **Localhost proxy issues (`503 Could not reach Ollama`):** If you use a system HTTP proxy (for example, `127.0.0.1:7890` for pulling models or pushing to Git), `httpx` in the backend uses `trust_env=False` so requests to `127.0.0.1:11434` bypass the proxy automatically.
- **Wrong Python environment:** Make sure `conda activate researchmate` is active before running `pip` or `uvicorn`.

---

## Roadmap

- [ ] Filter RAG queries by selected PDF (`filename` metadata filter in ChromaDB)
- [ ] Add a model switcher dropdown in the React UI
- [ ] Upgrade fixed-length chunking to sentence/paragraph-aware splitting
- [ ] Persist chat history across backend restarts (SQLite / PostgreSQL + `pgvector`)
- [ ] Support optional multi-LLM API providers alongside local Ollama
