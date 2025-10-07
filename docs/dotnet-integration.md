
# .NET Integration Guide

This document shows how to consume the simulator’s MQTT telemetry from a .NET backend, enrich the data, and forward it to the frontend.

## 1. Connect to MQTT

Use [MQTTnet](https://github.com/dotnet/MQTTnet) on .NET 6+ to connect to the Mosquitto broker.

```csharp
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using MQTTnet;
using MQTTnet.Client;

var factory = new MqttFactory();
using var client = factory.CreateMqttClient();
var options = new MqttClientOptionsBuilder()
    .WithTcpServer("localhost", 1883) // change host/port if needed
    .Build();

await client.ConnectAsync(options);
await client.SubscribeAsync("fleet/telemetry");

client.ApplicationMessageReceivedAsync += args =>
{
    var json = Encoding.UTF8.GetString(args.ApplicationMessage.Payload);
    var telemetry = JsonSerializer.Deserialize<VehicleTelemetry>(json);
    // TODO: enrich, persist, or broadcast to frontend
    return Task.CompletedTask;
};
```

## 2. Data model

The simulator publishes JSON with the fields described below. Annotate the DTO so casing matches:

```csharp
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

## 3. Enrichment ideas

* **Join master data** – look up depot, driver or vehicle class from `number_plate`/`vehicle_id`.
* **Analytics** – calculate fuel alerts (battery < 20%, diesel < 15%), SLA violations, ETA deviations.
* **Persistence** – append to PostgreSQL or a time-series database for history.
* **Broadcast** – push enriched payloads to the web dashboard via SignalR/WebSockets. The frontend already understands the raw telemetry schema, so you can forward the message unchanged or wrap it inside your own event envelope.

## 4. Topics & QoS

* Topic: `fleet/telemetry`
* QoS: `0`
* Payload encoding: UTF-8 JSON
* Broker defaults: `mqtt://localhost:1883`, WebSocket at `ws://localhost:9001`

## 5. Frontend expectations

The dashboard displays the most recent payload for each `vehicle_id`. If you enrich the message, keep the original fields intact so the UI continues to render position, speed, route and energy metrics.
