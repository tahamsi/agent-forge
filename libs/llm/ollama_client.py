from __future__ import annotations
import argparse
from typing import Any
import httpx


def _normalize_response(data: dict) -> dict:
    message = data.get("message", {})
    return {
        "id": data.get("id"),
        "model": data.get("model"),
        "created_at": data.get("created_at"),
        "message": message,
        "done": data.get("done", True),
        "usage": data.get("usage", {}),
    }


async def chat(messages: list[dict], model: str, temperature: float, max_tokens: int, tools: list[dict] | None = None, tool_choice: str | None = None, metadata: dict | None = None, base_url: str = "http://127.0.0.1:11434") -> dict:
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "options": {"temperature": temperature, "num_predict": max_tokens},
    }
    if tools is not None:
        payload["tools"] = tools
    if tool_choice is not None:
        payload["tool_choice"] = tool_choice
    if metadata is not None:
        payload["metadata"] = metadata

    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(f"{base_url}/api/chat", json=payload)
        resp.raise_for_status()
        return _normalize_response(resp.json())


def health_check(base_url: str = "http://127.0.0.1:11434") -> bool:
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(f"{base_url}/api/tags")
        return resp.status_code == 200


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--health", action="store_true")
    parser.add_argument("--base-url", default="http://127.0.0.1:11434")
    args = parser.parse_args()

    if args.health:
        ok = health_check(args.base_url)
        print("ok" if ok else "fail")


if __name__ == "__main__":
    main()
