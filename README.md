# smart-fleet-insight-backend

Backend stack for the fleet simulator.

## Prepare OSRM data (one-time)

The simulator uses separate OSRM services for Denmark, Norway, and Sweden to provide accurate routing across all three countries.

### Download and prepare map data

```bash
# Create the OSRM data directory
mkdir -p simulator/osrm

# Download country extracts from Geofabrik
curl -L https://download.geofabrik.de/europe/denmark-latest.osm.pbf -o simulator/osrm/denmark.osm.pbf
curl -L https://download.geofabrik.de/europe/norway-latest.osm.pbf -o simulator/osrm/norway.osm.pbf
curl -L https://download.geofabrik.de/europe/sweden-latest.osm.pbf -o simulator/osrm/sweden.osm.pbf
```

### Process Denmark data

```bash
docker run --rm -v "${PWD}/simulator/osrm:/data" ghcr.io/project-osrm/osrm-backend osrm-extract -p /opt/car.lua /data/denmark.osm.pbf
docker run --rm -v "${PWD}/simulator/osrm:/data" ghcr.io/project-osrm/osrm-backend osrm-partition /data/denmark.osrm
docker run --rm -v "${PWD}/simulator/osrm:/data" ghcr.io/project-osrm/osrm-backend osrm-customize /data/denmark.osrm
# Rename to include date
mv simulator/osrm/denmark.osrm simulator/osrm/denmark-250924.osrm
# Also rename the related files
for ext in osrm.cell_metrics osrm.cells osrm.cnbg osrm.cnbg_to_ebg osrm.datasource_names osrm.ebg osrm.ebg_nodes osrm.edges osrm.enw osrm.fileIndex osrm.geometry osrm.icd osrm.maneuver_overrides osrm.mldgr osrm.names osrm.nbg_nodes osrm.partition osrm.properties osrm.ramIndex osrm.timestamp osrm.tld osrm.tls osrm.turn_duration_penalties osrm.turn_penalties_index osrm.turn_weight_penalties; do
  [ -f "simulator/osrm/denmark.$ext" ] && mv "simulator/osrm/denmark.$ext" "simulator/osrm/denmark-250924.$ext"
done
```

### Process Norway data

```bash
docker run --rm -v "${PWD}/simulator/osrm:/data" ghcr.io/project-osrm/osrm-backend osrm-extract -p /opt/car.lua /data/norway.osm.pbf
docker run --rm -v "${PWD}/simulator/osrm:/data" ghcr.io/project-osrm/osrm-backend osrm-partition /data/norway.osrm
docker run --rm -v "${PWD}/simulator/osrm:/data" ghcr.io/project-osrm/osrm-backend osrm-customize /data/norway.osrm
# Rename to include date
mv simulator/osrm/norway.osrm simulator/osrm/norway-251002.osrm
for ext in osrm.cell_metrics osrm.cells osrm.cnbg osrm.cnbg_to_ebg osrm.datasource_names osrm.ebg osrm.ebg_nodes osrm.edges osrm.enw osrm.fileIndex osrm.geometry osrm.icd osrm.maneuver_overrides osrm.mldgr osrm.names osrm.nbg_nodes osrm.partition osrm.properties osrm.ramIndex osrm.timestamp osrm.tld osrm.tls osrm.turn_duration_penalties osrm.turn_penalties_index osrm.turn_weight_penalties; do
  [ -f "simulator/osrm/norway.$ext" ] && mv "simulator/osrm/norway.$ext" "simulator/osrm/norway-251002.$ext"
done
```

### Process Sweden data

