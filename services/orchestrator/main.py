from __future__ import annotations
import argparse
from fastapi import FastAPI
from libs.common.config import load_config
from libs.telemetry.init import init_telemetry, instrument_fastapi
from services.orchestrator.graph import build_graph

app = FastAPI()
graph = build_graph()

@app.post("/run")
async def run_graph(payload: dict):
    objective = payload.get("objective", "")
    state = {
        "objective": objective,
        "plan": "",
        "spawn_request": payload.get("spawn_request"),
        "deploy_request": payload.get("deploy_request"),
        "result": None,
    }
    return await graph.ainvoke(state)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/config.yaml")
    args = parser.parse_args()
    config = load_config(args.config)
    init_telemetry("orchestrator", config.telemetry.otlp_endpoint if config.telemetry.use_phoenix else None)
    instrument_fastapi(app)

    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)


if __name__ == "__main__":
    main()
