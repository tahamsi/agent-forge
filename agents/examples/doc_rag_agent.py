from __future__ import annotations
import json
import os
from typing import Any
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import httpx
import uvicorn

app = FastAPI()

@app.get("/", response_class=HTMLResponse)
def ui():
    return """
<!doctype html>
<html>
  <head>
    <meta charset="utf-8">
    <title>Doc RAG Agent</title>
    <style>
      body { font-family: Arial, sans-serif; margin: 24px; }
      textarea { width: 100%; height: 120px; }
      pre { background: #f6f6f6; padding: 12px; }
      button { padding: 8px 12px; }
    </style>
  </head>
  <body>
    <h2>Doc RAG Agent</h2>
    <p>POST /query with JSON {"query": "..."}.</p>
    <textarea id="q">What is this platform?</textarea><br><br>
    <button onclick="run()">Query</button>
    <h3>Response</h3>
    <pre id="out">-</pre>
    <h3>Snippets</h3>
    <pre id="snips">-</pre>
    <script>
      async function run() {
        const query = document.getElementById("q").value;
        const res = await fetch("/query", {
          method: "POST",
          headers: {"content-type":"application/json"},
          body: JSON.stringify({query})
        });
        const data = await res.json();
        document.getElementById("out").textContent = data.answer || "";
        const snips = Array.isArray(data.snippets) ? data.snippets.join("\\n\\n---\\n\\n") : "";
        document.getElementById("snips").textContent = snips || "-";
      }
    </script>
  </body>
</html>
""".strip()

@app.get("/health")
def health():
    return {"status": "ok", "agent": "doc-rag-agent"}

@app.post("/query")
async def query(payload: dict):
    q = (payload.get("query") or "").strip()
    if not q:
        return {"answer": "", "error": "query is required"}

    rag_url = os.environ.get("RAG_URL", "http://127.0.0.1:8003")
    ollama_url = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
    model = os.environ.get("OLLAMA_MODEL", "mistral")

    matches: list[dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            r = await client.post(f"{rag_url}/query", json={"text": q})
            if r.status_code == 200:
                matches = r.json().get("matches", [])
        except Exception:
            matches = []

    snippets = [m.get("text", "") for m in matches if isinstance(m, dict) and m.get("text")]
    context = "\n\n".join(snippets[:4])
    if not context:
        context = "No matching context found."

    system = "You are a concise assistant. Answer in 2-4 sentences. Use the provided context. If context is insufficient, say so briefly."
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {q}"},
    ]

    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            f"{ollama_url}/api/chat",
            json={
                "model": model,
                "messages": messages,
                "options": {"temperature": 0.2, "num_predict": 256},
                "stream": False,
            },
        )
        if resp.status_code != 200:
            return {"answer": "", "error": f"ollama_error {resp.status_code}", "context": context}
        try:
            data = resp.json()
        except Exception:
            lines = [l for l in resp.text.splitlines() if l.strip()]
            if not lines:
                return {"answer": "", "error": "ollama_empty_response", "context": context}
            data = json.loads(lines[-1])
        return {"answer": data.get("message", {}).get("content", ""), "snippets": snippets[:4]}

def main():
    port = int(os.environ.get("PORT", "9010"))
    uvicorn.run(app, host="0.0.0.0", port=port)

if __name__ == "__main__":
    main()
