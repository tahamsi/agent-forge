from __future__ import annotations
import json
import os
import shlex
import sys
import platform
import subprocess
from pathlib import Path
from typing import Any
import yaml
from temporalio import activity
from libs.common.config import Config
from libs.common.jwt_tokens import create_capability_token
from libs.policy.opa_client import authorize
from services.sandbox_runner.local_runner import LocalSandboxRunner


def _load_registry(data_dir: Path) -> dict:
    registry_path = data_dir / "registry.json"
    if registry_path.exists():
        return json.loads(registry_path.read_text())
    return {"instances": {}}


def _write_registry(data_dir: Path, registry: dict) -> None:
    registry_path = data_dir / "registry.json"
    registry_path.write_text(json.dumps(registry, indent=2))


def _resolve_template(template_id: str) -> dict:
    tmpl_path = Path("./agents/templates") / f"{template_id}.yaml"
    if not tmpl_path.exists():
        # Fallback to generic template file name
        tmpl_path = Path("./agents/templates/agent_template.yaml")
    if tmpl_path.exists():
        return yaml.safe_load(tmpl_path.read_text())
    return {"id": template_id, "entrypoint": f"{sys.executable} -m agents.examples.doc_rag_agent"}


@activity.defn
def validate_spawn(request: dict) -> dict:
    return {"ok": True, "request": request}


@activity.defn
def validate_deploy(request: dict) -> dict:
    return {"ok": True, "request": request}


@activity.defn
def opa_authorize(action: str, request: dict, config: Config) -> dict:
    allowed, data = authorize(config.opa.base_url, config.opa.policy_path, {
        "action": action,
        "request": request,
        "config": config.model_dump(),
    })
    return {"allowed": allowed, "raw": data}


@activity.defn
def create_agent_instance(request: dict, config: Config) -> dict:
    data_dir = Path(config.app.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    registry = _load_registry(data_dir)

    instance_id = request.get("request_id")
    registry["instances"][instance_id] = {
        "template_id": request.get("template_id"),
        "status": "created",
        "ports": [],
        "logs": [],
    }
    _write_registry(data_dir, registry)
    return {"agent_instance_id": instance_id}


@activity.defn
def provision_token(request: dict, config: Config) -> dict:
    subject = request.get("request_id")
    token = create_capability_token(
        config.security.jwt_secret,
        config.security.jwt_issuer,
        config.security.jwt_audience,
        subject,
        scopes=["spawn", "deploy"],
        ttl_seconds=request.get("ttl_seconds", 3600),
    )
    return {"token": token}


@activity.defn
def build_artifact(request: dict, config: Config) -> dict:
    data_dir = Path(config.app.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    artifact_dir = data_dir / "artifacts" / request["agent_instance_id"]
    artifact_dir.mkdir(parents=True, exist_ok=True)

    template_id = request.get("template_id", "")
    if not template_id:
        registry = _load_registry(data_dir)
        inst = registry.get("instances", {}).get(request["agent_instance_id"], {})
        template_id = inst.get("template_id", "")
    template = _resolve_template(template_id)

    port = request.get("port")
    if port is None:
        port = template.get("defaults", {}).get("port", 9010)
    runtime = {
        "agent_instance_id": request["agent_instance_id"],
        "template_id": template_id,
        "entrypoint": template.get("entrypoint"),
        "env": request.get("environment", "local"),
        "port": port,
    }

    (artifact_dir / "config.json").write_text(json.dumps(request, indent=2))
    (artifact_dir / "runtime.json").write_text(json.dumps(runtime, indent=2))
    return {"artifact_path": str(artifact_dir), "entrypoint": runtime["entrypoint"], "port": port}


@activity.defn
def eval_activity(request: dict, config: Config) -> dict:
    runner = LocalSandboxRunner(config.app.allowlist_commands)
    report = []
    score = 0.8

    # Schema lint placeholder
    report.append("schema_ok")

    # Optional unit test command
    cmd = request.get("eval_command")
    if cmd:
        res = runner.run(cmd, cwd=".", timeout_seconds=30)
        report.append({"eval_command": res})

    return {"eval_score": score, "report": report}


def _deploy_systemd(instance_id: str, entrypoint: str, data_dir: Path, port: int) -> dict:
    user_dir = Path.home() / ".config/systemd/user"
    user_dir.mkdir(parents=True, exist_ok=True)
    unit_path = user_dir / f"agent-{instance_id}.service"

    logs_dir = data_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    stdout_path = logs_dir / f"{instance_id}.out.log"
    stderr_path = logs_dir / f"{instance_id}.err.log"

    unit = f"""
[Unit]
Description=Agent Forge instance {instance_id}

[Service]
ExecStart={entrypoint}
WorkingDirectory={Path.cwd()}
Environment=PORT={port}
Restart=on-failure
StandardOutput=append:{stdout_path}
StandardError=append:{stderr_path}

[Install]
WantedBy=default.target
""".strip()

    unit_path.write_text(unit)
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    res = subprocess.run(["systemctl", "--user", "enable", "--now", unit_path.name], capture_output=True, text=True)

    return {"ok": res.returncode == 0, "stdout": res.stdout[-2048:], "stderr": res.stderr[-2048:], "unit": str(unit_path)}


def _deploy_subprocess(instance_id: str, entrypoint: str, data_dir: Path, port: int) -> dict:
    logs_dir = data_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    stdout_path = logs_dir / f"{instance_id}.out.log"
    stderr_path = logs_dir / f"{instance_id}.err.log"

    env = os.environ.copy()
    env["PORT"] = str(port)
    with open(stdout_path, "a") as out, open(stderr_path, "a") as err:
        proc = subprocess.Popen(shlex.split(entrypoint), stdout=out, stderr=err, cwd=Path.cwd(), env=env)
    return {"ok": True, "pid": proc.pid, "stdout": str(stdout_path), "stderr": str(stderr_path)}


@activity.defn
def deploy_local(request: dict, config: Config) -> dict:
    data_dir = Path(config.app.data_dir)
    registry = _load_registry(data_dir)

    instance_id = request["agent_instance_id"]
    inst = registry.get("instances", {}).get(instance_id, {})
    template_id = request.get("template_id") or inst.get("template_id") or ""
    template = _resolve_template(template_id)
    entrypoint = request.get("entrypoint") or template.get("entrypoint") or inst.get("entrypoint") or "python -m agents.examples.doc_rag_agent"
    if entrypoint.startswith("python "):
        entrypoint = f"{sys.executable}{entrypoint[6:]}"
    elif entrypoint.startswith("python3 "):
        entrypoint = f"{sys.executable}{entrypoint[7:]}"
    port = request.get("port")
    if port is None:
        port = template.get("defaults", {}).get("port", 9010)
    if port is None:
        port = (inst.get("ports") or [None])[0] or 9010

    status = {"status": "running"}
    if config.app.use_systemd and platform.system().lower() == "linux":
        status["deployment"] = _deploy_systemd(instance_id, entrypoint, data_dir, int(port))
    else:
        status["deployment"] = _deploy_subprocess(instance_id, entrypoint, data_dir, int(port))

    inst = registry["instances"].get(instance_id, {})
    inst["status"] = "running"
    inst["entrypoint"] = entrypoint
    inst["deployment"] = status["deployment"]
    inst["ports"] = [int(port)]
    registry["instances"][instance_id] = inst
    _write_registry(data_dir, registry)

    return status
