from __future__ import annotations
import httpx


def get_async_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=30.0)
