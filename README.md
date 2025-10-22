# smart-fleet-insight-backend

Backend stack for the Smart Fleet Insight simulator.

## 1. Prepare the Denmark OSRM dataset (run once)

1. Download the latest Denmark extract e.g. (`denmark-251016.osm.pbf`) from [Geofabrik](https://download.geofabrik.de/europe/denmark.html), and place it in `simulator/osrm/`.
2. From the repository root, preprocess the map with the official OSRM Docker image. The following should be done:

```bash
mkdir -p simulator/osrm

# extract
docker run -t -v "${PWD}:/data" ghcr.io/project-osrm/osrm-backend   osrm-extract -p /opt/car.lua /data/simulator/osrm/denmark-251016.osm.pbf || echo "osrm-extract failed"

# partition
docker run -t -v "${PWD}:/data" ghcr.io/project-osrm/osrm-backend   osrm-partition /data/simulator/osrm/denmark-251016.osrm || echo "osrm-partition failed"

# customise
docker run -t -v "${PWD}:/data" ghcr.io/project-osrm/osrm-backend   osrm-customize /data/simulator/osrm/denmark-251016.osrm || echo "osrm-customize failed"
```

The commands create `denmark-251016.osrm` and related files in `simulator/osrm/`. Only for new pullers of the repository to be able to run the project.

## 2. Start the stack

```bash
docker compose up --build
```

Services launched:

- **mosquitto** � MQTT broker on `localhost:1883` (TCP) and `localhost:9001` (WebSocket).
- **osrm** � Denmark OSRM router on `http://localhost:5001`.
- **simulator** � Publishes telemetry to `fleet/telemetry` every second by default.

## 3. Adjust simulator behaviour

All knobs live in `docker-compose.yml` under the `simulator` service:

- `VEHICLE_COUNT` – number of concurrent trucks (default 100).
- `ROUTE_MIN_STOPS` / `ROUTE_MAX_STOPS` – number of Danish stops per trip.
- `PUBLISH_INTERVAL_SECONDS`, `MIN_SPEED_KMH` (default 0), `MAX_SPEED_KMH` (default 80), `IDLE_PROBABILITY` (chance a truck pauses for a tick; default 0.06), `VEHICLE_ID_*`, etc.

Routes are generated solely from a curated list of Danish cities and never overlap two vehicles at the same time.

## 4. Telemetry payload

Each message on `fleet/telemetry` is JSON. Example:

```json
{
  "telemetry_id": "7f5d8b6c6e7c49f988ac7df2b15ef381",
  "vehicle_id": "VEH-012",
  "number_plate": "BK12345",
  "fuel_type": "diesel",
  "fuel_unit": "L",
  "fuel_capacity": 648.2,
  "fuel_level": 312.7,
  "fuel_level_percent": 48.3,
  "fuel_consumption_per_100km": 32.1,
  "odometer_km": 284512.6,
  "co2_emission_kg": 743.2,
  "route_id": "c7310b4d",
  "route_summary": "Copenhagen -> Odense -> Aarhus",
  "route_distance_km": 178.42,
  "base_speed_kmh": 63.2,
  "timestamp_utc": "2025-10-03T14:22:36Z",
  "status": "en_route",
  "position": { "lat": 55.89345, "lon": 12.43512 },
  "speed_kmh": 62.1,
  "heading_deg": 184.2,
  "distance_travelled_m": 24567.4,
  "distance_remaining_m": 153012.5,
  "progress": 0.1382,
  "eta_seconds": 8423.5,
  "stops": [
    { "name": "Copenhagen", "lat": 55.6761, "lon": 12.5683 },
    { "name": "Odense", "lat": 55.4038, "lon": 10.4024 },
    { "name": "Aarhus", "lat": 56.1629, "lon": 10.2039 }
  ]
}
```

Electric trucks emit the same schema with `fuel_unit = "kWh"` and `co2_emission_kg = 0`.
