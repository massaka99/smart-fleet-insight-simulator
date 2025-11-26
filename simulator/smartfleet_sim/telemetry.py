from __future__ import annotations

import math
import os
import random
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional, Tuple

from .config import Config
from .mqtt import MqttPublisher
from .routes import (
    TRUCK_BRANDS,
    build_direct_coordinates,
    build_track,
    choose_fuel_profile,
    choose_random_stops,
    fetch_route,
    generate_license_plate,
    route_signature,
    sample_preferred_speed,
    wait_for_osrm,
)
from .utils import haversine_m, utc_timestamp

ACTIVE_ROUTE_SIGNATURES: set[str] = set()
BORNHOLM_LAT_RANGE = (54.9, 55.3)
BORNHOLM_LON_RANGE = (14.0, 15.2)


def is_on_bornholm(lat: float, lon: float) -> bool:
    return BORNHOLM_LAT_RANGE[0] <= lat <= BORNHOLM_LAT_RANGE[1] and BORNHOLM_LON_RANGE[0] <= lon <= BORNHOLM_LON_RANGE[1]


class VehicleSimulator:
    def __init__(
        self,
        vehicle_id: str,
        config: Config,
        fuel_profile: Optional[Dict[str, float]] = None,
    ):
        self.vehicle_id = vehicle_id
        self.config = config
        self.publish_interval = config.publish_interval
        self.route_meta: Dict[str, object] = {}
        self.track: List[Dict[str, float]] = []
        self._cursor = 0
        self._post_route_idle_steps = 0
        self.route_signature: Optional[str] = None
        self.number_plate = generate_license_plate()
        self.brand = random.choice(TRUCK_BRANDS)
        self.fuel_profile = fuel_profile or choose_fuel_profile()
        self.energy_unit = self.fuel_profile["unit"]
        self.energy_capacity = float(self.fuel_profile["capacity"])
        self.energy_consumption_per_km = float(self.fuel_profile["consumption_per_km"])
        self.co2_per_unit = float(self.fuel_profile["co2_per_unit"])
        low_fuel_bias = random.random()
        if low_fuel_bias < 0.35:
            # Start some vehicles in a low-fuel state to trigger alerts.
            self.energy_level = max(self.energy_capacity * 0.05, self.energy_capacity * random.uniform(0.08, 0.22))
        else:
            self.energy_level = self.energy_capacity * random.uniform(0.6, 0.95)
        self.odometer_km = random.uniform(180_000.0, 620_000.0)
        self.co2_emission_kg = 0.0
        self._lock = threading.Lock()
        self.reset()

    @staticmethod
    def _normalize_stop(stop: Dict[str, object], index: int) -> Dict[str, float]:
        name = str(stop.get("name") or stop.get("label") or f"Stop {index + 1}")
        latitude_raw = stop.get("lat", stop.get("latitude"))
        longitude_raw = stop.get("lon", stop.get("longitude"))
        if latitude_raw is None or longitude_raw is None:
            raise ValueError("Stop is missing latitude/longitude coordinates")
        lat = float(latitude_raw)
        lon = float(longitude_raw)
        lat = max(-90.0, min(90.0, lat))
        lon = max(-180.0, min(180.0, lon))
        if is_on_bornholm(lat, lon):
            raise ValueError("Routes to or from Bornholm are not supported in the simulator.")
        return {"name": name.strip() or f"Stop {index + 1}", "lat": lat, "lon": lon}

    def _current_coordinates(self) -> Optional[Tuple[float, float]]:
        with self._lock:
            if not self.track:
                return None
            if self._cursor > 0:
                index = min(self._cursor - 1, len(self.track) - 1)
            else:
                index = 0
            sample = self.track[index]
            lat = sample.get("lat")
            lon = sample.get("lon")
            if lat is None or lon is None:
                return None
            return float(lat), float(lon)

    def _ensure_current_position_in_route(self, stops: List[Dict[str, float]]) -> List[Dict[str, float]]:
        if not stops:
            return stops
        current = self._current_coordinates()
        if current is None:
            return stops
        first = stops[0]
        distance_to_first = haversine_m(current[0], current[1], first["lat"], first["lon"])
        tolerance_m = self.config.manual_route_snap_tolerance_m
        if not math.isfinite(distance_to_first) or distance_to_first <= tolerance_m:
            return stops
        injected = {
            "name": "Current position",
            "lat": current[0],
            "lon": current[1],
        }
        return [injected] + stops

    def _release_current_signature(self) -> None:
        if self.route_signature:
            ACTIVE_ROUTE_SIGNATURES.discard(self.route_signature)
            self.route_signature = None

    def _generate_route(
        self,
        stops: List[Dict[str, float]],
        base_speed_kmh: Optional[float] = None,
        *,
        route_id: Optional[str] = None,
        summary_override: Optional[str] = None,
    ) -> Tuple[Dict[str, object], List[Dict[str, float]]]:
        base_speed = None
        if base_speed_kmh is not None and isinstance(base_speed_kmh, (int, float)) and math.isfinite(base_speed_kmh):
            base_speed = float(base_speed_kmh)
        if base_speed is None or base_speed <= 5.0:
            base_speed = sample_preferred_speed(self.config.min_speed_kmh, self.config.max_speed_kmh)
        else:
            base_speed = max(self.config.min_speed_kmh, min(self.config.max_speed_kmh, base_speed))

        route_data: Optional[Dict[str, object]] = None
        try:
            route_data = fetch_route(self.config.osrm_url, stops)
        except Exception as exc:
            raise RuntimeError(f"Route fetch failed: {exc}") from exc

        if route_data is None:
            raise RuntimeError("Route fetch returned no data")

        distance_m = float(route_data.get("distance_m", 0.0))
        track = build_track(
            route_coords=route_data["coordinates"],
            base_speed_kmh=base_speed,
            publish_interval=self.publish_interval,
            osrm_distance_m=distance_m,
            min_speed_kmh=self.config.min_speed_kmh,
            max_speed_kmh=self.config.max_speed_kmh,
            idle_probability=self.config.idle_probability,
        )

        summary = summary_override or route_data.get("summary") or " -> ".join(stop["name"] for stop in stops)
        route_identifier = (route_id or uuid.uuid4().hex[:8]).strip() or uuid.uuid4().hex[:8]

        route_meta: Dict[str, object] = {
            "route_id": route_identifier,
            "summary": summary,
            "distance_m": distance_m,
            "duration_s": len(track) * self.publish_interval,
            "base_speed_kmh": base_speed,
            "stops": [
                {
                    "name": stop["name"],
                    "lat": round(stop["lat"], 6),
                    "lon": round(stop["lon"], 6),
                }
                for stop in stops
            ],
        }
        return route_meta, track

    def _apply_route(
        self,
        route_meta: Dict[str, object],
        track: List[Dict[str, float]],
        signature: str,
        *,
        metadata: Optional[Dict[str, object]] = None,
    ) -> None:
        with self._lock:
            self.route_meta = route_meta
            if metadata:
                self.route_meta["metadata"] = metadata
            self.track = track
            self._cursor = 0
            self._post_route_idle_steps = 0
            self.route_signature = signature

    def reset(self) -> None:
        attempts = 0
        max_attempts = 8
        while attempts < max_attempts:
            stops_raw = choose_random_stops(self.config, ACTIVE_ROUTE_SIGNATURES)
            normalized_stops = [self._normalize_stop(stop, index) for index, stop in enumerate(stops_raw)]
            signature = route_signature(normalized_stops)

            with self._lock:
                self._release_current_signature()
                ACTIVE_ROUTE_SIGNATURES.add(signature)
                if self.energy_level < self.energy_capacity * 0.05:
                    # Only bump if critically low; otherwise keep the low start to surface alerts.
                    self.energy_level = max(self.energy_capacity * 0.05, self.energy_capacity * random.uniform(0.15, 0.25))

            try:
                route_meta, track = self._generate_route(normalized_stops)
            except Exception as exc:
                with self._lock:
                    ACTIVE_ROUTE_SIGNATURES.discard(signature)
                attempts += 1
                print(f"[{self.vehicle_id}] Route preparation failed (attempt {attempts}): {exc}", flush=True)
                time.sleep(1)
                continue

            self._apply_route(route_meta, track, signature)
            return

        raise RuntimeError(f"{self.vehicle_id}: unable to prepare route after multiple attempts")

    def apply_manual_route(
        self,
        stops: List[Dict[str, float]],
        *,
        base_speed_kmh: Optional[float] = None,
        route_label: Optional[str] = None,
        request_id: Optional[str] = None,
        requested_by: Optional[str] = None,
    ) -> None:
        if len(stops) < 2:
            raise ValueError("Manual route requires at least two stops")

        normalized_stops = [self._normalize_stop(stop, index) for index, stop in enumerate(stops)]
        normalized_stops = self._ensure_current_position_in_route(normalized_stops)
        signature = route_signature(normalized_stops)

        metadata: Dict[str, object] = {"issued_at_utc": utc_timestamp()}
        if request_id:
            metadata["request_id"] = str(request_id)
        if requested_by:
            metadata["requested_by"] = requested_by

        route_identifier: Optional[str] = None
        if request_id:
            compact = "".join(ch for ch in str(request_id) if ch.isalnum())
            if compact:
                route_identifier = compact[:12]

        with self._lock:
            self._release_current_signature()
            ACTIVE_ROUTE_SIGNATURES.add(signature)

        try:
            route_meta, track = self._generate_route(
                normalized_stops,
                base_speed_kmh=base_speed_kmh,
                route_id=route_identifier,
                summary_override=route_label,
            )
        except Exception:
            with self._lock:
                ACTIVE_ROUTE_SIGNATURES.discard(signature)
            raise

        self._apply_route(route_meta, track, signature, metadata=metadata)

    def _build_payload(self, sample: Dict[str, float], status: str) -> Dict[str, object]:
        progress = sample.get("progress", 0.0)
        distance_remaining = sample.get("distance_remaining_m", 0.0)
        eta_seconds = sample.get("eta_seconds", 0.0)
        live_speed = sample.get("speed_kmh", 0.0)
        if distance_remaining > 0 and isinstance(live_speed, (int, float)) and live_speed > 3.0:
            eta_seconds = distance_remaining / (live_speed / 3.6)
        energy_percent = (self.energy_level / self.energy_capacity * 100.0) if self.energy_capacity else 0.0
        capacity_value = round(self.energy_capacity, 1)

        payload: Dict[str, object] = {
            "telemetry_id": uuid.uuid4().hex,
            "vehicle_id": self.vehicle_id,
            "number_plate": self.number_plate,
            "brand": self.brand,
            "fuel_type": self.fuel_profile["type"],
            "fuel_unit": self.energy_unit,
            "fuel_capacity": capacity_value,
            "fuel_level": round(self.energy_level, 2),
            "fuel_level_percent": round(energy_percent, 1),
            "fuel_consumption_per_100km": round(self.energy_consumption_per_km * 100.0, 2),
            "odometer_km": round(self.odometer_km, 1),
            "co2_emission_kg": round(self.co2_emission_kg, 3),
            "route_id": self.route_meta["route_id"],
            "route_summary": self.route_meta["summary"],
            "route_distance_km": round(self.route_meta["distance_m"] / 1000.0, 3),
            "base_speed_kmh": round(self.route_meta["base_speed_kmh"], 1),
            "timestamp_utc": utc_timestamp(),
            "status": status,
            "position": {
                "lat": round(sample.get("lat", 0.0), 6),
                "lon": round(sample.get("lon", 0.0), 6),
            },
            "speed_kmh": round(sample.get("speed_kmh", 0.0), 1),
            "heading_deg": round(sample.get("bearing", 0.0), 1),
            "distance_travelled_m": round(sample.get("distance_travelled_m", 0.0), 1),
            "distance_remaining_m": round(distance_remaining, 1),
            "progress": round(progress, 4),
            "eta_seconds": round(eta_seconds, 1),
            "stops": self.route_meta["stops"],
        }

        if self.fuel_profile["type"] == "electric":
            payload["battery_capacity"] = capacity_value
            payload.pop("fuel_capacity", None)

        return payload

    def advance(self) -> Optional[Dict[str, object]]:
        with self._lock:
            if self._cursor >= len(self.track):
                if self._post_route_idle_steps > 0:
                    self._post_route_idle_steps -= 1
                    tail = self.track[-1]
                    idle_sample = {
                        "lat": tail["lat"],
                        "lon": tail["lon"],
                        "bearing": tail.get("bearing", 0.0),
                        "speed_kmh": 0.0,
                        "distance_travelled_m": tail.get("distance_travelled_m", 0.0),
                        "distance_remaining_m": 0.0,
                        "progress": 1.0,
                        "delta_m": 0.0,
                        "eta_seconds": 0.0,
                    }
                    return self._build_payload(idle_sample, "idle")
                return None

            sample = self.track[self._cursor]
            self._cursor += 1
            delta_m = sample.get("delta_m", 0.0)
            delta_km = delta_m / 1000.0
            if delta_km > 0:
                self.odometer_km += delta_km
                consumed = delta_km * self.energy_consumption_per_km
                consumed = min(consumed, self.energy_level)
                self.energy_level = max(0.0, self.energy_level - consumed)
                self.co2_emission_kg += consumed * self.co2_per_unit

            status = "arrived" if self._cursor >= len(self.track) else "en_route"
            payload = self._build_payload(sample, status)
            if status == "arrived":
                self._post_route_idle_steps = random.randint(4, 6)

        return payload

    def next_payload(self) -> Optional[Dict[str, object]]:
        payload = self.advance()
        if payload is None:
            try:
                self.reset()
            except Exception as exc:
                print(f"[{self.vehicle_id}] Failed to reset route: {exc}", flush=True)
                return None
            payload = self.advance()
        return payload


