import json
import math
import os
import random
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import paho.mqtt.client as mqtt
import requests

Coordinate = Tuple[float, float]

# Categorized waypoints by country for better distribution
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
]

NORWAY_WAYPOINTS = [
    {"name": "Oslo", "lat": 59.9139, "lon": 10.7522},
    {"name": "Bergen", "lat": 60.3913, "lon": 5.3221},
    {"name": "Stavanger", "lat": 58.9690, "lon": 5.7331},
    {"name": "Trondheim", "lat": 63.4305, "lon": 10.3951},
    {"name": "Kristiansand", "lat": 58.1467, "lon": 7.9956},
    {"name": "Tromso", "lat": 69.6492, "lon": 18.9553},
    {"name": "Drammen", "lat": 59.7439, "lon": 10.2045},
    {"name": "Sandnes", "lat": 58.8524, "lon": 5.7352},
    {"name": "Fredrikstad", "lat": 59.2181, "lon": 10.9298},
    {"name": "Sarpsborg", "lat": 59.2839, "lon": 11.1097},
    {"name": "Skien", "lat": 59.2099, "lon": 9.6089},
    {"name": "Sandefjord", "lat": 59.1311, "lon": 10.2167},
    {"name": "Haugesund", "lat": 59.4138, "lon": 5.2680},
    {"name": "Tonsberg", "lat": 59.2670, "lon": 10.4076},
    {"name": "Moss", "lat": 59.4350, "lon": 10.6567},
    {"name": "Arendal", "lat": 58.4617, "lon": 8.7722},
    {"name": "Bodo", "lat": 67.2804, "lon": 14.4049},
    {"name": "Alesund", "lat": 62.4722, "lon": 6.1549},
    {"name": "Molde", "lat": 62.7375, "lon": 7.1591},
    {"name": "Lillehammer", "lat": 61.1153, "lon": 10.4662},
    {"name": "Hamar", "lat": 60.7945, "lon": 11.0680},
    {"name": "Larvik", "lat": 59.0535, "lon": 10.0349},
    {"name": "Halden", "lat": 59.1344, "lon": 11.3877},
    {"name": "Kongsberg", "lat": 59.6686, "lon": 9.6503},
    {"name": "Harstad", "lat": 68.7989, "lon": 16.5411},
    {"name": "Porsgrunn", "lat": 59.1404, "lon": 9.6561},
]

SWEDEN_WAYPOINTS = [
    {"name": "Stockholm", "lat": 59.3293, "lon": 18.0686},
    {"name": "Gothenburg", "lat": 57.7089, "lon": 11.9746},
    {"name": "Malmo", "lat": 55.6049, "lon": 13.0038},
    {"name": "Uppsala", "lat": 59.8586, "lon": 17.6389},
    {"name": "Vasteras", "lat": 59.6099, "lon": 16.5448},
    {"name": "Orebro", "lat": 59.2741, "lon": 15.2066},
    {"name": "Linkoping", "lat": 58.4108, "lon": 15.6214},
    {"name": "Helsingborg", "lat": 56.0465, "lon": 12.6945},
    {"name": "Jonkoping", "lat": 57.7826, "lon": 14.1618},
    {"name": "Karlstad", "lat": 59.4022, "lon": 13.5115},
    {"name": "Lulea", "lat": 65.5848, "lon": 22.1547},
    {"name": "Norrkoping", "lat": 58.5877, "lon": 16.1924},
    {"name": "Umea", "lat": 63.8258, "lon": 20.2630},
    {"name": "Gavle", "lat": 60.6749, "lon": 17.1413},
    {"name": "Boras", "lat": 57.7210, "lon": 12.9401},
    {"name": "Eskilstuna", "lat": 59.3707, "lon": 16.5077},
    {"name": "Sodertalje", "lat": 59.1955, "lon": 17.6253},
    {"name": "Halmstad", "lat": 56.6745, "lon": 12.8571},
    {"name": "Sundsvall", "lat": 62.3908, "lon": 17.3069},
    {"name": "Vaxjo", "lat": 56.8787, "lon": 14.8059},
    {"name": "Karlskrona", "lat": 56.1612, "lon": 15.5869},
    {"name": "Kristianstad", "lat": 56.0294, "lon": 14.1567},
    {"name": "Lund", "lat": 55.7047, "lon": 13.1910},
    {"name": "Trollhattan", "lat": 58.2837, "lon": 12.2886},
    {"name": "Ostersund", "lat": 63.1792, "lon": 14.6357},
    {"name": "Falun", "lat": 60.6066, "lon": 15.6263},
    {"name": "Skelleftea", "lat": 64.7507, "lon": 20.9529},
    {"name": "Kalmar", "lat": 56.6634, "lon": 16.3567},
    {"name": "Visby", "lat": 57.6348, "lon": 18.2948},
    {"name": "Angelholm", "lat": 56.2428, "lon": 12.8621},
]

