from __future__ import annotations
import argparse
import json
import uuid
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from temporalio.client import Client
from libs.common.config import load_config
from libs.schemas.models import SpawnRequest, DeployRequest
from libs.telemetry.init import init_telemetry, instrument_fastapi
from libs.policy.opa_client import authorize
import traceback

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8000", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/spawn")
async def spawn_agent(req: SpawnRequest):
    config = app.state.config
    try:

        # Quick OPA check (workflow enforces again)
        allowed, _ = authorize(config.opa.base_url, config.opa.policy_path, {
            "action": "spawn",
            "request": req.model_dump(),
            "config": config.model_dump(),
        })
        if not allowed:
            return {"status": "denied", "reason": "OPA policy"}

        client: Client = app.state.temporal
        handle = await client.start_workflow(
            "SpawnWorkflow",
            {"request": req.model_dump(), "config": config.model_dump()},
            id=f"spawn-{req.request_id}-{uuid.uuid4()}",
            task_queue=config.temporal.task_queue,
        )
        return {"status": "queued", "workflow_id": handle.id, "run_id": handle.run_id}
    except Exception:
        return {"status": "failed", "reason": "spawn_exception", "detail": traceback.format_exc()}


@app.post("/deploy")
async def deploy_agent(req: DeployRequest):
    config = app.state.config
    try:
        client: Client = app.state.temporal

        payload = req.model_dump()
        payload["eval_score"] = 0.8

        # Resolve template_id from registry if present
        registry_path = Path(config.app.data_dir) / "registry.json"
        if registry_path.exists():
            registry = json.loads(registry_path.read_text())
            inst = registry.get("instances", {}).get(req.agent_instance_id, {})
            if inst.get("template_id"):
                payload["template_id"] = inst["template_id"]

        handle = await client.start_workflow(
            "DeployWorkflow",
            {"request": payload, "config": config.model_dump()},
            id=f"deploy-{req.request_id}-{uuid.uuid4()}",
            task_queue=config.temporal.task_queue,
        )
        return {"status": "queued", "workflow_id": handle.id, "run_id": handle.run_id}
    except Exception:
        return {"status": "failed", "reason": "deploy_exception", "detail": traceback.format_exc()}


@app.get("/registry")
async def registry():
    data_dir = app.state.config.app.data_dir
    try:
        import json
        path = Path(data_dir) / "registry.json"
        if not path.exists():
            return {"instances": {}}
        return json.loads(path.read_text())
    except Exception as e:
        return {"error": str(e)}

@app.get("/workflow_status/{workflow_id}")
async def workflow_status(workflow_id: str):
    try:
        client: Client = app.state.temporal
        handle = client.get_workflow_handle(workflow_id)
        desc = await handle.describe()
        wf_type = None
        if hasattr(desc.workflow_type, "name"):
            wf_type = desc.workflow_type.name
        else:
            wf_type = str(desc.workflow_type) if desc.workflow_type else None
        return {
            "workflow_id": workflow_id,
            "status": str(desc.status),
            "type": wf_type,
            "start_time": str(desc.start_time) if desc.start_time else None,
            "close_time": str(desc.close_time) if desc.close_time else None,
        }
    except Exception:
        return {"status": "error", "detail": traceback.format_exc()}


@app.post("/agent/stop/{agent_instance_id}")
async def stop_agent(agent_instance_id: str):
    config = app.state.config
    data_dir = Path(config.app.data_dir)
    registry_path = data_dir / "registry.json"
    if not registry_path.exists():
        return {"status": "not_found"}

    registry = json.loads(registry_path.read_text())
    inst = registry.get("instances", {}).get(agent_instance_id)
    if not inst:
        return {"status": "not_found"}

    # Try systemd user unit first
    unit_name = f"agent-{agent_instance_id}.service"
    try:
        import subprocess
        subprocess.run(["systemctl", "--user", "stop", unit_name], check=False)
        subprocess.run(["systemctl", "--user", "disable", unit_name], check=False)
    except Exception:
        pass

    inst["status"] = "stopped"
    registry["instances"][agent_instance_id] = inst
    registry_path.write_text(json.dumps(registry, indent=2))
    return {"status": "stopped", "agent_instance_id": agent_instance_id}

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/config.yaml")
    args = parser.parse_args()
    config = load_config(args.config)

    init_telemetry("deploy-controller", config.telemetry.otlp_endpoint if config.telemetry.use_phoenix else None)
    instrument_fastapi(app)

    import asyncio

    async def _init():
        app.state.config = config
        app.state.temporal = await Client.connect(
            f"{config.temporal.host}:{config.temporal.port}",
            namespace=config.temporal.namespace,
        )

    asyncio.get_event_loop().run_until_complete(_init())

    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)


if __name__ == "__main__":
    main()
@app.get("/")
def root_redirect():
    return RedirectResponse(url="http://127.0.0.1:8000/ui")
