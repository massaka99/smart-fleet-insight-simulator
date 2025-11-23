from __future__ import annotations

import json
from typing import Dict, Optional

import paho.mqtt.client as mqtt

from .config import Config
from .telemetry import VehicleSimulator

CommandData = Dict[str, object]


class RouteCommandDispatcher:
    def __init__(self, config: Config, vehicles: Dict[str, VehicleSimulator]):
        self._config = config
        self._vehicles_by_id: Dict[str, VehicleSimulator] = {}
        self._vehicles_by_plate: Dict[str, VehicleSimulator] = {}
        for vehicle in vehicles.values():
            self._index_vehicle(vehicle)

    def _index_vehicle(self, vehicle: VehicleSimulator) -> None:
        vehicle_key = (vehicle.vehicle_id or "").strip().lower()
        if vehicle_key:
            self._vehicles_by_id[vehicle_key] = vehicle
        plate_key = (vehicle.number_plate or "").strip().lower()
        if plate_key:
            self._vehicles_by_plate[plate_key] = vehicle

    def _matches_command_topic(self, topic: str) -> bool:
        command_topic = self._config.mqtt_command_topic
        return bool(command_topic and mqtt.topic_matches_sub(command_topic, topic))

    @staticmethod
    def _decode_payload(message: mqtt.MQTTMessage) -> Optional[CommandData]:
        payload_bytes = message.payload or b""
        try:
            decoded = payload_bytes.decode("utf-8")
        except UnicodeDecodeError:
            print(f"[command] Received non-UTF8 payload on {message.topic}", flush=True)
            return None

        try:
            data = json.loads(decoded)
        except json.JSONDecodeError as exc:
            print(f"[command] Invalid JSON payload on {message.topic}: {exc}", flush=True)
            return None

        if not isinstance(data, dict):
            print(f"[command] Unexpected command structure on {message.topic}", flush=True)
            return None
        return data

    def _resolve_vehicle(self, data: CommandData) -> Optional[VehicleSimulator]:
        def read_key(*keys: str, default: str | None = None):
            for key in keys:
                if key in data and data[key] is not None:
                    return data[key]
            return default

        raw_vehicle_id = str(read_key("vehicle_id", "vehicleId", "external_id", "externalId", default="") or "").strip()
        vehicle_id = raw_vehicle_id.lower()
        license_plate_raw = str(read_key("license_plate", "licensePlate", default="") or "").strip()
        license_plate = license_plate_raw.lower()

        vehicle = self._vehicles_by_id.get(vehicle_id) if vehicle_id else None
        if not vehicle and license_plate:
            vehicle = self._vehicles_by_plate.get(license_plate)
        if not vehicle:
            print(
                f"[command] No vehicle matched id={raw_vehicle_id!r} plate={license_plate_raw!r}; ignoring route update.",
                flush=True,
            )
        return vehicle

    @staticmethod
    def _parse_stops(data: CommandData, vehicle_id: str) -> Optional[list[dict]]:
        raw_stops = data.get("stops") or []
        if not isinstance(raw_stops, list):
            print(f"[command] Invalid stops payload for {vehicle_id}; expected a list.", flush=True)
            return None

        stops = []
        for index, item in enumerate(raw_stops):
            if not isinstance(item, dict):
                continue
            lat_raw = item.get("latitude", item.get("lat"))
            lon_raw = item.get("longitude", item.get("lon"))
            if lat_raw is None or lon_raw is None:
                print(f"[command] Stop {index + 1} missing coordinates for {vehicle_id}; skipping route.", flush=True)
                return None
            stops.append({"name": item.get("name") or f"Stop {index + 1}", "lat": float(lat_raw), "lon": float(lon_raw)})
        return stops

    def handle_message(self, _client: mqtt.Client, _userdata, message: mqtt.MQTTMessage) -> None:
        topic = message.topic or ""
        if not self._matches_command_topic(topic):
            return

        data = self._decode_payload(message)
        if data is None:
            return

        command_type = str(data.get("type") or "").strip().lower()
        if command_type not in {"set_route", "assign_route", "update_route"}:
            return

        vehicle = self._resolve_vehicle(data)
        if not vehicle:
            return
        print(
            f"[command] Applying manual route to simulator vehicle {vehicle.vehicle_id} (plate {vehicle.number_plate}).",
            flush=True,
        )

        stops = self._parse_stops(data, vehicle.vehicle_id)
        if stops is None:
            return

        def read_key(*keys: str, default: str | None = None):
            for key in keys:
                if key in data and data[key] is not None:
                    return data[key]
            return default

        base_speed = read_key("base_speed_kmh", "baseSpeedKmh")
        route_label = read_key("route_label", "routeLabel")
        request_id = read_key("request_id", "requestId")
        requested_by = read_key("requested_by", "requestedBy")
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
