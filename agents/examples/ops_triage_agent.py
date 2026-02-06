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
    <title>Ops Triage Agent</title>
    <style>
      body { font-family: Arial, sans-serif; margin: 24px; }
      textarea { width: 100%; height: 120px; }
      pre { background: #f6f6f6; padding: 12px; }
      button { padding: 8px 12px; }
    </style>
  </head>
  <body>
    <h2>Ops Triage Agent</h2>
    <p>POST /triage with JSON {"issue": "..."}.</p>
    <textarea id="issue">Deploy failed with timeout</textarea><br><br>
    <button onclick="run()">Triage</button>
    <h3>Response</h3>
    <pre id="out">-</pre>
    <script>
      async function run() {
        const issue = document.getElementById("issue").value;
        const res = await fetch("/triage", {
          method: "POST",
          headers: {"content-type":"application/json"},
          body: JSON.stringify({issue, severity:"high", context:{service:"gateway"}})
        });
        const text = await res.text();
        try {
          const data = JSON.parse(text);
          document.getElementById("out").textContent = JSON.stringify(data, null, 2);
        } catch (e) {
          document.getElementById("out").textContent = text;
        }
      }
    </script>
  </body>
</html>
""".strip()

@app.get("/health")
def health():
    return {"status": "ok", "agent": "ops-triage-agent"}

@app.post("/triage")
async def triage(payload: dict):
    issue = (payload.get("issue") or "").strip()
    if not issue:
        return {"error": "issue is required"}
    severity = payload.get("severity", "medium")
    context: Any = payload.get("context", {})

    ollama_url = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
    model = os.environ.get("OLLAMA_MODEL", "mistral")

    system = "You are an ops triage assistant. Return JSON with fields priority (P0-P3), summary, and next_steps (list)."
    user = f"Issue: {issue}\nSeverity: {severity}\nContext: {context}"
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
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
            return {"error": f"ollama_error {resp.status_code}"}
        try:
            data = resp.json()
        except Exception:
            lines = [l for l in resp.text.splitlines() if l.strip()]
            if not lines:
                return {"error": "ollama_empty_response"}
            data = json.loads(lines[-1])
        content = (data.get("message", {}) or {}).get("content", "") or ""
        try:
            parsed = json.loads(content)
            return parsed if isinstance(parsed, dict) else {"result": parsed}
        except Exception:
            return {"result": content}

def main():
    port = int(os.environ.get("PORT", "9011"))
    uvicorn.run(app, host="0.0.0.0", port=port)

if __name__ == "__main__":
    main()
