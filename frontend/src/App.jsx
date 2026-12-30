import { useState } from "react";

const API_URL = "http://127.0.0.1:8001";

export default function App() {
  const [mode, setMode] = useState("chat"); // "chat" | "pdf"
  const [sessionId] = useState("study1");
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState("");

  async function handleUpload(event) {
    const file = event.target.files?.[0];
    if (!file) return;

    setUploadStatus(`Indexing ${file.name}...`);
    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch(`${API_URL}/upload-pdf`, {
        method: "POST",
        body: formData,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Upload failed");
      setUploadStatus(
        `Indexed ${data.filename}: ${data.pages_read} pages, ${data.chunks_indexed} chunks (${data.total_chunks_in_db} total in DB).`
      );
      setMode("pdf");
    } catch (err) {
      setUploadStatus(`Error: ${err.message}`);
    }
  }

  async function handleSend(event) {
    event.preventDefault();
    const text = input.trim();
    if (!text || loading) return;

    setMessages((prev) => [...prev, { role: "user", text, mode }]);
    setInput("");
    setLoading(true);

    try {
      const endpoint = mode === "chat" ? "/chat" : "/ask-pdf";
      const body =
        mode === "chat"
          ? { session_id: sessionId, message: text }
          : { question: text, top_k: 3 };

      const res = await fetch(`${API_URL}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Request failed");

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: mode === "chat" ? data.reply : data.answer,
          sources: data.sources || [],
          meta:
            mode === "chat"
              ? `${data.model} · history: ${data.history_length}`
              : `${data.model} · RAG`,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: `Error: ${err.message}`, sources: [] },
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function handleClear() {
    await fetch(`${API_URL}/chat/${sessionId}`, { method: "DELETE" });
    setMessages([]);
  }

  return (
    <div style={styles.page}>
      <header style={styles.header}>
        <div>
          <h1 style={styles.title}>ResearchMate AI</h1>
          <p style={styles.subtitle}>Local React + FastAPI + Ollama + ChromaDB</p>
        </div>
        <div style={styles.controls}>
          <button
            onClick={() => setMode("chat")}
            style={mode === "chat" ? styles.activeTab : styles.tab}
          >
            Study Chat
          </button>
          <button
            onClick={() => setMode("pdf")}
            style={mode === "pdf" ? styles.activeTab : styles.tab}
          >
            Ask PDF (RAG)
          </button>
          <button onClick={handleClear} style={styles.clearBtn}>
            Clear Chat
          </button>
        </div>
      </header>

      <div style={styles.uploadBar}>
        <label style={styles.uploadLabel}>
          Upload PDF
          <input
            type="file"
            accept=".pdf"
            onChange={handleUpload}
            style={{ display: "none" }}
          />
        </label>
        <span style={styles.uploadText}>
          {uploadStatus || "Upload a PDF to index it into ChromaDB."}
        </span>
      </div>

      <main style={styles.chatBox}>
        {messages.length === 0 && (
          <p style={styles.empty}>
            {mode === "chat"
              ? "Ask a machine learning question to start chatting."
              : "Ask a question about your uploaded PDF."}
          </p>
        )}

        {messages.map((msg, idx) => (
          <div
            key={idx}
            style={msg.role === "user" ? styles.userBubble : styles.botBubble}
          >
            <div style={styles.msgText}>{msg.text}</div>
            {msg.meta && <div style={styles.meta}>{msg.meta}</div>}
            {msg.sources && msg.sources.length > 0 && (
              <div style={styles.sources}>
                <strong>Sources:</strong>
                {msg.sources.map((src, i) => (
                  <div key={i} style={styles.sourceItem}>
                    Page {src.page} ({src.score}) — {src.preview}
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
        {loading && <p style={styles.empty}>Thinking...</p>}
      </main>

      <form onSubmit={handleSend} style={styles.form}>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            mode === "chat"
              ? "Explain backpropagation simply..."
              : "Ask a question about your PDF..."
          }
          style={styles.input}
        />
        <button type="submit" disabled={loading} style={styles.sendBtn}>
          Send
        </button>
      </form>
    </div>
  );
}

const styles = {
  page: {
    maxWidth: 820,
    margin: "0 auto",
    padding: "24px 16px",
    fontFamily: "system-ui, -apple-system, sans-serif",
    color: "#111827",
  },
  header: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    flexWrap: "wrap",
    gap: 12,
    marginBottom: 16,
  },
  title: { margin: 0, fontSize: 24 },
  subtitle: { margin: "4px 0 0", fontSize: 13, color: "#6b7280" },
  controls: { display: "flex", gap: 8 },
  tab: {
    padding: "8px 14px",
    borderRadius: 8,
    border: "1px solid #d1d5db",
    background: "#fff",
    cursor: "pointer",
  },
  activeTab: {
    padding: "8px 14px",
    borderRadius: 8,
    border: "1px solid #2563eb",
    background: "#2563eb",
    color: "#fff",
    cursor: "pointer",
  },
  clearBtn: {
    padding: "8px 12px",
    borderRadius: 8,
    border: "1px solid #ef4444",
    background: "#fff",
    color: "#ef4444",
    cursor: "pointer",
  },
  uploadBar: {
    display: "flex",
    alignItems: "center",
    gap: 12,
    padding: "10px 14px",
    background: "#f3f4f6",
    borderRadius: 10,
    marginBottom: 16,
  },
  uploadLabel: {
    padding: "6px 12px",
    background: "#111827",
    color: "#fff",
    borderRadius: 6,
    fontSize: 13,
    cursor: "pointer",
    whiteSpace: "nowrap",
  },
  uploadText: { fontSize: 13, color: "#374151" },
  chatBox: {
    minHeight: 360,
    maxHeight: 500,
    overflowY: "auto",
    border: "1px solid #e5e7eb",
    borderRadius: 12,
    padding: 16,
    display: "flex",
    flexDirection: "column",
    gap: 12,
    background: "#ffffff",
    marginBottom: 12,
  },
  empty: { color: "#9ca3af", fontSize: 14, textAlign: "center", margin: "auto" },
  userBubble: {
    alignSelf: "flex-end",
    maxWidth: "80%",
    background: "#2563eb",
    color: "#fff",
    padding: "10px 14px",
    borderRadius: "14px 14px 2px 14px",
  },
  botBubble: {
    alignSelf: "flex-start",
    maxWidth: "85%",
    background: "#f3f4f6",
    color: "#111827",
    padding: "10px 14px",
    borderRadius: "14px 14px 14px 2px",
  },
  msgText: { whiteSpace: "pre-wrap", lineHeight: 1.5, fontSize: 14 },
  meta: { marginTop: 6, fontSize: 11, color: "#6b7280" },
  sources: {
    marginTop: 8,
    paddingTop: 8,
    borderTop: "1px solid #d1d5db",
    fontSize: 12,
    color: "#374151",
  },
  sourceItem: { marginTop: 4 },
  form: { display: "flex", gap: 8 },
  input: {
    flex: 1,
    padding: "12px 14px",
    borderRadius: 10,
    border: "1px solid #d1d5db",
    fontSize: 14,
  },
  sendBtn: {
    padding: "12px 20px",
    borderRadius: 10,
    border: "none",
    background: "#2563eb",
    color: "#fff",
    fontWeight: 600,
    cursor: "pointer",
  },
};