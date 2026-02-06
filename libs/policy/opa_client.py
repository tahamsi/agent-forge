from __future__ import annotations
from typing import Any
import httpx


def authorize(opa_base: str, policy_path: str, payload: dict) -> tuple[bool, dict]:
    url = f"{opa_base}{policy_path}"
    with httpx.Client(timeout=10.0) as client:
        resp = client.post(url, json={"input": payload})
        resp.raise_for_status()
        data = resp.json()
    result = data.get("result", False)
    return bool(result), data
