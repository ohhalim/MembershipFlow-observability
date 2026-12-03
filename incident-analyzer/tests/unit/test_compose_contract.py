from __future__ import annotations

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]

LONG_RUNNING_SERVICES = (
    "mysql",
    "incident-api",
    "incident-worker",
    "loki",
    "prometheus",
    "grafana",
)


def _compose() -> str:
    return (PROJECT_ROOT / "docker-compose.yml").read_text()


def _service_block(compose: str, name: str) -> str:
    services = re.split(r"^services:\n", compose, maxsplit=1, flags=re.MULTILINE)[1]
    services = re.split(r"^networks:\n", services, maxsplit=1, flags=re.MULTILINE)[0]
    match = re.search(
        rf"^  {re.escape(name)}:\n(.*?)(?=^  [a-z][a-z0-9-]*:\n|\Z)",
        services,
        flags=re.DOTALL | re.MULTILINE,
    )
    assert match, f"service {name} not found"
    return match.group(1)


def test_incident_worker_receives_webhook_secret() -> None:
    compose = _compose()
    worker = compose.split("  incident-worker:", maxsplit=1)[1].split(
        "  loki:", maxsplit=1
    )[0]

    assert "INCIDENT_WEBHOOK_SECRET: ${INCIDENT_WEBHOOK_SECRET}" in worker


def test_long_running_services_limit_container_log_size() -> None:
    compose = _compose()
    anchor = re.search(
        r"^x-logging: &default-logging\n((?:  .*\n)+)", compose, flags=re.MULTILINE
    )

    assert anchor, "x-logging anchor not found"
    assert "driver: json-file" in anchor.group(1)
    assert 'max-size: "10m"' in anchor.group(1)
    assert 'max-file: "3"' in anchor.group(1)
    for name in LONG_RUNNING_SERVICES:
        assert "    logging: *default-logging\n" in _service_block(compose, name), name


def test_loki_and_grafana_log_at_warn_level() -> None:
    compose = _compose()

    assert '"-log.level=warn"' in _service_block(compose, "loki")
    assert "GF_LOG_LEVEL: warn" in _service_block(compose, "grafana")
