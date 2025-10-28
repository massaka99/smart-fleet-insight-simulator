import json
import math
import os
import random
import sys
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import paho.mqtt.client as mqtt
import requests

Coordinate = Tuple[float, float]

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SmartFleetSimulator/1.0"})
MAX_ROUTE_CACHE_SIZE = max(1, int(os.getenv("ROUTE_CACHE_MAX", "128")))
ROUTE_CACHE: "OrderedDict[Tuple[str, str], Dict[str, object]]" = OrderedDict()

DENMARK_WAYPOINTS = [
    {"name": "Copenhagen", "lat": 55.6761, "lon": 12.5683},
    {"name": "Frederiksberg", "lat": 55.6780, "lon": 12.5137},
    {"name": "Aarhus", "lat": 56.1629, "lon": 10.2039},
    {"name": "Odense", "lat": 55.4038, "lon": 10.4024},
    {"name": "Aalborg", "lat": 57.0488, "lon": 9.9217},
    {"name": "Esbjerg", "lat": 55.4767, "lon": 8.4594},
    {"name": "Randers", "lat": 56.4607, "lon": 10.0364},
    {"name": "Horsens", "lat": 55.8607, "lon": 9.8503},
    {"name": "Kolding", "lat": 55.4917, "lon": 9.4722},
    {"name": "Vejle", "lat": 55.7113, "lon": 9.5364},
    {"name": "Roskilde", "lat": 55.6419, "lon": 12.0804},
    {"name": "Helsingor", "lat": 56.0361, "lon": 12.6136},
    {"name": "Herning", "lat": 56.1363, "lon": 8.9742},
    {"name": "Holstebro", "lat": 56.3601, "lon": 8.6161},
    {"name": "Hjorring", "lat": 57.4642, "lon": 9.9823},
    {"name": "Silkeborg", "lat": 56.1697, "lon": 9.5451},
    {"name": "Sonderborg", "lat": 54.9089, "lon": 9.7895},
    {"name": "Naestved", "lat": 55.2299, "lon": 11.7609},
    {"name": "Viborg", "lat": 56.4510, "lon": 9.4020},
    {"name": "Svendborg", "lat": 55.0598, "lon": 10.6068},
    {"name": "Fredericia", "lat": 55.5656, "lon": 9.7526},
    {"name": "Slagelse", "lat": 55.4028, "lon": 11.3546},
    {"name": "Hillerod", "lat": 55.9270, "lon": 12.3007},
    {"name": "Glostrup", "lat": 55.6667, "lon": 12.4000},
    {"name": "Taastrup", "lat": 55.6517, "lon": 12.2922},
    {"name": "Ballerup", "lat": 55.7310, "lon": 12.3633},
    {"name": "Lyngby", "lat": 55.7704, "lon": 12.5038},
    {"name": "Greve", "lat": 55.5833, "lon": 12.3000},
    {"name": "Koge", "lat": 55.4580, "lon": 12.1821},
    {"name": "Holbaek", "lat": 55.7207, "lon": 11.7121},
    {"name": "Billund", "lat": 55.7330, "lon": 9.1125},
    {"name": "Ringsted", "lat": 55.4426, "lon": 11.7905},
    {"name": "Nyborg", "lat": 55.3127, "lon": 10.7890},
    {"name": "Kalundborg", "lat": 55.6794, "lon": 11.0890},
    {"name": "Haderslev", "lat": 55.2490, "lon": 9.4894},
    {"name": "Skanderborg", "lat": 56.0354, "lon": 9.9272},
    {"name": "Frederikshavn", "lat": 57.4405, "lon": 10.5360},
    {"name": "Aabenraa", "lat": 55.0443, "lon": 9.4174},
    {"name": "Nykobing Falster", "lat": 54.7646, "lon": 11.8743},
    {"name": "Middelfart", "lat": 55.5007, "lon": 9.7336},
    {"name": "Farum", "lat": 55.8070, "lon": 12.3600},
    {"name": "Frederiksvaerk", "lat": 55.9700, "lon": 12.0230},
    {"name": "Hedehusene", "lat": 55.6500, "lon": 12.2000},
    {"name": "Hedensted", "lat": 55.7702, "lon": 9.7644},
    {"name": "Hirtshals", "lat": 57.5880, "lon": 9.9590},
    {"name": "Hobro", "lat": 56.6430, "lon": 9.7900},
    {"name": "Ikast", "lat": 56.1374, "lon": 9.1570},
    {"name": "Korsor", "lat": 55.3290, "lon": 11.1380},
    {"name": "Nakskov", "lat": 54.8300, "lon": 11.1370},
    {"name": "Ronne", "lat": 55.1030, "lon": 14.7060},
    {"name": "Skaelskor", "lat": 55.2490, "lon": 11.2960},
    {"name": "Skive", "lat": 56.5650, "lon": 9.0170},
    {"name": "Skjern", "lat": 55.9500, "lon": 8.5000},
    {"name": "Thisted", "lat": 56.9550, "lon": 8.6940},
    {"name": "Tarnby", "lat": 55.6300, "lon": 12.6000},
    {"name": "Varde", "lat": 55.6211, "lon": 8.4809},
]

