from __future__ import annotations

import json
from typing import Dict

import paho.mqtt.client as mqtt

from .config import Config
from .telemetry import VehicleSimulator


class RouteCommandDispatcher:
    def __init__(self, config: Config, vehicles: Dict[str, VehicleSimulator]):
        self._config = config
        self._vehicles = vehicles

    def handle_message(self, _client: mqtt.Client, _userdata, message: mqtt.MQTTMessage) -> None:
        topic = message.topic or ""
        command_topic = self._config.mqtt_command_topic
        if not command_topic:
            return
        if not mqtt.topic_matches_sub(command_topic, topic):
            return

        payload_bytes = message.payload or b""
        try:
            decoded = payload_bytes.decode("utf-8")
        except UnicodeDecodeError:
            print(f"[command] Received non-UTF8 payload on {topic}", flush=True)
            return

        try:
            data = json.loads(decoded)
        except json.JSONDecodeError as exc:
            print(f"[command] Invalid JSON payload on {topic}: {exc}", flush=True)
            return

        if not isinstance(data, dict):
            print(f"[command] Unexpected command structure on {topic}", flush=True)
            return

        command_type = str(data.get("type") or "").strip().lower()
        if command_type not in {"set_route", "assign_route", "update_route"}:
            return

        def _read_key(*keys: str, default: str | None = None):
            for key in keys:
                if key in data:
                    value = data[key]
                    if value is not None:
                        return value
            return default

        vehicle_id = str(
            _read_key("vehicle_id", "vehicleId", "external_id", "externalId", default="") or ""
        ).strip()
        license_plate = str(_read_key("license_plate", "licensePlate", default="") or "").strip()

        vehicle = self._vehicles.get(vehicle_id) if vehicle_id else None
        if not vehicle and license_plate:
            vehicle = next(
                (candidate for candidate in self._vehicles.values() if candidate.number_plate == license_plate),
                None,
            )
        if not vehicle:
            print(
                f"[command] No vehicle matched id={vehicle_id!r} plate={license_plate!r}; ignoring route update.",
                flush=True,
            )
            return
        else:
            print(
                f"[command] Applying manual route to simulator vehicle {vehicle.vehicle_id} (plate {vehicle.number_plate}).",
                flush=True,
            )

        raw_stops = data.get("stops") or []
        if not isinstance(raw_stops, list):
            print(f"[command] Invalid stops payload for {vehicle.vehicle_id}; expected a list.", flush=True)
            return

        stops = []
        for index, item in enumerate(raw_stops):
            if not isinstance(item, dict):
                continue
            lat_raw = item.get("latitude", item.get("lat"))
            lon_raw = item.get("longitude", item.get("lon"))
            if lat_raw is None or lon_raw is None:
                print(f"[command] Stop {index + 1} missing coordinates for {vehicle.vehicle_id}; skipping route.", flush=True)
                return
            stops.append({"name": item.get("name") or f"Stop {index + 1}", "lat": float(lat_raw), "lon": float(lon_raw)})

        base_speed = _read_key("base_speed_kmh", "baseSpeedKmh")
        route_label = _read_key("route_label", "routeLabel")
        request_id = _read_key("request_id", "requestId")
        requested_by = _read_key("requested_by", "requestedBy")
        try:
            vehicle.apply_manual_route(
                stops=stops,
                base_speed_kmh=float(base_speed) if base_speed is not None else None,
                route_label=route_label,
                request_id=request_id,
                requested_by=requested_by,
            )
            print(
                f"[command] Applied manual route to {vehicle.vehicle_id} "
                f"(request_id={request_id!r}, stops={len(stops)})",
                flush=True,
            )
        except Exception as exc:
            print(f"[command] Failed to apply route to {vehicle.vehicle_id}: {exc}", flush=True)
