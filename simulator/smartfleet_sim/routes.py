from __future__ import annotations

import math
import random
import time
from collections import OrderedDict
from typing import Dict, List, Optional, Tuple

import requests

from .config import Config
from .utils import bearing_deg, haversine_m

Coordinate = Tuple[float, float]

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SmartFleetSimulator/1.0"})
MAX_ROUTE_CACHE_SIZE = 128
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
    {"name": "Skaelskor", "lat": 55.2490, "lon": 11.2960},
    {"name": "Skive", "lat": 56.5650, "lon": 9.0170},
    {"name": "Skjern", "lat": 55.9500, "lon": 8.5000},
    {"name": "Thisted", "lat": 56.9550, "lon": 8.6940},
    {"name": "Tarnby", "lat": 55.6300, "lon": 12.6000},
    {"name": "Varde", "lat": 55.6211, "lon": 8.4809},
]

WAYPOINTS = DENMARK_WAYPOINTS

LICENSE_PREFIXES = [
    "AB",
    "AD",
    "AE",
    "AK",
    "AL",
    "AM",
    "AN",
    "AP",
    "AR",
    "AS",
    "AT",
    "AV",
    "AX",
    "AZ",
    "BA",
    "BB",
    "BC",
    "BD",
    "BF",
    "BH",
    "BJ",
    "BK",
    "BL",
    "BM",
    "BN",
    "BP",
    "BR",
    "BS",
    "BT",
    "BV",
]

FUEL_PROFILES = [
    {
        "type": "diesel",
        "unit": "L",
        "capacity": 650.0,
        "consumption_per_km": 0.32,
        "co2_per_unit": 2.64,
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


def generate_license_plate() -> str:
    for _ in range(1000):
        prefix = random.choice(LICENSE_PREFIXES)
        suffix = f"{random.randint(0, 99999):05d}"
        plate = f"{prefix}{suffix}"
        if plate not in _USED_LICENSES:
            _USED_LICENSES.add(plate)
            return plate
    raise RuntimeError("Unable to generate unique license plate")


def choose_fuel_profile(preferred_type: Optional[str] = None) -> Dict[str, float]:
    selected: Optional[Dict[str, float]] = None
    if preferred_type:
        preferred_lower = preferred_type.lower()
        for candidate in FUEL_PROFILES:
            if candidate["type"].lower() == preferred_lower:
                selected = candidate
                break
    if selected is None:
        selected = random.choice(FUEL_PROFILES)
    profile = selected.copy()
    profile["capacity"] *= random.uniform(0.92, 1.08)
    profile["consumption_per_km"] *= random.uniform(0.95, 1.05)
    return profile


def sample_preferred_speed(min_speed: float, max_speed: float) -> float:
    if not math.isfinite(min_speed):
        min_speed = 0.0
    if not math.isfinite(max_speed):
        max_speed = 80.0
    min_clamped = max(0.0, min_speed)
    max_clamped = max(min_clamped + 1.0, max_speed)

    preferred_low = max(min_clamped, max_clamped * 0.55)
    preferred_high = max(max_clamped * 0.9, preferred_low + 5.0)
    high_range_available = preferred_high > preferred_low

    fast_bias = random.random()
    if high_range_available and fast_bias < 0.82:
        mode = max(preferred_high - (preferred_high - preferred_low) * 0.15, preferred_low)
        sample = random.triangular(preferred_low, max_clamped, mode)
    elif high_range_available and fast_bias < 0.97:
        mode = max_clamped
        ceiling = max_clamped * 1.05
        sample = random.triangular(preferred_low, ceiling, mode)
    else:
        mode = (min_clamped + max_clamped) * 0.7
        sample = random.triangular(min_clamped, max_clamped, mode)

    return max(min_clamped, min(max_clamped, sample))


def route_signature(stops: List[Dict[str, float]]) -> str:
    parts: List[str] = []
    for index, stop in enumerate(stops):
        name_raw = stop.get("name") or stop.get("label") or f"stop-{index + 1}"
        name = str(name_raw).strip().lower()
        try:
            lat = float(stop.get("lat", stop.get("latitude")))
            lon = float(stop.get("lon", stop.get("longitude")))
        except (TypeError, ValueError):
            lat = float(index)
            lon = float(index)
        parts.append(f"{name or f'stop-{index + 1}'}@{lat:.4f},{lon:.4f}")
    return " | ".join(parts)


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


def choose_random_stops(config: Config, avoid: Optional[set[str]] = None) -> List[Dict[str, float]]:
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
    base_url = config.osrm_url.rstrip("/")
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

    trimmed_url = osrm_url.strip()
    if not trimmed_url:
        raise RuntimeError("OSRM_URL must be provided")
    attempts = 0
    last_error: Optional[Exception] = None
    while attempts < 3:
        try:
            return _request_osrm_route(trimmed_url, stops)
        except Exception as exc:  # noqa: PERF203
            last_error = exc
            attempts += 1
            time.sleep(0.25 * attempts)
    raise last_error if last_error is not None else RuntimeError("Unable to fetch OSRM route after retries")


def _request_osrm_route(osrm_url: str, stops: List[Dict[str, float]]) -> Dict[str, object]:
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

    missing_geometry = len(coords) < 2 or geometry_distance_m <= 0.0 or not math.isfinite(geometry_distance_m)
    suspicious_geometry = False
    if not missing_geometry and direct_distance_m > 0.0:
        ratio = geometry_distance_m / direct_distance_m
        suspicious_geometry = ratio > 12.0 or ratio < 0.35

    if missing_geometry:
        raise RuntimeError("OSRM response missing usable geometry")
    candidates: List[float] = []
    for candidate in (geometry_distance_m, annotation_distance, osrm_distance, direct_distance_m):
        if isinstance(candidate, (int, float)) and math.isfinite(candidate) and candidate > 0.0:
            candidates.append(float(candidate))
    if not candidates:
        raise RuntimeError("OSRM response did not include a usable distance value")
    distance_m = candidates[0]
    if suspicious_geometry and geometry_distance_m > 0.0:
        distance_m = geometry_distance_m
        print(
            f"OSRM distance differed sharply from straight line for {signature}; "
            "using geometry distance to stick to provided route.",
            flush=True,
        )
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
    speed_ceiling_kmh = max_speed_kmh + max(5.0, max_speed_kmh * 0.2)
    overspeed_ceiling_kmh = max_speed_kmh + max(20.0, max_speed_kmh * 0.4)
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
            speed_variation = random.uniform(-1.0, 6.0)
            step_speed_kmh = (speed_m_s * 3.6) + speed_variation
            if random.random() < 0.08:
                step_speed_kmh += random.uniform(3.0, 12.0)
            # Occasional aggressive bursts to test speeding alarms.
            if random.random() < 0.25:
                step_speed_kmh += random.uniform(8.0, 28.0)
            capped_speed = max(min_speed_kmh, min(speed_ceiling_kmh, step_speed_kmh))
            if capped_speed < step_speed_kmh:
                # Allow rare overshoots beyond the normal ceiling to exercise alarms.
                step_speed_kmh = min(overspeed_ceiling_kmh, step_speed_kmh)
            else:
                step_speed_kmh = capped_speed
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