```bash
docker run --rm -v "${PWD}/simulator/osrm:/data" ghcr.io/project-osrm/osrm-backend osrm-extract -p /opt/car.lua /data/sweden.osm.pbf
docker run --rm -v "${PWD}/simulator/osrm:/data" ghcr.io/project-osrm/osrm-backend osrm-partition /data/sweden.osrm
docker run --rm -v "${PWD}/simulator/osrm:/data" ghcr.io/project-osrm/osrm-backend osrm-customize /data/sweden.osrm
# Rename to include date
mv simulator/osrm/sweden.osrm simulator/osrm/sweden-251002.osrm
for ext in osrm.cell_metrics osrm.cells osrm.cnbg osrm.cnbg_to_ebg osrm.datasource_names osrm.ebg osrm.ebg_nodes osrm.edges osrm.enw osrm.fileIndex osrm.geometry osrm.icd osrm.maneuver_overrides osrm.mldgr osrm.names osrm.nbg_nodes osrm.partition osrm.properties osrm.ramIndex osrm.timestamp osrm.tld osrm.tls osrm.turn_duration_penalties osrm.turn_penalties_index osrm.turn_weight_penalties; do
  [ -f "simulator/osrm/sweden.$ext" ] && mv "simulator/osrm/sweden.$ext" "simulator/osrm/sweden-251002.$ext"
done
```

The generated `.osrm*` files land in `simulator/osrm/` (git-ignored but required by the stack).

**Note:** The simulator intelligently routes vehicles using the appropriate OSRM service based on the countries in their route.

## Run the stack

1. Build and start everything from the repo root:
   ```bash
   docker compose up --build
   ```
2. Follow the simulator output if you want to see vehicles move:
   ```bash
   docker compose logs -f simulator
   ```
3. Need the raw MQTT feed? Subscribe from your host:
   ```bash
   mosquitto_sub -h localhost -t fleet/telemetry -v
   ```
4. Done for now? Bring everything down again:
   ```bash
   docker compose down
   ```

## Tweak the simulator

All knobs live in `docker-compose.yml` under the `simulator` service. Adjust environment variables such as:

- `VEHICLE_COUNT` – how many vehicles run.
- `ROUTE_MIN_STOPS` / `ROUTE_MAX_STOPS` – how many cities each route includes (set both to `2` for point-to-point trips).
- `PUBLISH_INTERVAL_SECONDS`, `MIN_SPEED_KMH`, `MAX_SPEED_KMH`, `SIMULATOR_SEED`, `VEHICLE_ID_*`, etc.

### Features

- **Fuel Types**: Vehicles are randomly assigned either `diesel` or `electric` fuel type.
- **Route Overlap Prevention**: The simulator ensures no two vehicles are assigned the exact same route simultaneously.
- **Scandinavia Coverage**: Vehicles operate across Denmark, Norway, and Sweden (if using Scandinavia OSRM data).
- **Battery Display**: Electric vehicles display battery percentage in the frontend instead of fuel level.

After changing the code or dependencies (`simulator/simulator.py`, `simulator/requirements.txt`), rebuild with:

```bash
docker compose build simulator
```

## Notes on OSRM data

This project uses three separate OSRM services (Denmark, Norway, Sweden) running on ports 5000, 5001, and 5002 respectively. The simulator intelligently selects the appropriate OSRM service based on the route's waypoints.

Processing times vary by country size:
- Denmark: ~1-2 minutes, ~500MB disk
- Norway: ~5-10 minutes, ~2GB disk
- Sweden: ~5-10 minutes, ~2.5GB disk

The simulator determines which OSRM service to use by analyzing waypoint locations and choosing the service for the country containing most stops on the route.
## Run the web map

1. Replace `YOUR_GOOGLE_MAPS_API_KEY` in `frontend/index.html` with your key (or set it at runtime with a build step).
2. Serve the `frontend/` folder using any static server, for example:
   ```bash
   cd frontend
   python -m http.server 8080
   ```
3. Open http://localhost:8080 in the browser. The page connects to MQTT over WebSockets (`ws://localhost:9001` by default) and plots vehicles on Google Maps. Use the ?Reconnect? button if you restart the backend.

To point at another broker, run this once in the browser console:
```js
localStorage.setItem('mqttWsUrl', 'ws://your-host:9001');
location.reload();
```
