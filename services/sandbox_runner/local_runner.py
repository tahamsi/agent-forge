from __future__ import annotations
import subprocess
import shlex
from typing import Iterable

class LocalSandboxRunner:
    def __init__(self, allowlist: Iterable[str]):
        self.allowlist = set(allowlist)

    def run(self, command: list[str] | str, cwd: str, timeout_seconds: int) -> dict:
        if isinstance(command, str):
            argv = shlex.split(command)
        else:
            argv = command

        if not argv or argv[0] not in self.allowlist:
            return {"ok": False, "error": "command_not_allowed"}

        try:
            proc = subprocess.run(
                argv,
                cwd=cwd,
                timeout=timeout_seconds,
                capture_output=True,
                text=True,
            )
            out = proc.stdout[-4096:]
            err = proc.stderr[-4096:]
            return {"ok": proc.returncode == 0, "code": proc.returncode, "stdout": out, "stderr": err}
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "timeout"}
