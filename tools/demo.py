from __future__ import annotations
import json
import time
import requests


def main() -> None:
    base = "http://127.0.0.1:8002"

    print("Spawn...")
    spawn_payload = json.load(open("agents/examples/spawn_request.json"))
    r = requests.post(f"{base}/spawn", json=spawn_payload, timeout=10)
    print(r.status_code, r.text)
    spawn = r.json()
    workflow_id = spawn.get("workflow_id")

    if workflow_id:
        print("Spawn status...")
        time.sleep(2)
        s = requests.get(f"{base}/workflow_status/{workflow_id}", timeout=10)
        print(s.status_code, s.text)

    print("Deploy...")
    deploy_payload = json.load(open("agents/examples/deploy_request.json"))
    r = requests.post(f"{base}/deploy", json=deploy_payload, timeout=10)
    print(r.status_code, r.text)
    deploy = r.json()
    workflow_id = deploy.get("workflow_id")

    if workflow_id:
        print("Deploy status...")
        time.sleep(2)
        s = requests.get(f"{base}/workflow_status/{workflow_id}", timeout=10)
        print(s.status_code, s.text)

    print("Registry...")
    r = requests.get(f"{base}/registry", timeout=10)
    print(r.status_code, r.text)


if __name__ == "__main__":
    main()
