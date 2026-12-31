from pathlib import Path

import yaml


def test_api_and_dashboard_can_reach_each_other():
    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    assert "--host" in dockerfile
    assert '"0.0.0.0"' in dockerfile
    assert '"127.0.0.1"' not in dockerfile

    compose = yaml.safe_load(Path("docker-compose.yml").read_text(encoding="utf-8"))
    environment = compose["services"]["dashboard"]["environment"]
    assert environment["STORE_API_URL"].rstrip("/") == "http://api:8000"
