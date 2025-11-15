from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class DriverProfile:
    user_id: int
    email: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None

    def to_payload(self) -> Dict[str, object]:
        payload: Dict[str, object] = {"user_id": self.user_id}
        if self.email:
            payload["email"] = self.email
        if self.first_name:
            payload["first_name"] = self.first_name
        if self.last_name:
            payload["last_name"] = self.last_name
        return payload


class DriverRegistry:
    def __init__(self, assignments: Optional[Dict[str, DriverProfile]] = None):
        self._assignments = {key.upper(): value for key, value in (assignments or {}).items()}

    def lookup(self, vehicle_id: str) -> Optional[DriverProfile]:
        return self._assignments.get(vehicle_id.upper())


def load_driver_registry(path: Optional[str]) -> DriverRegistry:
    if not path:
        return DriverRegistry()

    path = os.path.expanduser(path)
    if not os.path.exists(path):
        print(f"[drivers] Assignment file '{path}' not found; continuing without driver mappings.", flush=True)
        return DriverRegistry()

    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except Exception as exc:
        print(f"[drivers] Failed to parse driver assignments from {path}: {exc}", flush=True)
        return DriverRegistry()

    assignments: Dict[str, DriverProfile] = {}

    def parse_entry(vehicle_id: str, payload: Dict[str, object]) -> None:
        user_id = payload.get("user_id") or payload.get("id")
        if not isinstance(user_id, int) or user_id <= 0:
            return
        profile = DriverProfile(
            user_id=user_id,
            email=_normalize_string(payload.get("email")),
            first_name=_normalize_string(payload.get("first_name")),
            last_name=_normalize_string(payload.get("last_name")),
        )
        assignments[vehicle_id.upper()] = profile

    if isinstance(raw, dict):
        for vehicle_id, payload in raw.items():
            if isinstance(payload, dict) and isinstance(vehicle_id, str):
                parse_entry(vehicle_id, payload)
    elif isinstance(raw, list):
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            vehicle_id = entry.get("vehicle_id") or entry.get("vehicle")
            if isinstance(vehicle_id, str):
                parse_entry(vehicle_id, entry)

    return DriverRegistry(assignments)


def _normalize_string(value: object) -> Optional[str]:
    if not isinstance(value, str):
        return None
    trimmed = value.strip()
    return trimmed or None
