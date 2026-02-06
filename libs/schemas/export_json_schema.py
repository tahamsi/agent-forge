from __future__ import annotations
import json
from pathlib import Path
from libs.schemas.models import SpawnRequest, DeployRequest, ResultEnvelope

out = {
    "SpawnRequest": SpawnRequest.model_json_schema(),
    "DeployRequest": DeployRequest.model_json_schema(),
    "ResultEnvelope": ResultEnvelope.model_json_schema(),
}

Path("./libs/schemas/schemas.json").write_text(json.dumps(out, indent=2))
