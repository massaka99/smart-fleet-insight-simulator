from __future__ import annotations

import pytest

from smartfleet_sim.config import Config
from smartfleet_sim.telemetry import VehicleSimulator, is_on_bornholm


def make_config() -> Config:
    return Config(
        mqtt_host="localhost",
        mqtt_port=1883,
        mqtt_topic="fleet/telemetry",
        mqtt_command_topic="fleet/commands",
        mqtt_username=None,
        mqtt_password=None,
        osrm_url="http://osrm",
        vehicle_count=1,
        publish_interval=1.0,
        publish_jitter=0.0,
        min_speed_kmh=20.0,
        max_speed_kmh=70.0,
        idle_probability=0.0,
        min_route_stops=2,
        max_route_stops=2,
        fleet_workers=1,
        manual_route_snap_tolerance_m=50.0,
    )


@pytest.fixture()
def stub_reset(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_reset(self: VehicleSimulator) -> None:
        # Minimal track so helper methods can read the current position.
        self.track = [{"lat": 55.0, "lon": 12.0}]
        self.route_meta = {"route_id": "demo", "summary": "A -> B", "distance_m": 1000.0}
        self._cursor = 1
        self.route_signature = "demo-signature"

    monkeypatch.setattr(VehicleSimulator, "reset", fake_reset, raising=False)


def test_is_on_bornholm() -> None:
    assert is_on_bornholm(55.0, 14.5) is True
    assert is_on_bornholm(55.7, 12.5) is False


def test_normalize_stop_clamps_and_names(stub_reset: None) -> None:
    vehicle = VehicleSimulator("veh-1", make_config())
    normalized = vehicle._normalize_stop({"name": "  Test  ", "lat": 95.0, "lon": 200.0}, 0)
    assert normalized["name"] == "Test"
    assert normalized["lat"] == pytest.approx(90.0)
    assert normalized["lon"] == pytest.approx(180.0)


def test_normalize_stop_rejects_bornholm(stub_reset: None) -> None:
    vehicle = VehicleSimulator("veh-2", make_config())
    with pytest.raises(ValueError):
        vehicle._normalize_stop({"name": "Bornholm", "lat": 55.0, "lon": 14.5}, 0)


def test_ensure_current_position_in_route_injects_current(stub_reset: None) -> None:
    vehicle = VehicleSimulator("veh-3", make_config())
    stops = [{"name": "A", "lat": 56.0, "lon": 13.0}, {"name": "B", "lat": 56.1, "lon": 13.2}]

    adjusted = vehicle._ensure_current_position_in_route(stops)

    assert adjusted[0]["name"] == "Current position"
    assert adjusted[0]["lat"] == pytest.approx(55.0)
    assert adjusted[0]["lon"] == pytest.approx(12.0)
