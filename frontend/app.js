const DEFAULT_CENTER = { lat: 59.5, lng: 12.5 }; // Scandinavia focus
const MQTT_WS_URL = localStorage.getItem("mqttWsUrl") || "ws://localhost:9001";
const MQTT_TOPIC = "fleet/telemetry";

let map;
let mqttClient;
const markerByVehicle = new Map();
const vehicleState = new Map();

const statusBadge = document.getElementById("mqtt-status");
const reconnectButton = document.getElementById("reconnect-btn");
const listElement = document.getElementById("vehicle-list");
const summaryElements = {
  vehicles: document.getElementById("stat-vehicles"),
  avgSpeed: document.getElementById("stat-avg-speed"),
  totalCo2: document.getElementById("stat-co2"),
  electric: document.getElementById("stat-electric"),
};

function setStatus(connected) {
  statusBadge.textContent = connected ? "MQTT: online" : "MQTT: offline";
  statusBadge.classList.toggle("badge--connected", connected);
  statusBadge.classList.toggle("badge--disconnected", !connected);
}

function markerColor(type) {
  return type === "electric" ? "#22c55e" : "#38bdf8";
}

function createMarker(vehicleId, payload) {
  const color = markerColor(payload.fuel_type);
  const marker = new google.maps.Marker({
    position: { lat: payload.position.lat, lng: payload.position.lon },
    map,
    title: `${vehicleId} (${payload.number_plate})`,
    icon: {
      path: google.maps.SymbolPath.FORWARD_CLOSED_ARROW,
      scale: 5,
      strokeWeight: 1.2,
      strokeColor: color,
      fillColor: color,
      fillOpacity: 1,
      rotation: payload.heading_deg || 0,
    },
  });

  // Add click listener to zoom to vehicle
  marker.addListener("click", () => {
    map.panTo(marker.getPosition());
    map.setZoom(12);
    // Highlight the vehicle in the list
    highlightVehicleInList(vehicleId);
  });

  markerByVehicle.set(vehicleId, marker);
  return marker;
}

