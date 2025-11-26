from __future__ import annotations

from types import SimpleNamespace

from smartfleet_sim.commands import RouteCommandDispatcher
from smartfleet_sim.config import Config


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
        min_speed_kmh=10.0,
        max_speed_kmh=60.0,
        idle_probability=0.0,
        min_route_stops=2,
        max_route_stops=2,
        fleet_workers=1,
        manual_route_snap_tolerance_m=50.0,
    )


class FakeVehicle:
    def __init__(self, vehicle_id: str, plate: str):
        self.vehicle_id = vehicle_id
        self.number_plate = plate
        self.applied = None

    def apply_manual_route(self, **kwargs) -> None:
        self.applied = kwargs


def _message(topic: str, payload: bytes) -> SimpleNamespace:
    return SimpleNamespace(topic=topic, payload=payload)


def test_handle_message_ignores_non_matching_topic() -> None:
    vehicle = FakeVehicle("veh-1", "AB12345")
    dispatcher = RouteCommandDispatcher(make_config(), {"veh-1": vehicle})

    dispatcher.handle_message(None, None, _message("other/topic", b"{}"))

    assert vehicle.applied is None


def test_handle_message_applies_route_by_plate() -> None:
    vehicle = FakeVehicle("veh-9", "ZZ99999")
    dispatcher = RouteCommandDispatcher(make_config(), {"veh-9": vehicle})
    payload = {
        "type": "set_route",
        "licensePlate": "ZZ99999",
        "stops": [
            {"name": "A", "lat": 55.0, "lon": 12.0},
            {"name": "B", "lat": 55.1, "lon": 12.1},
        ],
        "baseSpeedKmh": 45,
    }
    dispatcher.handle_message(
        None,
        None,
        _message("fleet/commands", str(payload).replace("'", '"').encode("utf-8")),
    )

    assert vehicle.applied is not None
    assert len(vehicle.applied["stops"]) == 2
    assert vehicle.applied["base_speed_kmh"] == 45.0
