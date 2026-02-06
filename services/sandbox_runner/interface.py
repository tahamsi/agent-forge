from __future__ import annotations
from typing import Protocol

class SandboxRunner(Protocol):
    def run(self, command: list[str], cwd: str, timeout_seconds: int) -> dict:
        ...