WAYPOINTS = DENMARK_WAYPOINTS
LICENSE_PREFIXES = [
    "AB", "AD", "AE", "AK", "AL", "AM", "AN", "AP", "AR", "AS",
    "AT", "AV", "AX", "AZ", "BA", "BB", "BC", "BD", "BF", "BH",
    "BJ", "BK", "BL", "BM", "BN", "BP", "BR", "BS", "BT", "BV"
]

FUEL_PROFILES = [
    {
        "type": "diesel",
        "unit": "L",
        "capacity": 650.0,
        "consumption_per_km": 0.32,
        "co2_per_unit": 2.64,  # kg CO2 pr. liter diesel
    },
    {
        "type": "electric",
        "unit": "kWh",
        "capacity": 520.0,
        "consumption_per_km": 1.45,
        "co2_per_unit": 0.0,
    },
]

TRUCK_BRANDS = [
    "Mercedes",
    "MAN",
    "Volvo",
    "Tesla",
    "Scania",
    "BMC",
]

_USED_LICENSES: set[str] = set()
ACTIVE_ROUTE_SIGNATURES: set[str] = set()


def generate_license_plate() -> str:
    for _ in range(1000):
        prefix = random.choice(LICENSE_PREFIXES)
        suffix = f"{random.randint(0, 99999):05d}"
        plate = f"{prefix}{suffix}"
        if plate not in _USED_LICENSES:
            _USED_LICENSES.add(plate)
            return plate
    raise RuntimeError("Unable to generate unique license plate")


def choose_fuel_profile() -> Dict[str, float]:
    profile = random.choice(FUEL_PROFILES).copy()
    profile["capacity"] *= random.uniform(0.92, 1.08)
    profile["consumption_per_km"] *= random.uniform(0.95, 1.05)
    return profile


def route_signature(stops: List[Dict[str, float]]) -> str:
    return " -> ".join(stop["name"] for stop in stops)


def build_direct_coordinates(
    stops: List[Dict[str, float]],
    max_step_m: float = 2_500.0,
) -> Tuple[List[Coordinate], float]:
    if len(stops) < 2:
        raise ValueError("Direct route requires at least two stops")
    coordinates: List[Coordinate] = []
    total_distance = 0.0
    for idx, stop in enumerate(stops):
        lat = float(stop["lat"])
        lon = float(stop["lon"])
        if idx == 0:
            coordinates.append((lat, lon))
            continue
        previous = stops[idx - 1]
        prev_lat = float(previous["lat"])
        prev_lon = float(previous["lon"])
        segment_distance = haversine_m(prev_lat, prev_lon, lat, lon)
        total_distance += segment_distance
        steps = max(1, int(math.ceil(segment_distance / max_step_m)))
        for step_index in range(1, steps + 1):
            ratio = step_index / steps
            interpolated_lat = prev_lat + (lat - prev_lat) * ratio
            interpolated_lon = prev_lon + (lon - prev_lon) * ratio
            coordinates.append((interpolated_lat, interpolated_lon))
    if len(coordinates) < 2 or total_distance <= 0.0:
        raise RuntimeError("Unable to build direct coordinates from stops")
    return coordinates, total_distance


