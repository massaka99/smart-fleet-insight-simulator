const DEFAULT_CENTER = { lat: 59.5, lng: 12.5 }; // Skandinavien i fokus
const MQTT_WS_URL = localStorage.getItem("mqttWsUrl") || "ws://localhost:9001";
const MQTT_TOPIC = "fleet/telemetry";

let map;
let mqttClient;
const markerByVehicle = new Map(); // vehicleId -> { marker, infoWindow }
const vehicleState = new Map();

const statusBadge = document.getElementById("mqtt-status");
const reconnectButton = document.getElementById("reconnect-btn");
const listElement = document.getElementById("vehicle-list");
const searchInput = document.getElementById("vehicle-search");
const fuelFilterSelect = document.getElementById("fuel-filter");
const summaryElements = {
  vehicles: document.getElementById("stat-vehicles"),
  avgSpeed: document.getElementById("stat-avg-speed"),
  totalCo2: document.getElementById("stat-co2"),
  electric: document.getElementById("stat-electric"),
};

let searchTerm = "";
let fuelFilter = "all";

function setStatus(connected) {
  statusBadge.textContent = connected ? "MQTT: online" : "MQTT: offline";
  statusBadge.classList.toggle("badge--connected", connected);
  statusBadge.classList.toggle("badge--disconnected", !connected);
}

function markerColor(type) {
  return type === "electric" ? "#22c55e" : "#38bdf8";
}

function buildInfoWindow(payload) {
  if (!payload) return "<div>No data</div>";
  const energyLabel = payload.fuel_type === "electric" ? "Battery" : "Diesel";
  const unit =
    payload.fuel_unit || (payload.fuel_type === "electric" ? "kWh" : "L");
  const level =
    payload.fuel_level != null
      ? `${payload.fuel_level.toFixed(1)} ${unit}`
      : "—";
  const etaMinutes = payload.eta_seconds
    ? (payload.eta_seconds / 60).toFixed(1)
    : "—";
  return `
    <div class="infowindow">
      <h3>${payload.vehicle_id}</h3>
      <p><strong>Nummerplade:</strong> ${payload.number_plate || "—"}</p>
      <p><strong>${energyLabel}:</strong> ${level} (${(
    payload.fuel_level_percent ?? 0
  ).toFixed(0)}%)</p>
      <p><strong>Speed:</strong> ${
        payload.speed_kmh?.toFixed(1) ?? "0"
      } km/h</p>
      <p><strong>Route:</strong> ${payload.route_summary || "Ukendt"}</p>
      <p><strong>ETA:</strong> ${etaMinutes} min</p>
    </div>`;
}