class VehicleFleet:
    def __init__(self, config: Config, publisher: MqttPublisher):
        self.config = config
        self.publisher = publisher
        self._vehicles = self._create_vehicles()
        self._executor = ThreadPoolExecutor(max_workers=max(1, config.fleet_workers))
        self._stop = threading.Event()

    def _create_vehicles(self) -> List[VehicleSimulator]:
        vehicles: List[VehicleSimulator] = []
        total = self.config.vehicle_count
        diesel_target = max(1, math.ceil(total * 0.6))
        electric_target = max(0, total - diesel_target)
        fuel_plan: List[Optional[str]] = ["diesel"] * diesel_target + ["electric"] * electric_target
        while len(fuel_plan) < total:
            fuel_plan.append("diesel")
        random.shuffle(fuel_plan)

        for idx in range(self.config.vehicle_count):
            custom_id = os.getenv(f"VEHICLE_ID_{idx + 1}")
            vehicle_id = (custom_id or f"VEH-{idx + 1:03d}").strip()
            try:
                preferred_fuel = fuel_plan[idx] if idx < len(fuel_plan) else None
                fuel_profile = choose_fuel_profile(preferred_fuel)
                simulator = VehicleSimulator(vehicle_id, self.config, fuel_profile=fuel_profile)
                vehicles.append(simulator)
            except Exception as exc:
                print(f"Failed to initialise {vehicle_id}: {exc}", flush=True)
        return vehicles

    @property
    def vehicles(self) -> List[VehicleSimulator]:
        return self._vehicles

    def run(self) -> None:
        if not self._vehicles:
            print("No vehicles initialised; exiting.", flush=True)
            return

        if not wait_for_osrm(self.config):
            print("OSRM service did not become ready; exiting.", flush=True)
            return

        print(
            f"Publishing telemetry for {len(self._vehicles)} vehicle(s) to topic '{self.config.mqtt_topic}' "
            f"on {self.config.mqtt_host}:{self.config.mqtt_port}",
            flush=True,
        )

        try:
            while not self._stop.is_set():
                loop_start = time.perf_counter()
                frames: List[Optional[Dict[str, object]]] = list(
                    self._executor.map(lambda vehicle: vehicle.next_payload(), self._vehicles)
                )
                for payload in frames:
                    if not payload:
                        continue
                    self.publisher.publish_payload(payload)
                    self._log_payload(payload)
                self.publisher.flush()
                elapsed = time.perf_counter() - loop_start
                base_sleep = max(0.0, self.config.publish_interval - elapsed)
                if base_sleep > 0:
                    jitter = 0.0
                    if self.config.publish_jitter > 0.0:
                        jitter = random.uniform(-self.config.publish_jitter, self.config.publish_jitter)
                    time.sleep(max(0.0, base_sleep + jitter))
        except KeyboardInterrupt:
            print("Simulation interrupted by user.", flush=True)
        finally:
            self._stop.set()
            self._executor.shutdown(wait=True)

    def stop(self) -> None:
        self._stop.set()

    @staticmethod
    def _log_payload(payload: Dict[str, object]) -> None:
        position = payload["position"]
        if payload["fuel_type"] == "electric":
            energy_label = f"energy={payload['fuel_level_percent']:.1f}%"
        else:
            energy_label = f"fuel={payload['fuel_level_percent']:.1f}%"
        print(
            f"[{payload['vehicle_id']}] {payload['number_plate']} type={payload['fuel_type']} "
            f"speed={payload['speed_kmh']:.1f}km/h {energy_label} "
            f"odo={payload['odometer_km']:.0f}km progress={payload['progress'] * 100:.1f}% "
            f"lat={position['lat']:.6f} lon={position['lon']:.6f}",
            flush=True,
        )
