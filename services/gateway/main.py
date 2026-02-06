from __future__ import annotations
import argparse
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from libs.common.config import load_config
from libs.telemetry.init import init_telemetry, instrument_fastapi
from libs.common.http import get_async_client

app = FastAPI()

@app.get("/")
def ui_root():
    ui_path = Path(__file__).parent / "ui" / "index.html"
    return FileResponse(ui_path)

@app.get("/ui")
def ui():
    ui_path = Path(__file__).parent / "ui" / "index.html"
    return FileResponse(ui_path)

@app.post("/objective")
async def submit_objective(payload: dict):
    # Forward to orchestrator
    async with get_async_client() as client:
        resp = await client.post("http://127.0.0.1:8001/run", json=payload)
        return resp.json()


@app.post("/spawn")
async def spawn_proxy(payload: dict):
    async with get_async_client() as client:
        resp = await client.post("http://127.0.0.1:8002/spawn", json=payload)
        return resp.json()


@app.post("/deploy")
async def deploy_proxy(payload: dict):
    async with get_async_client() as client:
        resp = await client.post("http://127.0.0.1:8002/deploy", json=payload)
        return resp.json()


@app.get("/registry")
async def registry_proxy():
    async with get_async_client() as client:
        resp = await client.get("http://127.0.0.1:8002/registry")
        return resp.json()


@app.get("/workflow_status/{workflow_id}")
async def workflow_status_proxy(workflow_id: str):
    async with get_async_client() as client:
        resp = await client.get(f"http://127.0.0.1:8002/workflow_status/{workflow_id}")
        return resp.json()


@app.post("/agent/stop/{agent_instance_id}")
async def stop_agent_proxy(agent_instance_id: str):
    async with get_async_client() as client:
        resp = await client.post(f"http://127.0.0.1:8002/agent/stop/{agent_instance_id}")
        return resp.json()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/config.yaml")
    args = parser.parse_args()
    config = load_config(args.config)
    init_telemetry("gateway", config.telemetry.otlp_endpoint if config.telemetry.use_phoenix else None)
    instrument_fastapi(app)

    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
