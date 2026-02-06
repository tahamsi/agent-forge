# Local dependency instructions (no Docker)

- Ollama: https://ollama.com/download
  - `ollama pull mistral`
  - `ollama serve`

- OPA: https://www.openpolicyagent.org/docs/latest/#running-opa
  - `./opa run --server --addr 127.0.0.1:8181 ./libs/policy`

- Qdrant: https://qdrant.tech/documentation/quickstart/
  - `./qdrant --storage-path ./data/qdrant`

- Temporalite: https://docs.temporal.io/docs/server/temporalite
  - `./temporalite start --ip 127.0.0.1 --port 7233`

- Phoenix: https://docs.arize.com/phoenix
  - `python -m phoenix.server.main --host 127.0.0.1 --port 6006`
