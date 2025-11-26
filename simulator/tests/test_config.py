from __future__ import annotations

import os

import pytest

from smartfleet_sim.config import Config


def _set_base_env(monkeypatch: pytest.MonkeyPatch, **overrides: str) -> None:
    values = {
        "MQTT_PORT": "1883",
        "MIN_SPEED_KMH": "10",
        "MAX_SPEED_KMH": "60",
        "ROUTE_MIN_STOPS": "2",
        "ROUTE_MAX_STOPS": "3",
        "ROUTE_WAYPOINT_CAP": "3",
        "PUBLISH_INTERVAL_SECONDS": "1.0",
        "PUBLISH_JITTER_SECONDS": "0.2",
        "VEHICLE_COUNT": "2",
        "IDLE_PROBABILITY": "0.1",
        "MANUAL_ROUTE_SNAP_TOLERANCE_M": "25",
        "PUBLISH_WORKERS": "2",
    }
    values.update(overrides)
    for key, value in values.items():
        monkeypatch.setenv(key, value)


def test_config_from_env_happy_path(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_base_env(monkeypatch)

    config = Config.from_env()

    assert config.mqtt_port == 1883
    assert config.min_speed_kmh == 10.0
    assert config.max_speed_kmh == 60.0
    assert config.min_route_stops == 2
    assert config.max_route_stops == 3
    assert config.publish_interval == 1.0
    assert config.publish_jitter == 0.2
    assert config.vehicle_count == 2
    assert config.fleet_workers == 2


def test_config_rejects_invalid_jitter(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_base_env(monkeypatch, PUBLISH_JITTER_SECONDS="0.6")

    with pytest.raises(RuntimeError):
        Config.from_env()


def test_config_requires_max_speed_over_min(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_base_env(monkeypatch, MIN_SPEED_KMH="30", MAX_SPEED_KMH="30")

    with pytest.raises(RuntimeError):
        Config.from_env()


def test_config_missing_required_env(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_base_env(monkeypatch)
    monkeypatch.delenv("MQTT_PORT", raising=False)

    with pytest.raises(RuntimeError):
        Config.from_env()
