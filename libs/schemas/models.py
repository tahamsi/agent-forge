from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field

class Budget(BaseModel):
    max_tokens: int
    max_seconds: int
    max_usd: float
    max_children: int
    max_depth: int

class SpawnRequest(BaseModel):
    request_id: str
    parent_task_id: str
    requested_by: Literal["user", "agent"]
    purpose: str
    justification: str
    template_id: str
    tools_needed: list[str]
    constraints: list[str]
    budget: Budget
    success_criteria: list[str]
    eval_plan: str
    ttl_seconds: int

class DeployRequest(BaseModel):
    request_id: str
    agent_instance_id: str
    environment: Literal["sandbox", "local"]
    rollout: Literal["direct", "restart"]
    required_eval_score: float
    rollback_plan: str

class ResultEnvelope(BaseModel):
    status: Literal["approved", "denied", "queued", "running", "failed", "succeeded"]
    reason: Optional[str] = None
    artifacts: Optional[dict] = None
    metrics: Optional[dict] = None
    trace_id: Optional[str] = None
