from __future__ import annotations
from langgraph.graph import StateGraph, END
from typing import TypedDict
from libs.common.http import get_async_client

class OrchestratorState(TypedDict):
    objective: str
    plan: str
    spawn_request: dict | None
    deploy_request: dict | None
    result: dict | None


async def plan_node(state: OrchestratorState) -> OrchestratorState:
    # TODO: call LLM planner
    state["plan"] = f"Plan for: {state['objective']}"
    return state


async def decide_spawn_node(state: OrchestratorState) -> OrchestratorState:
    # TODO: real decisioning
    return state


async def request_spawn_node(state: OrchestratorState) -> OrchestratorState:
    if not state.get("spawn_request"):
        return state
    async with get_async_client() as client:
        resp = await client.post("http://127.0.0.1:8002/spawn", json=state["spawn_request"])
        state["result"] = resp.json()
    return state


async def request_deploy_node(state: OrchestratorState) -> OrchestratorState:
    if not state.get("deploy_request"):
        return state
    async with get_async_client() as client:
        resp = await client.post("http://127.0.0.1:8002/deploy", json=state["deploy_request"])
        state["result"] = resp.json()
    return state


def build_graph():
    graph = StateGraph(OrchestratorState)
    graph.add_node("plan", plan_node)
    graph.add_node("decide_spawn", decide_spawn_node)
    graph.add_node("request_spawn", request_spawn_node)
    graph.add_node("request_deploy", request_deploy_node)

    graph.set_entry_point("plan")
    graph.add_edge("plan", "decide_spawn")
    graph.add_edge("decide_spawn", "request_spawn")
    graph.add_edge("request_spawn", "request_deploy")
    graph.add_edge("request_deploy", END)

    return graph.compile()
