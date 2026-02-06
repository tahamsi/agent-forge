from __future__ import annotations
import argparse
from fastapi import FastAPI
from qdrant_client import QdrantClient
from qdrant_client.http.models import VectorParams, Distance, PointStruct, SearchRequest
import os
import warnings
import logging
from libs.common.config import load_config
from libs.telemetry.init import init_telemetry, instrument_fastapi

app = FastAPI()

@app.post("/ingest")
async def ingest(payload: dict):
    texts = payload.get("texts", [])
    ids = payload.get("ids", list(range(len(texts))))
    model = app.state.embed_model
    vectors = model.encode(texts).tolist()
    points = [PointStruct(id=i, vector=v, payload={"text": t}) for i, v, t in zip(ids, vectors, texts)]
    app.state.qdrant.upsert(collection_name=app.state.collection, points=points)
    return {"ingested": len(points)}


@app.post("/query")
async def query(payload: dict):
    text = payload.get("text", "")
    model = app.state.embed_model
    vector = model.encode([text])[0].tolist()
    client = app.state.qdrant
    # Use raw HTTP search to avoid fastembed query requirements.
    res = client.http.search_api.search_points(
        collection_name=app.state.collection,
        search_request=SearchRequest(vector=vector, limit=5, with_payload=True),
    ).result
    return {"matches": [r.payload for r in res]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/config.yaml")
    args = parser.parse_args()
    config = load_config(args.config)

    # Mirror HF_TOKEN to the env var HF Hub prefers
    if os.environ.get("HF_TOKEN") and not os.environ.get("HUGGINGFACE_HUB_TOKEN"):
        os.environ["HUGGINGFACE_HUB_TOKEN"] = os.environ["HF_TOKEN"]

    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    logging.getLogger("sentence_transformers").setLevel(logging.ERROR)
    logging.getLogger("transformers").setLevel(logging.ERROR)
    logging.getLogger("huggingface_hub").setLevel(logging.ERROR)
    logging.getLogger("huggingface_hub.utils._http").setLevel(logging.ERROR)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("opentelemetry").setLevel(logging.WARNING)
    warnings.filterwarnings("ignore", message=".*Qdrant client version.*")
    warnings.filterwarnings("ignore", message=".*unauthenticated.*HF Hub.*")
    warnings.filterwarnings("ignore", message=".*UNEXPECTED.*")

    init_telemetry("rag", config.telemetry.otlp_endpoint if config.telemetry.use_phoenix else None)
    instrument_fastapi(app)

    qdrant = QdrantClient(url=config.qdrant.url, check_compatibility=False)
    collection = config.qdrant.collection
    if collection not in [c.name for c in qdrant.get_collections().collections]:
        qdrant.create_collection(collection, vectors_config=VectorParams(size=384, distance=Distance.COSINE))

    app.state.qdrant = qdrant
    app.state.collection = collection
    from sentence_transformers import SentenceTransformer
    app.state.embed_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)


if __name__ == "__main__":
    main()
