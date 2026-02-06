from __future__ import annotations
from services.sandbox_runner.interface import SandboxRunner

class FirecrackerSandboxRunner(SandboxRunner):
    def run(self, command: list[str], cwd: str, timeout_seconds: int) -> dict:
        # TODO: integrate Firecracker microVM orchestration
        return {"ok": False, "error": "not_implemented"}
