from __future__ import annotations

import random

import pytest

from smartfleet_sim.config import Config
from smartfleet_sim import routes
from smartfleet_sim.routes import (
    WAYPOINTS,
    build_direct_coordinates,
    build_track,
    choose_fuel_profile,
    choose_random_stops,
    generate_license_plate,
    route_signature,
    sample_preferred_speed,
)


def make_config() -> Config:
    return Config(
        mqtt_host="localhost",
        mqtt_port=1883,
        mqtt_topic="fleet/telemetry",
        mqtt_command_topic="fleet/commands",
        mqtt_username=None,
        mqtt_password=None,
        osrm_url="http://osrm",
        vehicle_count=3,
        publish_interval=1.0,
        publish_jitter=0.0,
        min_speed_kmh=20.0,
        max_speed_kmh=80.0,
        idle_probability=0.0,
        min_route_stops=2,
        max_route_stops=4,
        fleet_workers=1,
        manual_route_snap_tolerance_m=50.0,
    )


def test_generate_license_plate_unique(monkeypatch: pytest.MonkeyPatch) -> None:
    routes._USED_LICENSES.clear()
    random.seed(0)

    first = generate_license_plate()
    second = generate_license_plate()

    assert first != second
    assert len(first) == 7
    assert len(second) == 7
    assert first[:2].isalpha() and first[2:].isdigit()


def test_route_signature_includes_names() -> None:
    stops = [{"name": "A", "lat": 55.0, "lon": 12.0}, {"name": "B", "lat": 56.0, "lon": 13.0}]
    signature = route_signature(stops)
    assert "a@55.0000,12.0000" in signature
    assert "b@56.0000,13.0000" in signature


def test_build_direct_coordinates_interpolates() -> None:
    stops = [
        {"name": "Start", "lat": 55.0, "lon": 12.0},
        {"name": "End", "lat": 55.1, "lon": 12.2},
    ]
    coords, distance = build_direct_coordinates(stops, max_step_m=10_000.0)
    assert coords[0] == (55.0, 12.0)
    assert coords[-1] == (55.1, 12.2)
    assert distance > 0
    assert len(coords) >= 2


def test_sample_preferred_speed_within_bounds() -> None:
    random.seed(1)
    speed = sample_preferred_speed(30.0, 70.0)
    assert 30.0 <= speed <= 70.0


def test_choose_random_stops_respects_avoid(monkeypatch: pytest.MonkeyPatch) -> None:
    sequence = [
        [WAYPOINTS[0], WAYPOINTS[1]],
        [WAYPOINTS[2], WAYPOINTS[3]],
    ]
    iterator = iter(sequence)

    monkeypatch.setattr(random, "randint", lambda a, b: 2)
    monkeypatch.setattr(random, "sample", lambda _options, _k: next(iterator))

    avoid_signature = route_signature(sequence[0])
    chosen = choose_random_stops(make_config(), avoid={avoid_signature})

    assert chosen == sequence[1]


def test_choose_fuel_profile_scaling() -> None:
    random.seed(2)
    profile = choose_fuel_profile("diesel")
    assert profile["type"] == "diesel"
    assert profile["capacity"] > 0
    assert profile["consumption_per_km"] > 0


def test_build_track_progress_reaches_one() -> None:
    random.seed(3)
    coords = [(55.0, 12.0), (55.05, 12.1)]
    track = build_track(
        route_coords=coords,
        base_speed_kmh=50.0,
        publish_interval=1.0,
        osrm_distance_m=10_000.0,
        min_speed_kmh=20.0,
        max_speed_kmh=80.0,
        idle_probability=0.0,
    )
    assert track[-1]["progress"] == pytest.approx(1.0)
    assert track[-1]["speed_kmh"] == 0.0
    assert track[-1]["distance_remaining_m"] == pytest.approx(0.0)
