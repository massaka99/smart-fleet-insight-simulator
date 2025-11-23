from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Config:
    mqtt_host: str
    mqtt_port: int
    mqtt_topic: str
    mqtt_command_topic: str
    mqtt_username: Optional[str]
    mqtt_password: Optional[str]
    osrm_url: str
    vehicle_count: int
    publish_interval: float
    publish_jitter: float
    min_speed_kmh: float
    max_speed_kmh: float
    idle_probability: float
    min_route_stops: int
    max_route_stops: int
    fleet_workers: int
    manual_route_snap_tolerance_m: float

    @staticmethod
    def _required_int(key: str, *, min_value: Optional[int] = None, max_value: Optional[int] = None) -> int:
        raw = os.getenv(key)
        if raw is None or str(raw).strip() == "":
            raise RuntimeError(f"Missing required environment variable: {key}")
        try:
            value = int(raw)
        except (TypeError, ValueError) as exc:
            raise RuntimeError(f"Invalid integer for {key}: {raw!r}") from exc
        if min_value is not None and value < min_value:
            raise RuntimeError(f"{key} must be >= {min_value}")
        if max_value is not None and value > max_value:
            raise RuntimeError(f"{key} must be <= {max_value}")
        return value

    @staticmethod
    def _required_float(
        key: str, *, min_value: Optional[float] = None, max_value: Optional[float] = None
    ) -> float:
        raw = os.getenv(key)
        if raw is None or str(raw).strip() == "":
            raise RuntimeError(f"Missing required environment variable: {key}")
        try:
            value = float(raw)
        except (TypeError, ValueError) as exc:
            raise RuntimeError(f"Invalid number for {key}: {raw!r}") from exc
        if min_value is not None and value < min_value:
            raise RuntimeError(f"{key} must be >= {min_value}")
        if max_value is not None and value > max_value:
            raise RuntimeError(f"{key} must be <= {max_value}")
        return value

    @classmethod
    def from_env(cls) -> "Config":
        # Speed limits
        min_speed = cls._required_float("MIN_SPEED_KMH", min_value=0.0)
        max_speed = cls._required_float("MAX_SPEED_KMH", min_value=0.0)
        if max_speed <= min_speed:
            raise RuntimeError("MAX_SPEED_KMH must be greater than MIN_SPEED_KMH")

        # Route sizing
        raw_min_stops = cls._required_int("ROUTE_MIN_STOPS", min_value=2)
        raw_max_stops = cls._required_int("ROUTE_MAX_STOPS", min_value=2)
        waypoint_cap = cls._required_int("ROUTE_WAYPOINT_CAP", min_value=2)
        min_stops = min(raw_min_stops, waypoint_cap)
        max_stops = min(max(raw_max_stops, min_stops), waypoint_cap)

        # Timing
        publish_interval = cls._required_float("PUBLISH_INTERVAL_SECONDS", min_value=0.1)
        publish_jitter = cls._required_float("PUBLISH_JITTER_SECONDS", min_value=0.0)
        max_allowed_jitter = publish_interval * 0.4
        if publish_jitter > max_allowed_jitter:
            raise RuntimeError("PUBLISH_JITTER_SECONDS must be <= 40% of PUBLISH_INTERVAL_SECONDS")

        vehicle_count = cls._required_int("VEHICLE_COUNT", min_value=1)
        idle_probability = cls._required_float("IDLE_PROBABILITY", min_value=0.0, max_value=0.5)
        manual_route_snap_tolerance = cls._required_float(
            "MANUAL_ROUTE_SNAP_TOLERANCE_M",
            min_value=5.0,
            max_value=2000.0,
        )

        # Worker pool: explicitly configured via compose
        fleet_workers = cls._required_int("PUBLISH_WORKERS", min_value=1, max_value=vehicle_count)

        return cls(
            mqtt_host=os.getenv("MQTT_HOST", "mosquitto"),
            mqtt_port=cls._required_int("MQTT_PORT", min_value=1, max_value=65535),
            mqtt_topic=(os.getenv("MQTT_TOPIC") or "fleet/telemetry").strip() or "fleet/telemetry",
            mqtt_command_topic=(os.getenv("MQTT_COMMAND_TOPIC") or "fleet/commands").strip(),
            mqtt_username=os.getenv("MQTT_USERNAME"),
            mqtt_password=os.getenv("MQTT_PASSWORD"),
            osrm_url=(os.getenv("OSRM_URL") or "http://osrm-denmark:5000").rstrip("/"),
            vehicle_count=vehicle_count,
            publish_interval=publish_interval,
            publish_jitter=publish_jitter,
            min_speed_kmh=min_speed,
            max_speed_kmh=max_speed,
            idle_probability=idle_probability,
            min_route_stops=min_stops,
            max_route_stops=max_stops,
            fleet_workers=fleet_workers,
            manual_route_snap_tolerance_m=manual_route_snap_tolerance,
        )
