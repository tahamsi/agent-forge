from __future__ import annotations
from pathlib import Path
from typing import Any
import yaml
from pydantic import BaseModel

class AppConfig(BaseModel):
    env: str
    data_dir: str
    use_systemd: bool
    allowlist_commands: list[str]

class OllamaConfig(BaseModel):
    base_url: str
    model: str

class OPAConfig(BaseModel):
    base_url: str
    policy_path: str

class QdrantConfig(BaseModel):
    url: str
    collection: str

class TemporalConfig(BaseModel):
    host: str
    port: int
    namespace: str
    task_queue: str

class TelemetryConfig(BaseModel):
    service_namespace: str
    otlp_endpoint: str
    use_phoenix: bool

class SecurityCaps(BaseModel):
    max_spawn_depth: int
    max_agents_per_root: int
    max_tokens: int
    max_seconds: int
    max_usd: float

class SecurityConfig(BaseModel):
    jwt_secret: str
    jwt_issuer: str
    jwt_audience: str
    caps: SecurityCaps
    eval_threshold: float
    blacklisted_templates: list[str]

class Config(BaseModel):
    app: AppConfig
    ollama: OllamaConfig
    opa: OPAConfig
    qdrant: QdrantConfig
    temporal: TemporalConfig
    telemetry: TelemetryConfig
    security: SecurityConfig


def load_config(path: str | Path) -> Config:
    data = yaml.safe_load(Path(path).read_text())
    return Config.model_validate(data)