@dataclass
class Config:
    mqtt_host: str
    mqtt_port: int
    mqtt_topic: str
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

    @classmethod
    def from_env(cls) -> "Config":
        min_speed = float(os.getenv("MIN_SPEED_KMH", "0.0"))
        max_speed = float(os.getenv("MAX_SPEED_KMH", "80.0"))
        if max_speed <= min_speed:
            max_speed = min_speed + 5.0
        idle_probability = float(os.getenv("IDLE_PROBABILITY", "0.06"))
        if not math.isfinite(idle_probability):
            idle_probability = 0.1
        idle_probability = max(0.0, min(idle_probability, 0.5))
        raw_min_stops = int(os.getenv("ROUTE_MIN_STOPS", "2"))
        raw_max_stops = int(os.getenv("ROUTE_MAX_STOPS", "4"))
        max_waypoints = len(WAYPOINTS)
        min_stops = max(2, min(raw_min_stops, max_waypoints))
        max_stops = max(min_stops, min(raw_max_stops, max_waypoints))
        try:
            publish_interval = float(os.getenv("PUBLISH_INTERVAL_SECONDS", "2.0"))
        except (TypeError, ValueError):
            publish_interval = 2.0
        if not math.isfinite(publish_interval) or publish_interval < 0.2:
            publish_interval = 0.2

        try:
            publish_jitter = float(os.getenv("PUBLISH_JITTER_SECONDS", "0.25"))
        except (TypeError, ValueError):
            publish_jitter = 0.25
        if not math.isfinite(publish_jitter) or publish_jitter < 0.0:
            publish_jitter = 0.0
        publish_jitter = min(publish_jitter, publish_interval * 0.5)

        return cls(
            mqtt_host=os.getenv("MQTT_HOST", "mosquitto"),
            mqtt_port=int(os.getenv("MQTT_PORT", "1883")),
            mqtt_topic=os.getenv("MQTT_TOPIC", "fleet/telemetry"),
            mqtt_username=os.getenv("MQTT_USERNAME"),
            mqtt_password=os.getenv("MQTT_PASSWORD"),
            osrm_url=os.getenv("OSRM_URL", "http://osrm-denmark:5000"),
            vehicle_count=int(os.getenv("VEHICLE_COUNT", "3")),
            publish_interval=publish_interval,
            publish_jitter=publish_jitter,
            min_speed_kmh=min_speed,
            max_speed_kmh=max_speed,
            idle_probability=idle_probability,
            min_route_stops=min_stops,
            max_route_stops=max_stops,
        )


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return distance in metres between two WGS84 coordinates."""
    radius = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = phi2 - phi1
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return radius * c


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return bearing in degrees from point A to B."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_lambda = math.radians(lon2 - lon1)
    y = math.sin(d_lambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(d_lambda)
    bearing = math.degrees(math.atan2(y, x))
    return (bearing + 360.0) % 360.0


def utc_timestamp() -> str:
    """Return ISO8601 timestamp in UTC."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def choose_random_stops(config: Config, avoid: Optional[set[str]] = None) -> List[Dict[str, float]]:
    """Choose random stops inside Denmark while avoiding duplicate routes."""
    avoid = avoid or set()
    attempts = 0
    max_stops_available = len(WAYPOINTS)
    if max_stops_available < 2:
        raise RuntimeError("WAYPOINTS must contain at least two entries")

    while attempts < 25:
        stop_count = random.randint(config.min_route_stops, config.max_route_stops)
        stop_count = min(stop_count, max_stops_available)
        stops = random.sample(WAYPOINTS, stop_count)
        signature = route_signature(stops)
        if signature not in avoid:
            return stops
        attempts += 1
    raise RuntimeError("Unable to choose unique stops after multiple attempts")


