from pathlib import Path

import yaml


def test_api_listens_on_all_container_interfaces():
    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    assert "--host" in dockerfile
    assert '"0.0.0.0"' in dockerfile
    assert '"127.0.0.1"' not in dockerfile


def test_dashboard_uses_api_service_dns():
    compose = yaml.safe_load(Path("docker-compose.yml").read_text(encoding="utf-8"))
    environment = compose["services"]["dashboard"]["environment"]
    assert environment["STORE_API_URL"].rstrip("/") == "http://api:8000"
