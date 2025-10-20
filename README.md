# smart-fleet-insight-backend

Backend stack for the Smart Fleet Insight simulator.

## 1. Prepare the Denmark OSRM dataset (run once)

1. Download the latest Denmark extract (`denmark-251016.osm.pbf`) from [Geofabrik](https://download.geofabrik.de/europe/denmark.html), and place it in `simulator/osrm/`.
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

Watch simulator logs while developing:

```bash
docker compose logs -f simulator
```

Stop everything when finished:

```bash
docker compose down
```

## 3. Start the web map

```bash
cd frontend
python -m http.server 8080
```

Open http://localhost:8080 and replace `YOUR_GOOGLE_MAPS_API_KEY` in `frontend/index.html` with your key before first use. The web app connects to `ws://localhost:9001` by default; override with:

```js
localStorage.setItem("mqttWsUrl", "ws://your-host:9001");
location.reload();
```

## 4. Adjust simulator behaviour

All knobs live in `docker-compose.yml` under the `simulator` service:

- `VEHICLE_COUNT` � number of concurrent trucks (default 100).
- `ROUTE_MIN_STOPS` / `ROUTE_MAX_STOPS` � number of Danish stops per trip.
- `PUBLISH_INTERVAL_SECONDS`, `MIN_SPEED_KMH`, `MAX_SPEED_KMH`, `VEHICLE_ID_*`, etc.

Routes are generated solely from a curated list of Danish cities and never overlap two vehicles at the same time.

## 5. Telemetry payload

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

## 6. .NET integration quick-start

Connect with MQTTnet, deserialize the payload, enrich, and forward to the frontend. Example:

```csharp
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using MQTTnet;
using MQTTnet.Client;

var factory = new MqttFactory();
using var client = factory.CreateMqttClient();
var options = new MqttClientOptionsBuilder()
    .WithTcpServer("localhost", 1883)
    .Build();

await client.ConnectAsync(options);
await client.SubscribeAsync("fleet/telemetry");

client.ApplicationMessageReceivedAsync += args =>
{
    var json = Encoding.UTF8.GetString(args.ApplicationMessage.Payload);
    var telemetry = JsonSerializer.Deserialize<VehicleTelemetry>(json);
    // TODO: store, enrich, broadcast
    return Task.CompletedTask;
};

public sealed record VehicleTelemetry(
    [property: JsonPropertyName("telemetry_id")] string TelemetryId,
    [property: JsonPropertyName("vehicle_id")] string VehicleId,
    [property: JsonPropertyName("number_plate")] string NumberPlate,
    [property: JsonPropertyName("fuel_type")] string FuelType,
    [property: JsonPropertyName("fuel_unit")] string FuelUnit,
    [property: JsonPropertyName("fuel_capacity")] double FuelCapacity,
    [property: JsonPropertyName("fuel_level")] double FuelLevel,
    [property: JsonPropertyName("fuel_level_percent")] double FuelLevelPercent,
    [property: JsonPropertyName("fuel_consumption_per_100km")] double FuelConsumptionPer100Km,
    [property: JsonPropertyName("odometer_km")] double OdometerKm,
    [property: JsonPropertyName("co2_emission_kg")] double Co2EmissionKg,
    [property: JsonPropertyName("route_id")] string RouteId,
    [property: JsonPropertyName("route_summary")] string RouteSummary,
    [property: JsonPropertyName("route_distance_km")] double RouteDistanceKm,
    [property: JsonPropertyName("base_speed_kmh")] double BaseSpeedKmh,
    [property: JsonPropertyName("timestamp_utc")] DateTime TimestampUtc,
    [property: JsonPropertyName("status")] string Status,
    [property: JsonPropertyName("position")] GeoPoint Position,
    [property: JsonPropertyName("speed_kmh")] double SpeedKmh,
    [property: JsonPropertyName("heading_deg")] double HeadingDeg,
    [property: JsonPropertyName("distance_travelled_m")] double DistanceTravelledM,
    [property: JsonPropertyName("distance_remaining_m")] double DistanceRemainingM,
    [property: JsonPropertyName("progress")] double Progress,
    [property: JsonPropertyName("eta_seconds")] double EtaSeconds,
    [property: JsonPropertyName("stops")] IReadOnlyList<GeoPoint> Stops);

public sealed record GeoPoint(
    [property: JsonPropertyName("lat")] double Lat,
    [property: JsonPropertyName("lon")] double Lon);
```

Need more detail? See [docs/dotnet-integration.md](docs/dotnet-integration.md) for a longer walkthrough.

## Notes

- Regenerate the OSRM dataset whenever you need fresher road data.
- Route caching keeps OSRM calls low even with hundreds of simulated trucks.
- The simulator avoids reusing the same stop sequence simultaneously, so routes look realistic.