def wait_for_osrm(config: Config, timeout_seconds: float = 30.0) -> bool:
    """Wait for the single OSRM service to become ready."""
    base_url = config.osrm_url.rstrip('/')
    probe_url = f"{base_url}/route/v1/driving/12.5683,55.6761;12.5800,55.6800"
    params = {"overview": "false", "steps": "false"}
    deadline = time.time() + timeout_seconds

    while time.time() < deadline:
        try:
            response = SESSION.get(probe_url, params=params, timeout=5)
            response.raise_for_status()
            data = response.json()
            if data.get("code") == "Ok":
                return True
        except requests.RequestException as exc:
            print(f"OSRM readiness check failed: {exc}", flush=True)
        time.sleep(1.0)
    return False


def fetch_route(osrm_url: str, stops: List[Dict[str, float]]) -> Dict[str, object]:
    if len(stops) < 2:
        raise ValueError("OSRM route requires at least two stops")
    signature = route_signature(stops)
    cache_key = (osrm_url, signature)
    cached = ROUTE_CACHE.get(cache_key)
    if cached:
        ROUTE_CACHE.move_to_end(cache_key)
        return {
            "coordinates": cached["coordinates"],
            "distance_m": cached["distance_m"],
            "duration_s": cached["duration_s"],
            "summary": cached["summary"],
            "stops": stops,
        }

    base_url = osrm_url.rstrip("/")
    coordinates = ";".join(f"{stop['lon']},{stop['lat']}" for stop in stops)
    params = {
        "overview": "full",
        "geometries": "geojson",
        "steps": "true",
        "annotations": "duration,distance",
    }
    url = f"{base_url}/route/v1/driving/{coordinates}"
    response = SESSION.get(url, params=params, timeout=20)
    response.raise_for_status()
    data = response.json()
    if data.get("code") != "Ok" or not data.get("routes"):
        raise RuntimeError(f"OSRM route error: {data.get('message', 'no routes returned')}")
    route = data["routes"][0]
    geometry = route.get("geometry", {})
    coords = [(pt[1], pt[0]) for pt in geometry.get("coordinates", [])]

    direct_distance_m = 0.0
    for idx in range(len(stops) - 1):
        a = stops[idx]
        b = stops[idx + 1]
        direct_distance_m += haversine_m(a["lat"], a["lon"], b["lat"], b["lon"])

    geometry_distance_m = 0.0
    if len(coords) >= 2:
        prev_lat, prev_lon = coords[0]
        for lat, lon in coords[1:]:
            geometry_distance_m += haversine_m(prev_lat, prev_lon, lat, lon)
            prev_lat, prev_lon = lat, lon

    osrm_distance = float(route.get("distance", 0.0))
    annotation_distance = 0.0
    for leg in route.get("legs", []):
        annotation = leg.get("annotation") or {}
        leg_distances = annotation.get("distance") or []
        annotation_distance += sum(
            float(value) for value in leg_distances if isinstance(value, (int, float))
        )

    route_invalid = (
        len(coords) < 2
        or geometry_distance_m <= 0.0
        or not math.isfinite(geometry_distance_m)
    )
    if not route_invalid and direct_distance_m > 0.0:
        ratio = geometry_distance_m / direct_distance_m
        if ratio > 5.0 or ratio < 0.2:
            route_invalid = True

    if route_invalid:
        coords, distance_m = build_direct_coordinates(stops)
        duration_s = 0.0
        print(
            f"OSRM returned implausible route for {signature}; using direct interpolation between stops.",
            flush=True,
        )
    else:
        candidates: List[float] = []
        for candidate in (geometry_distance_m, annotation_distance, osrm_distance, direct_distance_m):
            if isinstance(candidate, (int, float)) and math.isfinite(candidate) and candidate > 0.0:
                candidates.append(float(candidate))
        if not candidates:
            raise RuntimeError("OSRM response did not include a usable distance value")
        distance_m = candidates[0]
        duration_s = float(route.get("duration", 0.0))
    summary = " -> ".join(stop["name"] for stop in stops)
    ROUTE_CACHE[cache_key] = {
        "coordinates": coords,
        "distance_m": distance_m,
        "duration_s": duration_s,
        "summary": summary,
    }
    ROUTE_CACHE.move_to_end(cache_key)
    while len(ROUTE_CACHE) > MAX_ROUTE_CACHE_SIZE:
        ROUTE_CACHE.popitem(last=False)
    return {
        "coordinates": coords,
        "distance_m": distance_m,
        "duration_s": duration_s,
        "summary": summary,
        "stops": stops,
    }