WAYPOINTS = DENMARK_WAYPOINTS + NORWAY_WAYPOINTS + SWEDEN_WAYPOINTS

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
        "co2_per_unit": 2.64,  # kg CO2 per liter of diesel
    },
    {
        "type": "electric",
        "unit": "kWh",
        "capacity": 520.0,
        "consumption_per_km": 1.45,
        "co2_per_unit": 0.0,
    },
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

@dataclass
class Config:
    mqtt_host: str
    mqtt_port: int
    mqtt_topic: str
    mqtt_username: Optional[str]
    mqtt_password: Optional[str]
    osrm_denmark_url: str
    osrm_norway_url: str
    osrm_sweden_url: str
    vehicle_count: int
    publish_interval: float
    min_speed_kmh: float
    max_speed_kmh: float
    min_route_stops: int
    max_route_stops: int

    @classmethod
    def from_env(cls) -> "Config":
        min_speed = float(os.getenv("MIN_SPEED_KMH", "30.0"))
        max_speed = float(os.getenv("MAX_SPEED_KMH", "80.0"))
        if max_speed <= min_speed:
            max_speed = min_speed + 5.0
        raw_min_stops = int(os.getenv("ROUTE_MIN_STOPS", "2"))
        raw_max_stops = int(os.getenv("ROUTE_MAX_STOPS", "4"))
        max_waypoints = len(WAYPOINTS)
        min_stops = max(2, min(raw_min_stops, max_waypoints))
        max_stops = max(min_stops, min(raw_max_stops, max_waypoints))
        return cls(
            mqtt_host=os.getenv("MQTT_HOST", "mosquitto"),
            mqtt_port=int(os.getenv("MQTT_PORT", "1883")),
            mqtt_topic=os.getenv("MQTT_TOPIC", "fleet/telemetry"),
            mqtt_username=os.getenv("MQTT_USERNAME"),
            mqtt_password=os.getenv("MQTT_PASSWORD"),
            osrm_denmark_url=os.getenv("OSRM_DENMARK_URL", "http://osrm-denmark:5000"),
            osrm_norway_url=os.getenv("OSRM_NORWAY_URL", "http://osrm-norway:5000"),
            osrm_sweden_url=os.getenv("OSRM_SWEDEN_URL", "http://osrm-sweden:5000"),
            vehicle_count=int(os.getenv("VEHICLE_COUNT", "3")),
            publish_interval=float(os.getenv("PUBLISH_INTERVAL_SECONDS", "1.0")),
            min_speed_kmh=min_speed,
            max_speed_kmh=max_speed,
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


def get_country_for_location(lat: float, lon: float) -> str:
    """Determine which country a location is in based on rough boundaries."""
    # Denmark: roughly 54.5-58N, 8-15.5E
    if 54.5 <= lat <= 58.0 and 8.0 <= lon <= 15.5:
        return "denmark"
    # Norway: roughly 58-71N, 4.5-31E (but west of Sweden)
    elif 58.0 <= lat <= 71.5 and 4.5 <= lon <= 31.0 and lon < 12.0:
        return "norway"
    # Sweden: roughly 55-69N, 11-24E
    elif 55.0 <= lat <= 69.5 and 11.0 <= lon <= 24.0:
        return "sweden"
    # Default to closest by longitude for border cases
    elif lon < 11.0:
        return "norway"
    elif lon > 15.0:
        return "sweden"
    else:
        return "denmark"


def get_osrm_url_for_stops(config: Config, stops: List[Dict[str, float]]) -> str:
    """Determine which OSRM service to use based on stop locations."""
    if not stops:
        return config.osrm_denmark_url

    # Count stops per country
    country_counts = {"denmark": 0, "norway": 0, "sweden": 0}
    for stop in stops:
        country = get_country_for_location(stop["lat"], stop["lon"])
        country_counts[country] += 1

    # Use the OSRM service for the country with the most stops
    primary_country = max(country_counts, key=country_counts.get)

    if primary_country == "norway":
        return config.osrm_norway_url
    elif primary_country == "sweden":
        return config.osrm_sweden_url
    else:
        return config.osrm_denmark_url


def choose_random_stops(config: Config, avoid: Optional[set[str]] = None, prefer_country: Optional[str] = None) -> List[Dict[str, float]]:
    """Choose random stops, optionally preferring stops within a specific country for more realistic routes."""
    avoid = avoid or set()
    attempts = 0

    # 80% chance to stay within one country if prefer_country is specified
    use_single_country = prefer_country and random.random() < 0.8

    while attempts < 25:
        stop_count = random.randint(config.min_route_stops, config.max_route_stops)

        if use_single_country:
            # Choose stops from the preferred country
            if prefer_country == "denmark":
                waypoint_pool = DENMARK_WAYPOINTS
            elif prefer_country == "norway":
                waypoint_pool = NORWAY_WAYPOINTS
            elif prefer_country == "sweden":
                waypoint_pool = SWEDEN_WAYPOINTS
            else:
                waypoint_pool = WAYPOINTS

            # Ensure we don't try to sample more than available
            if len(waypoint_pool) < stop_count:
                stop_count = min(stop_count, len(waypoint_pool))

            stops = random.sample(waypoint_pool, stop_count)
        else:
            # Mix stops from different countries (for cross-border routes)
            stops = random.sample(WAYPOINTS, stop_count)

        signature = route_signature(stops)
        if signature not in avoid:
            return stops
        attempts += 1
    raise RuntimeError("Unable to choose unique stops after multiple attempts")

def wait_for_osrm(config: Config, timeout_seconds: float = 30.0) -> bool:
    """Wait for all OSRM services to become ready."""
    services = {
        "Denmark": config.osrm_denmark_url,
        "Norway": config.osrm_norway_url,
        "Sweden": config.osrm_sweden_url,
    }

    params = {"overview": "false", "steps": "false"}
    deadline = time.time() + timeout_seconds

    ready_services = set()

    while time.time() < deadline and len(ready_services) < len(services):
        for name, base_url in services.items():
            if name in ready_services:
                continue

            # Use a probe location roughly in each country
            if name == "Denmark":
                probe_url = f"{base_url.rstrip('/')}/route/v1/driving/12.5683,55.6761;12.5800,55.6800"
            elif name == "Norway":
                probe_url = f"{base_url.rstrip('/')}/route/v1/driving/10.7522,59.9139;10.7600,59.9200"
            else:  # Sweden
                probe_url = f"{base_url.rstrip('/')}/route/v1/driving/18.0686,59.3293;18.0800,59.3350"

            try:
                response = requests.get(probe_url, params=params, timeout=5)
                response.raise_for_status()
                data = response.json()
                if data.get("code") == "Ok":
                    ready_services.add(name)
                    print(f"OSRM {name} service is ready", flush=True)
            except requests.RequestException:
                pass  # Will retry

        if len(ready_services) < len(services):
            time.sleep(1.0)

    all_ready = len(ready_services) == len(services)
    if not all_ready:
        missing = set(services.keys()) - ready_services
        print(f"Warning: OSRM services not ready: {', '.join(missing)}", flush=True)

    return all_ready


def fetch_route(osrm_url: str, stops: List[Dict[str, float]]) -> Dict[str, object]:
    if len(stops) < 2:
        raise ValueError("OSRM route requires at least two stops")
    base_url = osrm_url.rstrip("/")
    coordinates = ";".join(f"{stop['lon']},{stop['lat']}" for stop in stops)
    params = {
        "overview": "full",
        "geometries": "geojson",
        "steps": "true",
        "annotations": "duration,distance",
    }
    url = f"{base_url}/route/v1/driving/{coordinates}"
    response = requests.get(url, params=params, timeout=20)
    response.raise_for_status()
    data = response.json()
    if data.get("code") != "Ok" or not data.get("routes"):
        raise RuntimeError(f"OSRM route error: {data.get('message', 'no routes returned')}")
    route = data["routes"][0]
    geometry = route.get("geometry", {})
    coords = [(pt[1], pt[0]) for pt in geometry.get("coordinates", [])]
    if len(coords) < 2:
        raise RuntimeError("OSRM returned too few coordinates for a route")
    distance_m = float(route.get("distance", 0.0))
    duration_s = float(route.get("duration", 0.0))
    return {
        "coordinates": coords,
        "distance_m": distance_m,
        "duration_s": duration_s,
        "summary": " -> ".join(stop["name"] for stop in stops),
        "stops": stops,
    }


def build_track(
    route_coords: List[Coordinate],
    base_speed_kmh: float,
    publish_interval: float,
    osrm_distance_m: float,
    min_speed_kmh: float,
    max_speed_kmh: float,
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
            track.append(
                {
                    "lat": lat,
                    "lon": lon,
                    "bearing": bearing,
                    "speed_kmh": step_speed_kmh,
                    "distance_travelled_m": distance_travelled,
                    "distance_remaining_m": distance_remaining,
                    "progress": progress,
                    "delta_m": step_distance,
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
        self.route_signature: Optional[str] = None
        self.number_plate = generate_license_plate()
        self.fuel_profile = choose_fuel_profile()
        self.energy_unit = self.fuel_profile["unit"]
        self.energy_capacity = float(self.fuel_profile["capacity"])
        self.energy_consumption_per_km = float(self.fuel_profile["consumption_per_km"])
        self.co2_per_unit = float(self.fuel_profile["co2_per_unit"])
        self.energy_level = self.energy_capacity * random.uniform(0.6, 0.95)
        self.odometer_km = random.uniform(180_000.0, 620_000.0)
        self.co2_emission_kg = 0.0  # Changed from g to kg for clarity
        # Assign each vehicle to a preferred country for more realistic distribution
        self.preferred_country = random.choice(["denmark", "norway", "sweden"])
        self.reset()

    def reset(self) -> None:
        if self.route_signature:
            ACTIVE_ROUTE_SIGNATURES.discard(self.route_signature)
            self.route_signature = None
        if self.energy_level < self.energy_capacity * 0.2:
            self.energy_level = self.energy_capacity * random.uniform(0.75, 0.95)
        attempts = 0
        while attempts < 5:
            stops = choose_random_stops(self.config, ACTIVE_ROUTE_SIGNATURES, prefer_country=self.preferred_country)
            osrm_url = get_osrm_url_for_stops(self.config, stops)
            try:
                route = fetch_route(osrm_url, stops)
            except Exception as exc:  # noqa: BLE001 - log and retry
                attempts += 1
                print(f"[{self.vehicle_id}] Route fetch failed (attempt {attempts}): {exc}", flush=True)
                time.sleep(1)
                continue
            base_speed = random.uniform(self.config.min_speed_kmh, self.config.max_speed_kmh)
            try:
                track = build_track(
                    route_coords=route["coordinates"],
                    base_speed_kmh=base_speed,
                    publish_interval=self.publish_interval,
                    osrm_distance_m=route["distance_m"],
                    min_speed_kmh=self.config.min_speed_kmh,
                    max_speed_kmh=self.config.max_speed_kmh,
                )
            except Exception as exc:  # noqa: BLE001 - log and retry
                attempts += 1
                print(f"[{self.vehicle_id}] Track build failed (attempt {attempts}): {exc}", flush=True)
                time.sleep(1)
                continue
            self.route_meta = {
                "route_id": uuid.uuid4().hex[:8],
                "summary": route["summary"],
                "distance_m": route["distance_m"],
                "duration_s": len(track) * self.publish_interval,
                "base_speed_kmh": base_speed,
                "stops": route["stops"],
            }
            self.track = track
            self._cursor = 0
            self.route_signature = route_signature(route["stops"])
            ACTIVE_ROUTE_SIGNATURES.add(self.route_signature)
            print(
                f"[{self.vehicle_id}] {self.route_meta['route_id']} {self.route_meta['summary']} "
                f"{self.route_meta['distance_m'] / 1000:.1f} km at {base_speed:.0f} km/h",
                flush=True,
            )
            return
        raise RuntimeError(f"{self.vehicle_id}: unable to prepare route after multiple attempts")

    def advance(self) -> Optional[Dict[str, object]]:
        if self._cursor >= len(self.track):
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
            # Calculate CO2 emissions in kg (co2_per_unit is already in kg)
            self.co2_emission_kg += consumed * self.co2_per_unit
        status = "arrived" if self._cursor >= len(self.track) else "en_route"
        progress = sample["progress"]
        energy_percent = (self.energy_level / self.energy_capacity * 100.0) if self.energy_capacity else 0.0
        payload = {
            "telemetry_id": uuid.uuid4().hex,
            "vehicle_id": self.vehicle_id,
            "number_plate": self.number_plate,
            "fuel_type": self.fuel_profile["type"],
            "fuel_unit": self.energy_unit,
            "fuel_capacity": round(self.energy_capacity, 1),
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
                "lat": round(sample["lat"], 6),
                "lon": round(sample["lon"], 6),
            },
            "speed_kmh": round(sample["speed_kmh"], 1),
            "heading_deg": round(sample["bearing"], 1),
            "distance_travelled_m": round(sample["distance_travelled_m"], 1),
            "distance_remaining_m": round(sample["distance_remaining_m"], 1),
            "progress": round(progress, 4),
            "eta_seconds": round(sample["eta_seconds"], 1),
            "stops": self.route_meta["stops"],
        }
        return payload


def setup_mqtt_client(config: Config) -> mqtt.Client:
    client = mqtt.Client(client_id=f"simulator-{uuid.uuid4().hex[:8]}")
    if config.mqtt_username:
        client.username_pw_set(config.mqtt_username, config.mqtt_password)
    attempt = 0
    while attempt < 5:
        try:
            client.connect(config.mqtt_host, config.mqtt_port, keepalive=60)
            client.loop_start()
            return client
        except Exception as exc:  # noqa: BLE001 - log and retry
            attempt += 1
            print(
                f"MQTT connection attempt {attempt} to {config.mqtt_host}:{config.mqtt_port} failed: {exc}",
                flush=True,
            )
            time.sleep(2)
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
        print("OSRM services did not become ready; exiting.", flush=True)
        return
    try:
        client = setup_mqtt_client(config)
    except Exception as exc:  # noqa: BLE001 - already logged
        print(f"Failed to connect to MQTT broker: {exc}", flush=True)
        return
    vehicles: List[VehicleSimulator] = []
    for idx in range(config.vehicle_count):
        custom_id = os.getenv(f"VEHICLE_ID_{idx + 1}")
        vehicle_id = custom_id or f"VEH-{idx + 1:03d}"
        try:
            vehicles.append(VehicleSimulator(vehicle_id, config))
        except Exception as exc:  # noqa: BLE001 - log and skip
            print(f"Failed to initialise {vehicle_id}: {exc}", flush=True)
    if not vehicles:
        print("No vehicles initialised; exiting.", flush=True)
        client.loop_stop()
        client.disconnect()
        return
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
                client.publish(config.mqtt_topic, payload=message, qos=0, retain=False)
                position = payload["position"]
                print(
                    f"[{vehicle.vehicle_id}] {payload['number_plate']} type={payload['fuel_type']} "
                    f"speed={payload['speed_kmh']:.1f}km/h energy={payload['fuel_level_percent']:.1f}% "
                    f"odo={payload['odometer_km']:.0f}km progress={payload['progress'] * 100:.1f}%",
                    flush=True,
                )
            elapsed = time.time() - loop_start
            sleep_time = max(0.0, config.publish_interval - elapsed)
            if sleep_time > 0:
                time.sleep(sleep_time)
    except KeyboardInterrupt:
        print("Simulation interrupted by user.", flush=True)
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()


















