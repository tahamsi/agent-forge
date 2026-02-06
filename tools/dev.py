from __future__ import annotations
import argparse
import os
import signal
import subprocess
import sys
import time
import shutil
from pathlib import Path

SERVICES = [
    ("gateway", [sys.executable, "-m", "services.gateway.main"]),
    ("orchestrator", [sys.executable, "-m", "services.orchestrator.main"]),
    ("deploy_controller", [sys.executable, "-m", "services.deploy_controller.main"]),
    ("rag", [sys.executable, "-m", "services.rag.main"]),
    ("temporal_worker", [sys.executable, "-m", "libs.temporal.worker"]),
]

DEPS = [
    ("ollama", "http://127.0.0.1:11434/api/tags"),
    ("opa", "http://127.0.0.1:8181/v1/version"),
    ("qdrant", "http://127.0.0.1:6333/readyz"),
    ("temporal", "tcp://127.0.0.1:7233"),
    ("phoenix", "http://127.0.0.1:6006"),
]


def _ensure_config(path: str) -> None:
    cfg = Path(path)
    if cfg.exists():
        return
    cfg.parent.mkdir(parents=True, exist_ok=True)
    example = Path("config/config.example.yaml")
    if example.exists():
        cfg.write_text(example.read_text())
        print(f"Created {cfg}")
    else:
        print("Missing config/config.example.yaml", file=sys.stderr)


def _check_http(url: str) -> bool:
    try:
        import requests
        resp = requests.get(url, timeout=1.0)
        return resp.status_code < 500
    except Exception:
        return False


def _check_tcp(host: str, port: int) -> bool:
    import socket
    try:
        with socket.create_connection((host, port), timeout=1.0):
            return True
    except Exception:
        return False


def _probe_deps() -> dict:
    status = {}
    for name, url in DEPS:
        if url.startswith("tcp://"):
            host_port = url.replace("tcp://", "")
            host, port = host_port.split(":")
            status[name] = _check_tcp(host, int(port))
        else:
            status[name] = _check_http(url)
    return status


def _print_dep_status(status: dict):
    print("Dependency status:")
    for name, url in DEPS:
        ok = status.get(name, False)
        state = "ok" if ok else "missing"
        print(f"- {name}: {state} ({url})")


def _run_opa_tests() -> None:
    if not Path("./opa").exists() and not shutil.which("opa"):
        print("OPA tests skipped: opa binary not found")
        return
    try:
        cmd = ["opa", "test", "./libs/policy"]
        if Path("./opa").exists():
            cmd = ["./opa", "test", "./libs/policy"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            print("OPA tests: ok")
        else:
            print("OPA tests: failed")
            if res.stdout:
                print(res.stdout)
            if res.stderr:
                print(res.stderr)
    except Exception as exc:
        print(f"OPA tests error: {exc}")


def _start_services(config_path: str, dep_status: dict):
    procs = []
    env = os.environ.copy()
    env["PYTHONPATH"] = "."
    for name, cmd in SERVICES:
        if name in ("deploy_controller", "temporal_worker") and not dep_status.get("temporal"):
            print(f"Skipping {name}: Temporal not reachable")
            continue
        if name == "rag" and not dep_status.get("qdrant"):
            print("Skipping rag: Qdrant not reachable")
            continue
        full_cmd = cmd + ["--config", config_path]
        proc = subprocess.Popen(full_cmd, env=env)
        procs.append((name, proc))
        print(f"Started {name} (pid={proc.pid})")
    return procs


def _shutdown(procs):
    for name, proc in procs:
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
    time.sleep(1)
    for name, proc in procs:
        if proc.poll() is None:
            proc.kill()


def main() -> None:
    parser = argparse.ArgumentParser(description="Dev helper: start services + worker")
    parser.add_argument("--config", default="config/config.yaml")
    parser.add_argument("--check-deps", action="store_true")
    parser.add_argument("--opa-test", action="store_true")
    args = parser.parse_args()

    _ensure_config(args.config)
    dep_status = _probe_deps()
    _print_dep_status(dep_status)
    if args.opa_test:
        _run_opa_tests()
        return

    if args.check_deps:
        return

    procs = _start_services(args.config, dep_status)
    print("\nServices running. Press CTRL+C to stop.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping...")
        _shutdown(procs)


if __name__ == "__main__":
    main()