def build_track(
    route_coords: List[Coordinate],
    base_speed_kmh: float,
    publish_interval: float,
    osrm_distance_m: float,
    min_speed_kmh: float,
    max_speed_kmh: float,
    idle_probability: float,
) -> List[Dict[str, float]]:
    if len(route_coords) < 2:
        raise ValueError("Route must contain at least two coordinates")
    distances: List[float] = []
    computed_total = 0.0
    for idx in range(len(route_coords) - 1):
        lat1, lon1 = route_coords[idx]
        lat2, lon2 = route_coords[idx + 1]
        segment_distance = haversine_m(lat1, lon1, lat2, lon2)
        distances.append(segment_distance)
        computed_total += segment_distance
    if computed_total == 0.0:
        raise RuntimeError("Route has zero length after processing")
    total_distance = osrm_distance_m if osrm_distance_m > 0 else computed_total
    if computed_total > 0:
        ratio = total_distance / computed_total
        if ratio < 0.5 or ratio > 2.0:
            total_distance = computed_total
    else:
        total_distance = osrm_distance_m
    if computed_total == 0.0:
        scale = 1.0
    else:
        scale = total_distance / computed_total
    scaled_distances = [distance * scale for distance in distances]
    base_speed_m_s = max(1.0, base_speed_kmh * 1000.0 / 3600.0)
    track: List[Dict[str, float]] = []
    cumulative_distance = 0.0
    for idx in range(len(route_coords) - 1):
        start_lat, start_lon = route_coords[idx]
        end_lat, end_lon = route_coords[idx + 1]
        segment_distance = scaled_distances[idx]
        if segment_distance == 0.0:
            continue
        steps = max(1, math.ceil(segment_distance / (base_speed_m_s * publish_interval)))
        step_distance = segment_distance / steps
        bearing = bearing_deg(start_lat, start_lon, end_lat, end_lon)
        for step_index in range(steps):
            ratio = (step_index + 1) / steps
            lat = start_lat + (end_lat - start_lat) * ratio
            lon = start_lon + (end_lon - start_lon) * ratio
            distance_travelled = cumulative_distance + step_distance * (step_index + 1)
            progress = min(1.0, distance_travelled / total_distance)
            distance_remaining = max(0.0, total_distance - distance_travelled)
            speed_m_s = step_distance / publish_interval
            step_speed_kmh = (speed_m_s * 3.6) + random.uniform(-2.5, 2.5)
            step_speed_kmh = min(max_speed_kmh, max(min_speed_kmh, step_speed_kmh))
            entry = {
                "lat": lat,
                "lon": lon,
                "bearing": bearing,
                "speed_kmh": step_speed_kmh,
                "distance_travelled_m": distance_travelled,
                "distance_remaining_m": distance_remaining,
                "progress": progress,
                "delta_m": step_distance,
            }
            track.append(entry)
            if idle_probability > 0.0 and random.random() < idle_probability:
                track.append(
                    {
                        "lat": lat,
                        "lon": lon,
                        "bearing": bearing,
                        "speed_kmh": 0.0,
                        "distance_travelled_m": distance_travelled,
                        "distance_remaining_m": distance_remaining,
                        "progress": progress,
                        "delta_m": 0.0,
                    }
                )
        cumulative_distance += segment_distance
    if not track:
        raise RuntimeError("Unable to generate track samples for route")
    track[-1].update(
        {
            "lat": route_coords[-1][0],
            "lon": route_coords[-1][1],
            "speed_kmh": 0.0,
            "distance_travelled_m": total_distance,
            "distance_remaining_m": 0.0,
            "progress": 1.0,
        }
    )
    total_steps = len(track)
    for idx, entry in enumerate(track):
        remaining_steps = total_steps - idx - 1
        entry["eta_seconds"] = remaining_steps * publish_interval
    return track



