from __future__ import annotations

from typing import Dict

import pytest

from smartfleet_sim.config import Config
from smartfleet_sim.drivers import DriverProfile
from smartfleet_sim.telemetry import VehicleSimulator


def make_config() -> Config:
    return Config(
        mqtt_host="localhost",
        mqtt_port=1883,
        mqtt_topic="fleet/telemetry",
        mqtt_command_topic="",
        mqtt_username=None,
        mqtt_password=None,
        osrm_url="http://osrm",
        vehicle_count=1,
        publish_interval=1.0,
        publish_jitter=0.0,
        min_speed_kmh=10.0,
        max_speed_kmh=60.0,
        idle_probability=0.0,
        min_route_stops=2,
        max_route_stops=2,
        fleet_workers=1,
        driver_assignments_path=None,
    )


@pytest.fixture()
def stub_reset(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_reset(self: VehicleSimulator) -> None:
        self.track = [
            {
                "lat": 55.0,
                "lon": 12.0,
                "bearing": 90.0,
                "speed_kmh": 50.0,
                "distance_travelled_m": 0.0,
                "distance_remaining_m": 1000.0,
                "progress": 0.5,
                "delta_m": 10.0,
                "eta_seconds": 10.0,
            }
        ]
        self.route_meta = {
            "route_id": "demo",
            "summary": "A -> B",
            "distance_m": 1000.0,
            "base_speed_kmh": 50.0,
            "stops": [{"name": "A", "lat": 55.0, "lon": 12.0}, {"name": "B", "lat": 55.1, "lon": 12.1}],
        }
        self._cursor = 0
        self._post_route_idle_steps = 0
        self.route_signature = "demo-signature"

    monkeypatch.setattr(VehicleSimulator, "reset", fake_reset, raising=False)


def test_vehicle_payload_includes_driver(stub_reset: None) -> None:
    driver = DriverProfile(user_id=42, email="driver@example.com", first_name="Linea", last_name="Larsen")
    vehicle = VehicleSimulator("VEH-999", make_config(), driver=driver)

    payload = vehicle.advance()

    assert payload is not None
    assert payload["driver"]["user_id"] == 42
    assert payload["driver"]["email"] == "driver@example.com"
    assert payload["status"] == "arrived" or payload["status"] == "en_route"
