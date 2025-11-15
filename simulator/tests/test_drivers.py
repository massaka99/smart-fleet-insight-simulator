from __future__ import annotations

import json
from pathlib import Path

from smartfleet_sim.drivers import load_driver_registry


def test_driver_registry_loads_vehicle_mapping(tmp_path: Path) -> None:
    data = [
        {
            "vehicle_id": "VEH-001",
            "user_id": 11,
            "first_name": "Alice",
            "last_name": "Driver",
        },
        {
            "vehicle_id": "veh-002",
            "user_id": 12,
            "email": "driver@example.com",
        },
    ]
    path = tmp_path / "drivers.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    registry = load_driver_registry(str(path))

    profile_upper = registry.lookup("veh-001")
    profile_lower = registry.lookup("VEH-002")

    assert profile_upper is not None
    assert profile_upper.user_id == 11
    assert profile_upper.first_name == "Alice"

    assert profile_lower is not None
    payload = profile_lower.to_payload()
    assert payload["user_id"] == 12
    assert payload["email"] == "driver@example.com"
