from __future__ import annotations
import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
from temporalio.client import Client
from temporalio.worker import Worker, UnsandboxedWorkflowRunner
from libs.common.config import load_config
from libs.temporal.workflows import SpawnWorkflow, DeployWorkflow
from libs.temporal import activities


async def _run(config_path: str) -> None:
    config = load_config(config_path)
    client = await Client.connect(f"{config.temporal.host}:{config.temporal.port}", namespace=config.temporal.namespace)

    worker = Worker(
        client,
        task_queue=config.temporal.task_queue,
        workflows=[SpawnWorkflow, DeployWorkflow],
        activities=[
            activities.validate_spawn,
            activities.validate_deploy,
            activities.opa_authorize,
            activities.create_agent_instance,
            activities.provision_token,
            activities.build_artifact,
            activities.eval_activity,
            activities.deploy_local,
        ],
        activity_executor=ThreadPoolExecutor(max_workers=10),
        workflow_runner=UnsandboxedWorkflowRunner(),
    )
    await worker.run()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/config.yaml")
    args = parser.parse_args()
    asyncio.run(_run(args.config))


if __name__ == "__main__":
    main()
