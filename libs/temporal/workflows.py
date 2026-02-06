from __future__ import annotations
from datetime import timedelta
from temporalio import workflow

@workflow.defn
class SpawnWorkflow:
    @workflow.run
    async def run(self, payload: dict) -> dict:
        request = payload["request"]
        config = payload["config"]
        await workflow.execute_activity("validate_spawn", request, schedule_to_close_timeout=timedelta(seconds=30))
        auth = await workflow.execute_activity(
            "opa_authorize",
            args=["spawn", request, config],
            schedule_to_close_timeout=timedelta(seconds=30),
        )
        if not auth["allowed"]:
            return {"status": "denied", "reason": "OPA policy"}
        created = await workflow.execute_activity(
            "create_agent_instance",
            args=[request, config],
            schedule_to_close_timeout=timedelta(seconds=30),
        )
        token = await workflow.execute_activity(
            "provision_token",
            args=[request, config],
            schedule_to_close_timeout=timedelta(seconds=30),
        )
        return {"status": "approved", **created, **token}

@workflow.defn
class DeployWorkflow:
    @workflow.run
    async def run(self, payload: dict) -> dict:
        request = payload["request"]
        config = payload["config"]
        await workflow.execute_activity("validate_deploy", request, schedule_to_close_timeout=timedelta(seconds=30))
        auth = await workflow.execute_activity(
            "opa_authorize",
            args=["deploy", request, config],
            schedule_to_close_timeout=timedelta(seconds=30),
        )
        if not auth["allowed"]:
            return {"status": "denied", "reason": "OPA policy"}
        artifact = await workflow.execute_activity(
            "build_artifact",
            args=[request, config],
            schedule_to_close_timeout=timedelta(seconds=30),
        )
        eval_res = await workflow.execute_activity(
            "eval_activity",
            args=[request, config],
            schedule_to_close_timeout=timedelta(seconds=300),
        )
        if eval_res["eval_score"] < request.get("required_eval_score", 0.7):
            return {"status": "failed", "reason": "eval_failed", "eval": eval_res}
        deployed = await workflow.execute_activity(
            "deploy_local",
            args=[request, config],
            schedule_to_close_timeout=timedelta(seconds=60),
        )
        return {"status": "succeeded", **artifact, **eval_res, **deployed}