class VehicleSimulator:
    def __init__(self, vehicle_id: str, config: Config):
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
        self.fuel_profile = choose_fuel_profile()
        self.energy_unit = self.fuel_profile["unit"]
        self.energy_capacity = float(self.fuel_profile["capacity"])
        self.energy_consumption_per_km = float(self.fuel_profile["consumption_per_km"])
        self.co2_per_unit = float(self.fuel_profile["co2_per_unit"])
        self.energy_level = self.energy_capacity * random.uniform(0.6, 0.95)
        self.odometer_km = random.uniform(180_000.0, 620_000.0)
        self.co2_emission_kg = 0.0
        self.reset()

    def reset(self) -> None:
        if self.route_signature:
            ACTIVE_ROUTE_SIGNATURES.discard(self.route_signature)
            self.route_signature = None
        if self.energy_level < self.energy_capacity * 0.2:
            self.energy_level = self.energy_capacity * random.uniform(0.75, 0.95)
        attempts = 0
        max_attempts = 8
        while attempts < max_attempts:
            stops = choose_random_stops(self.config, ACTIVE_ROUTE_SIGNATURES)
            signature = route_signature(stops)
            ACTIVE_ROUTE_SIGNATURES.add(signature)

            route_data: Optional[Dict[str, object]] = None
            try:
                route_data = fetch_route(self.config.osrm_url, stops)
            except Exception as exc:
                print(f"[{self.vehicle_id}] Route fetch failed (attempt {attempts + 1}): {exc}. Falling back to direct interpolation.", flush=True)

            if route_data is None:
                try:
                    coordinates, distance_m = build_direct_coordinates(stops)
                except Exception as interpolation_exc:
                    ACTIVE_ROUTE_SIGNATURES.discard(signature)
                    attempts += 1
                    print(f"[{self.vehicle_id}] Direct route build failed (attempt {attempts}): {interpolation_exc}", flush=True)
                    time.sleep(1)
                    continue
                route_data = {
                    "coordinates": coordinates,
                    "distance_m": distance_m,
                    "summary": " -> ".join(stop["name"] for stop in stops),
                }

            base_speed = random.uniform(self.config.min_speed_kmh, self.config.max_speed_kmh)
            try:
                track = build_track(
                    route_coords=route_data["coordinates"],
                    base_speed_kmh=base_speed,
                    publish_interval=self.publish_interval,
                    osrm_distance_m=float(route_data.get("distance_m", 0.0)),
                    min_speed_kmh=self.config.min_speed_kmh,
                    max_speed_kmh=self.config.max_speed_kmh,
                    idle_probability=self.config.idle_probability,
                )
            except Exception as exc:
                ACTIVE_ROUTE_SIGNATURES.discard(signature)
                attempts += 1
                print(f"[{self.vehicle_id}] Track build failed (attempt {attempts}): {exc}", flush=True)
                time.sleep(1)
                continue

            self.route_meta = {
                "route_id": uuid.uuid4().hex[:8],
                "summary": route_data["summary"],
                "distance_m": route_data["distance_m"],
                "duration_s": len(track) * self.publish_interval,
                "base_speed_kmh": base_speed,
                "stops": stops,
            }
            self.track = track
            self._cursor = 0
            self._post_route_idle_steps = 0
            self.route_signature = signature
            print(
                f"[{self.vehicle_id}] {self.route_meta['route_id']} {self.route_meta['summary']} "
                f"{self.route_meta['distance_m'] / 1000:.1f} km at {base_speed:.0f} km/h",
                flush=True,
            )
            return

        raise RuntimeError(f"{self.vehicle_id}: unable to prepare route after multiple attempts")

    def _build_payload(self, sample: Dict[str, float], status: str) -> Dict[str, object]:
        progress = sample.get("progress", 0.0)
        distance_remaining = sample.get("distance_remaining_m", 0.0)
        eta_seconds = sample.get("eta_seconds", 0.0)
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


