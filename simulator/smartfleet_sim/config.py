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
    driver_assignments_path: Optional[str]

    @classmethod
    def from_env(cls) -> "Config":
        min_speed = float(os.getenv("MIN_SPEED_KMH", "0.0"))
        max_speed = float(os.getenv("MAX_SPEED_KMH", "80.0"))
        if max_speed <= min_speed:
            max_speed = min_speed + 5.0

        try:
            idle_probability = float(os.getenv("IDLE_PROBABILITY", "0.06"))
        except (TypeError, ValueError):
            idle_probability = 0.06
        idle_probability = max(0.0, min(idle_probability, 0.5))

        raw_min_stops = int(os.getenv("ROUTE_MIN_STOPS", "2"))
        raw_max_stops = int(os.getenv("ROUTE_MAX_STOPS", "4"))
        max_waypoints = int(os.getenv("ROUTE_WAYPOINT_CAP", "500"))
        min_stops = max(2, min(raw_min_stops, max_waypoints))
        max_stops = max(min_stops, min(raw_max_stops, max_waypoints))

        try:
            publish_interval = float(os.getenv("PUBLISH_INTERVAL_SECONDS", "0.25"))
        except (TypeError, ValueError):
            publish_interval = 0.25
        publish_interval = max(0.1, publish_interval)

        try:
            publish_jitter = float(os.getenv("PUBLISH_JITTER_SECONDS", "0.02"))
        except (TypeError, ValueError):
            publish_jitter = 0.02
        publish_jitter = max(0.0, min(publish_jitter, publish_interval * 0.4))

        vehicle_count = int(os.getenv("VEHICLE_COUNT", "3"))
        vehicle_count = max(1, vehicle_count)

        fleet_workers = os.getenv("PUBLISH_WORKERS")
        if fleet_workers is None:
            cpu_hint = os.cpu_count() or 4
            fleet_workers = min(max(2, cpu_hint * 2), vehicle_count)
        else:
            fleet_workers = max(1, int(fleet_workers))

        driver_assignments = os.getenv("DRIVER_ASSIGNMENTS_FILE")
        if driver_assignments:
            driver_assignments = driver_assignments.strip() or None

        return cls(
            mqtt_host=os.getenv("MQTT_HOST", "mosquitto"),
            mqtt_port=int(os.getenv("MQTT_PORT", "1883")),
            mqtt_topic=os.getenv("MQTT_TOPIC", "fleet/telemetry"),
            mqtt_command_topic=os.getenv("MQTT_COMMAND_TOPIC", "fleet/commands"),
            mqtt_username=os.getenv("MQTT_USERNAME"),
            mqtt_password=os.getenv("MQTT_PASSWORD"),
            osrm_url=os.getenv("OSRM_URL", "http://osrm-denmark:5000"),
            vehicle_count=vehicle_count,
            publish_interval=publish_interval,
            publish_jitter=publish_jitter,
            min_speed_kmh=min_speed,
            max_speed_kmh=max_speed,
            idle_probability=idle_probability,
            min_route_stops=min_stops,
            max_route_stops=max_stops,
            fleet_workers=fleet_workers,
            driver_assignments_path=driver_assignments,
        )