function highlightVehicleInList(vehicleId) {
  // Remove previous highlights
  document.querySelectorAll(".vehicle-item").forEach((item) => {
    item.classList.remove("vehicle-item--highlighted");
  });

  // Add highlight to selected vehicle
  const vehicleItem = document.querySelector(
    `.vehicle-item[data-id="${vehicleId}"]`
  );
  if (vehicleItem) {
    vehicleItem.classList.add("vehicle-item--highlighted");
    // Scroll vehicle into view
    vehicleItem.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
}

function updateMarker(vehicleId, payload) {
  const marker =
    markerByVehicle.get(vehicleId) || createMarker(vehicleId, payload);
  const position = { lat: payload.position.lat, lng: payload.position.lon };
  marker.setPosition(position);
  const color = markerColor(payload.fuel_type);
  const icon = {
    path: google.maps.SymbolPath.FORWARD_CLOSED_ARROW,
    scale: 5,
    strokeWeight: 1.2,
    strokeColor: color,
    fillColor: color,
    fillOpacity: 1,
    rotation: payload.heading_deg || 0,
  };
  marker.setIcon(icon);
}

function renderSummary() {
  const entries = Array.from(vehicleState.values());
  summaryElements.vehicles.textContent = entries.length.toString();

  if (!entries.length) {
    summaryElements.avgSpeed.textContent = "0 km/t";
    summaryElements.totalCo2.textContent = "0 kg";
    summaryElements.electric.textContent = "0";
    return;
  }

  const totalSpeed = entries.reduce((acc, v) => acc + (v.speed_kmh || 0), 0);
  const avgSpeed = totalSpeed / entries.length;
  summaryElements.avgSpeed.textContent = `${avgSpeed.toFixed(1)} km/t`;

  const totalCo2 = entries.reduce(
    (acc, v) => acc + (v.co2_emission_kg || 0),
    0
  );
  summaryElements.totalCo2.textContent = `${totalCo2.toFixed(2)} kg`;

  const electricCount = entries.filter(
    (v) => v.fuel_type === "electric"
  ).length;
  summaryElements.electric.textContent = `${electricCount}`;
}

function energyLabel(payload) {
  return payload.fuel_type === "electric" ? "Batteri" : "Diesel";
}

function renderVehicleList() {
  const entries = Array.from(vehicleState.values()).sort((a, b) =>
    a.vehicle_id.localeCompare(b.vehicle_id)
  );
  if (!entries.length) {
    listElement.innerHTML =
      '<li class="vehicle-item empty">Ingen telemetri endnu…</li>';
    return;
  }

  listElement.innerHTML = entries
    .map((data) => {
      const energyPercent = Math.max(
        0,
        Math.min(100, data.fuel_level_percent ?? 0)
      );
      const route = data.route_summary || "Ukendt rute";
      const etaMinutes = data.eta_seconds
        ? (data.eta_seconds / 60).toFixed(1)
        : "—";
      const co2 =
        data.co2_emission_kg != null
          ? `${data.co2_emission_kg.toFixed(2)} kg`
          : "—";
      const energyUnit =
        data.fuel_unit || (data.fuel_type === "electric" ? "kWh" : "L");
      const energyLabelText = energyLabel(data);
      const energyLevel =
        data.fuel_level != null
          ? `${data.fuel_level.toFixed(1)} ${energyUnit}`
          : "—";
      const consumption =
        data.fuel_consumption_per_100km != null
          ? `${data.fuel_consumption_per_100km.toFixed(1)} ${energyUnit}/100 km`
          : "—";
      const fuelTypeClass =
        data.fuel_type === "electric"
          ? "vehicle-item--electric"
          : "vehicle-item--diesel";
      const statusIcon = data.status === "en_route" ? "🚚" : "✓";
      return `
      <li class="vehicle-item ${fuelTypeClass}" data-id="${data.vehicle_id}">
        <div class="vehicle-item__header">
          <span class="vehicle-id">${statusIcon} ${data.vehicle_id}</span>
          <span class="vehicle-plate">${data.number_plate || "—"}</span>
        </div>
        <div class="vehicle-meta">${energyLabelText}: ${energyLevel} (${energyPercent.toFixed(
        0
      )}%)</div>
        <div class="vehicle-meta">Hastighed: ${(data.speed_kmh ?? 0).toFixed(
          1
        )} km/t · Status: ${
        data.status === "en_route" ? "På vej" : "Ankommet"
      }</div>
        <div class="vehicle-meta">Odometer: ${(data.odometer_km ?? 0).toFixed(
          0
        )} km · CO₂: ${co2}</div>
        <div class="vehicle-meta">Forbrug: ${consumption}</div>
        <div class="vehicle-meta">Rute: ${route}</div>
        <div class="vehicle-meta">ETA: ${etaMinutes} min · Progression: ${(
        data.progress * 100
      ).toFixed(1)}%</div>
        <div class="progress">
          <div class="progress-bar" style="width:${energyPercent}%"></div>
        </div>
      </li>`;
    })
    .join("");

  // Add click listeners to vehicle list items
  document.querySelectorAll(".vehicle-item[data-id]").forEach((item) => {
    item.addEventListener("click", () => {
      const vehicleId = item.getAttribute("data-id");
      const marker = markerByVehicle.get(vehicleId);
      if (marker) {
        map.panTo(marker.getPosition());
        map.setZoom(12);
        highlightVehicleInList(vehicleId);
      }
    });
  });
}

function handleTelemetry(message) {
  let payload;
  try {
    payload = JSON.parse(message.toString());
  } catch (error) {
    console.error("Failed to parse payload", error, message.toString());
    return;
  }

  if (!payload.vehicle_id || !payload.position) {
    return;
  }

  vehicleState.set(payload.vehicle_id, payload);
  updateMarker(payload.vehicle_id, payload);
  renderSummary();
  renderVehicleList();
}

function connectMqtt() {
  if (mqttClient) {
    mqttClient.end(true);
  }

  mqttClient = mqtt.connect(MQTT_WS_URL, {
    clientId: `map-ui-${Math.random().toString(16).slice(2)}`,
    reconnectPeriod: 3000,
  });

  mqttClient.on("connect", () => {
    setStatus(true);
    mqttClient.subscribe(MQTT_TOPIC, (err) => {
      if (err) {
        console.error("Subscription error", err);
      }
    });
  });

  mqttClient.on("reconnect", () => setStatus(false));
  mqttClient.on("close", () => setStatus(false));
  mqttClient.on("offline", () => setStatus(false));

  mqttClient.on("message", (topic, message) => {
    if (topic === MQTT_TOPIC) {
      handleTelemetry(message);
    }
  });

  mqttClient.on("error", (err) => {
    console.error("MQTT error", err);
  });
}

reconnectButton.addEventListener("click", () => {
  connectMqtt();
});

window.initMap = () => {
  map = new google.maps.Map(document.getElementById("map"), {
    center: DEFAULT_CENTER,
    zoom: 5,
    styles: [
      { elementType: "geometry", stylers: [{ color: "#1f2937" }] },
      { elementType: "labels.text.fill", stylers: [{ color: "#f1f5f9" }] },
      { elementType: "labels.text.stroke", stylers: [{ color: "#1f2937" }] },
      {
        featureType: "water",
        elementType: "geometry",
        stylers: [{ color: "#0e7490" }],
      },
      {
        featureType: "road",
        elementType: "geometry",
        stylers: [{ color: "#334155" }],
      },
      {
        featureType: "road",
        elementType: "geometry.stroke",
        stylers: [{ color: "#0f172a" }],
      },
    ],
    mapTypeControl: false,
  });

  connectMqtt();
};

if (document.readyState !== "loading") {
  console.warn("Google Maps initialised after MQTT setup.");
} else {
  document.addEventListener("DOMContentLoaded", () => {});
}