function createMarker(vehicleId, payload) {
  const color = markerColor(payload.fuel_type);
  const marker = new google.maps.Marker({
    position: { lat: payload.position.lat, lng: payload.position.lon },
    map,
    title: `${vehicleId} (${payload.number_plate || "ukendt"})`,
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

  const infoWindow = new google.maps.InfoWindow({
    content: buildInfoWindow(payload),
  });
  marker.addListener("click", () => {
    infoWindow.setContent(buildInfoWindow(vehicleState.get(vehicleId)));
    infoWindow.open({ map, anchor: marker });
    highlightVehicle(vehicleId);
  });

  markerByVehicle.set(vehicleId, { marker, infoWindow });
  return { marker, infoWindow };
}

function highlightVehicle(vehicleId) {
  document.querySelectorAll(".vehicle-item").forEach((item) => {
    item.classList.toggle(
      "vehicle-item--highlighted",
      item.dataset.id === vehicleId
    );
  });
}

function updateMarker(vehicleId, payload) {
  const entry =
    markerByVehicle.get(vehicleId) || createMarker(vehicleId, payload);
  const { marker, infoWindow } = entry;
  const position = { lat: payload.position.lat, lng: payload.position.lon };
  marker.setPosition(position);
  const color = markerColor(payload.fuel_type);
  marker.setIcon({
    path: google.maps.SymbolPath.FORWARD_CLOSED_ARROW,
    scale: 5,
    strokeWeight: 1.2,
    strokeColor: color,
    fillColor: color,
    fillOpacity: 1,
    rotation: payload.heading_deg || 0,
  });
  if (infoWindow.getMap()) {
    infoWindow.setContent(buildInfoWindow(payload));
  }
}

function renderSummary() {
  const entries = Array.from(vehicleState.values());
  summaryElements.vehicles.textContent = entries.length.toString();

  if (!entries.length) {
    summaryElements.avgSpeed.textContent = "0 km/h";
    summaryElements.totalCo2.textContent = "0 kg";
    summaryElements.electric.textContent = "0";
    return;
  }

  const totalSpeed = entries.reduce((acc, v) => acc + (v.speed_kmh || 0), 0);
  summaryElements.avgSpeed.textContent = `${(
    totalSpeed / entries.length
  ).toFixed(1)} km/h`;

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

function passesFilter(data) {
  const term = searchTerm.trim().toLowerCase();
  const matchesSearch =
    !term ||
    data.vehicle_id.toLowerCase().includes(term) ||
    (data.number_plate || "").toLowerCase().includes(term) ||
    (data.route_summary || "").toLowerCase().includes(term);
  const matchesFuel = fuelFilter === "all" || data.fuel_type === fuelFilter;
  return matchesSearch && matchesFuel;
}

function renderVehicleList() {
  const entries = Array.from(vehicleState.values())
    .filter(passesFilter)
    .sort((a, b) => a.vehicle_id.localeCompare(b.vehicle_id));

  if (!entries.length) {
    listElement.innerHTML =
      '<li class="vehicle-item empty">No vehicle matches the filter…</li>';
    return;
  }

  listElement.innerHTML = entries
    .map((data) => {
      const energyPercent = Math.max(
        0,
        Math.min(100, data.fuel_level_percent ?? 0)
      );
      const route = data.route_summary || "Unknown route";
      const etaMinutes = data.eta_seconds
        ? (data.eta_seconds / 60).toFixed(1)
        : "—";
      const co2 =
        data.co2_emission_kg != null
          ? `${data.co2_emission_kg.toFixed(2)} kg`
          : "—";
      const energyUnit =
        data.fuel_unit || (data.fuel_type === "electric" ? "kWh" : "L");
      const energyLabel = data.fuel_type === "electric" ? "Battery" : "Diesel";
      const energyLevel =
        data.fuel_level != null
          ? `${data.fuel_level.toFixed(1)} ${energyUnit}`
          : "—";
      const consumption =
        data.fuel_consumption_per_100km != null
          ? `${data.fuel_consumption_per_100km.toFixed(1)} ${energyUnit}/100 km`
          : "—";
      return `
      <li class="vehicle-item" data-id="${data.vehicle_id}">
        <div class="vehicle-item__header">
          <span class="vehicle-id">${data.vehicle_id}</span>
          <span class="vehicle-plate">${data.number_plate || "—"}</span>
        </div>
        <div class="vehicle-meta">${energyLabel}: ${energyLevel} (${energyPercent.toFixed(
        0
      )}%)</div>
        <div class="vehicle-meta">Speed: ${(data.speed_kmh ?? 0).toFixed(
          1
        )} km/h · Status: ${
        data.status === "en_route" ? "En route" : "Arrived"
      }</div>
        <div class="vehicle-meta">Odometer: ${(data.odometer_km ?? 0).toFixed(
          0
        )} km · CO₂: ${co2}</div>
        <div class="vehicle-meta">Consumption: ${consumption}</div>
        <div class="vehicle-meta">Route: ${route}</div>
        <div class="vehicle-meta">ETA: ${etaMinutes} min · Progress: ${(
        data.progress * 100
      ).toFixed(1)}%</div>
        <div class="progress">
          <div class="progress-bar" style="width:${energyPercent}%"></div>
        </div>
      </li>`;
    })
    .join("");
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

function focusVehicle(vehicleId) {
  const payload = vehicleState.get(vehicleId);
  if (!payload || !map) return;
  const entry = markerByVehicle.get(vehicleId);
  if (!entry) return;
  const { marker, infoWindow } = entry;
  map.panTo(marker.getPosition());
  if (map.getZoom() < 9) {
    map.setZoom(9);
  }
  infoWindow.setContent(buildInfoWindow(payload));
  infoWindow.open({ map, anchor: marker });
  highlightVehicle(vehicleId);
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

searchInput.addEventListener("input", (event) => {
  searchTerm = event.target.value;
  renderVehicleList();
});

fuelFilterSelect.addEventListener("change", (event) => {
  fuelFilter = event.target.value;
  renderVehicleList();
});

listElement.addEventListener("click", (event) => {
  const item = event.target.closest(".vehicle-item[data-id]");
  if (!item) return;
  const vehicleId = item.getAttribute("data-id");
  focusVehicle(vehicleId);
});

window.initMap = () => {
  map = new google.maps.Map(document.getElementById("map"), {
    center: DEFAULT_CENTER,
    zoom: 6,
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
