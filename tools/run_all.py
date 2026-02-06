from __future__ import annotations
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import threading
from pathlib import Path


def _check_tcp(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=1.0):
            return True
    except Exception:
        return False


def _start_if_missing(name: str, host: str, port: int, cmd: list[str], env: dict | None = None):
    if _check_tcp(host, port):
        print(f"{name} already running on {host}:{port}")
        return None
    proc = subprocess.Popen(cmd, env=env)
    print(f"Started {name} (pid={proc.pid})")
    return proc


def _find_local_or_path(binary: str) -> str | None:
    local = Path(f"./{binary}")
    if local.exists():
        return str(local.resolve())
    found = shutil.which(binary)
    if found and Path(found).exists():
        return found
    return None


def main() -> None:
    procs: list[tuple[str, subprocess.Popen]] = []
    stop_event = threading.Event()

    # Ollama
    ollama_bin = _find_local_or_path("ollama")
    if ollama_bin:
        p = _start_if_missing("ollama", "127.0.0.1", 11434, [ollama_bin, "serve"])
        if p:
            procs.append(("ollama", p))
    else:
        print("ollama not found; skipping")

    # OPA
    opa_bin = _find_local_or_path("opa")
    opa_cmd = None
    opa_proc: subprocess.Popen | None = None
    if opa_bin:
        opa_cmd = [opa_bin, "run", "--server", "--addr", "127.0.0.1:8181", "./libs/policy"]
        p = _start_if_missing(
            "opa",
            "127.0.0.1",
            8181,
            opa_cmd,
        )
        if p:
            opa_proc = p
            procs.append(("opa", p))
    else:
        print("opa not found; skipping")

    # Qdrant
    qdrant_bin = _find_local_or_path("qdrant")
    if qdrant_bin:
        env = os.environ.copy()
        env.setdefault("QDRANT__LOG_LEVEL", "error")
        env.setdefault("RUST_LOG", "error")
        p = _start_if_missing(
            "qdrant",
            "127.0.0.1",
            6333,
            [qdrant_bin, "--config-path", "config/qdrant.yaml"],
            env=env,
        )
        if p:
            procs.append(("qdrant", p))
    else:
        print("qdrant not found; skipping")

    # Temporal dev server
    temporal_bin = _find_local_or_path("temporal")
    if temporal_bin:
        p = _start_if_missing(
            "temporal",
            "127.0.0.1",
            7233,
            [temporal_bin, "server", "start-dev"],
        )
        if p:
            procs.append(("temporal", p))
    else:
        print("temporal CLI not found; skipping")

    # Phoenix (optional)
    phoenix_env = os.environ.copy()
    phoenix_env.setdefault("PHOENIX_HOST", "127.0.0.1")
    phoenix_env.setdefault("PHOENIX_PORT", "6006")
    p = _start_if_missing(
        "phoenix",
        "127.0.0.1",
        6006,
        [sys.executable, "-m", "phoenix.server.main", "serve"],
        env=phoenix_env,
    )
    if p:
        procs.append(("phoenix", p))

    # Give deps a moment to start
    time.sleep(2)

    # Start platform services + worker
    dev_cmd = [sys.executable, "-m", "tools.dev"]
    dev = subprocess.Popen(dev_cmd)
    procs.append(("platform", dev))

    # Watch policy changes and restart OPA
    def _watch_policy():
        if not opa_cmd:
            return
        rego_dir = Path("./libs/policy")
        last_mtime = 0.0
        while not stop_event.is_set():
            mt = 0.0
            for p in rego_dir.glob("*.rego"):
                try:
                    mt = max(mt, p.stat().st_mtime)
                except FileNotFoundError:
                    pass
            if mt > last_mtime:
                last_mtime = mt
                if opa_proc and opa_proc.poll() is None:
                    print("Policy change detected: restarting OPA")
                    opa_proc.send_signal(signal.SIGINT)
                    try:
                        opa_proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        opa_proc.kill()
                new_proc = subprocess.Popen(opa_cmd)
                print(f"Restarted OPA (pid={new_proc.pid})")
                procs.append(("opa", new_proc))
            time.sleep(2)

    watcher = threading.Thread(target=_watch_policy, daemon=True)
    watcher.start()

    try:
        dev.wait()
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        for name, proc in procs:
            if proc.poll() is None:
                proc.send_signal(signal.SIGINT)
        time.sleep(1)
        for name, proc in procs:
            if proc.poll() is None:
                proc.kill()


if __name__ == "__main__":
    main()
