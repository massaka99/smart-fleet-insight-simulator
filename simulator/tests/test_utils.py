from __future__ import annotations

from datetime import datetime, timezone

from smartfleet_sim.utils import bearing_deg, haversine_m, utc_timestamp


def test_haversine_distance_close_to_known_value() -> None:
    distance = haversine_m(0.0, 0.0, 0.0, 1.0)
    # 1 degree of longitude at the equator is ~111.32 km.
    assert 110_000 <= distance <= 112_000


def test_bearing_eastward() -> None:
    bearing = bearing_deg(0.0, 0.0, 0.0, 1.0)
    assert 85.0 <= bearing <= 95.0


def test_utc_timestamp_format() -> None:
    stamp = utc_timestamp()
    assert stamp.endswith("Z")
    parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    assert parsed.tzinfo == timezone.utc