def setup_mqtt_client(config: Config) -> mqtt.Client:
    client = mqtt.Client(client_id=f"simulator-{uuid.uuid4().hex[:8]}")
    if config.mqtt_username:
        client.username_pw_set(config.mqtt_username, config.mqtt_password)

    max_inflight = max(20, config.vehicle_count * 2)
    client.max_inflight_messages_set(max_inflight)
    client.max_queued_messages_set(max(200, config.vehicle_count * 6))
    client.reconnect_delay_set(min_delay=1, max_delay=12)

    def handle_disconnect(_client: mqtt.Client, _userdata, rc: int) -> None:
        if rc != 0:
            print(f"MQTT client disconnected unexpectedly (rc={rc}); attempting to reconnect.", flush=True)

    client.on_disconnect = handle_disconnect

    attempt = 0
    while attempt < 5:
        try:
            client.connect(config.mqtt_host, config.mqtt_port, keepalive=60)
            client.loop_start()
            return client
        except Exception as exc:
            attempt += 1
            print(
                f"MQTT connection attempt {attempt} to {config.mqtt_host}:{config.mqtt_port} failed: {exc}",
                flush=True,
            )
            time.sleep(1 + attempt)
    raise RuntimeError("Unable to establish MQTT connection after multiple attempts")


def main() -> None:
    config = Config.from_env()
    seed_value = os.getenv("SIMULATOR_SEED")
    if seed_value:
        try:
            random.seed(int(seed_value))
        except ValueError:
            random.seed(seed_value)
    if not wait_for_osrm(config):
        print("OSRM service did not become ready; exiting.", flush=True)
        sys.exit(1)
    try:
        client = setup_mqtt_client(config)
    except Exception as exc:
        print(f"Failed to connect to MQTT broker: {exc}", flush=True)
        sys.exit(1)
    vehicles: List[VehicleSimulator] = []
    for idx in range(config.vehicle_count):
        custom_id = os.getenv(f"VEHICLE_ID_{idx + 1}")
        vehicle_id = custom_id or f"VEH-{idx + 1:03d}"
        try:
            vehicles.append(VehicleSimulator(vehicle_id, config))
        except Exception as exc:
            print(f"Failed to initialise {vehicle_id}: {exc}", flush=True)
    if not vehicles:
        print("No vehicles initialised; exiting.", flush=True)
        client.loop_stop()
        client.disconnect()
        sys.exit(1)
    print(
        f"Publishing telemetry for {len(vehicles)} vehicle(s) to topic '{config.mqtt_topic}' "
        f"on {config.mqtt_host}:{config.mqtt_port}",
        flush=True,
    )
    try:
        while True:
            loop_start = time.time()
            for vehicle in vehicles:
                payload = vehicle.advance()
                if payload is None:
                    vehicle.reset()
                    payload = vehicle.advance()
                    if payload is None:
                        continue
                message = json.dumps(payload, separators=(",", ":"), ensure_ascii=True)
                publish_result = client.publish(config.mqtt_topic, payload=message, qos=0, retain=False)
                if publish_result.rc != mqtt.MQTT_ERR_SUCCESS:
                    print(
                        f"[{vehicle.vehicle_id}] MQTT publish failed with rc={publish_result.rc}",
                        flush=True,
                    )
                position = payload["position"]
                if payload["fuel_type"] == "electric":
                    energy_label = f"energy={payload['fuel_level_percent']:.1f}%"
                else:
                    energy_label = f"fuel={payload['fuel_level_percent']:.1f}%"
                print(
                    f"[{vehicle.vehicle_id}] {payload['number_plate']} type={payload['fuel_type']} "
                    f"speed={payload['speed_kmh']:.1f}km/h {energy_label} "
                    f"odo={payload['odometer_km']:.0f}km progress={payload['progress'] * 100:.1f}% "
                    f"lat={position['lat']:.6f} lon={position['lon']:.6f}",
                    flush=True,
                )
            elapsed = time.time() - loop_start
            base_sleep = max(0.0, config.publish_interval - elapsed)
            if base_sleep > 0:
                jitter = 0.0
                if config.publish_jitter > 0.0:
                    jitter = random.uniform(-config.publish_jitter, config.publish_jitter)
                time.sleep(max(0.0, base_sleep + jitter))
    except KeyboardInterrupt:
        print("Simulation interrupted by user.", flush=True)
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
