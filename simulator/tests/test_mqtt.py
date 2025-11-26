from __future__ import annotations

import json
from types import SimpleNamespace

from smartfleet_sim.config import Config
from smartfleet_sim.mqtt import MqttPublisher


class FakeClient:
    def __init__(self, *args, **kwargs):
        self.username = None
        self.password = None
        self.published: list[str] = []
        self.max_inflight = None
        self.max_queued = None
        self.reconnect_delay = None
        self.loop_started = False
        self.connected = False
        self.on_disconnect = None

    def username_pw_set(self, username, password=None):
        self.username = username
        self.password = password

    def max_inflight_messages_set(self, value):
        self.max_inflight = value

    def max_queued_messages_set(self, value):
        self.max_queued = value

    def reconnect_delay_set(self, min_delay=1, max_delay=1):
        self.reconnect_delay = (min_delay, max_delay)

    def connect(self, host, port, keepalive=60):
        self.connected = True

    def loop_start(self):
        self.loop_started = True

    def loop_stop(self):
        self.loop_started = False

    def disconnect(self):
        self.connected = False

    def publish(self, topic, payload=None, qos=0, retain=False):
        self.published.append(payload)
        return SimpleNamespace(rc=0)


def make_config() -> Config:
    return Config(
        mqtt_host="localhost",
        mqtt_port=1883,
        mqtt_topic="fleet/telemetry",
        mqtt_command_topic="fleet/commands",
        mqtt_username="demo",
        mqtt_password="secret",
        osrm_url="http://osrm",
        vehicle_count=2,
        publish_interval=1.0,
        publish_jitter=0.0,
        min_speed_kmh=20.0,
        max_speed_kmh=70.0,
        idle_probability=0.0,
        min_route_stops=2,
        max_route_stops=2,
        fleet_workers=1,
        manual_route_snap_tolerance_m=50.0,
    )


def test_mqtt_publisher_queues_and_drains(monkeypatch):
    fake_client = FakeClient()
    # Patch the mqtt module attributes used by MqttPublisher.
    import smartfleet_sim.mqtt as mqtt_module

    monkeypatch.setattr(mqtt_module, "MQTT_ERR_SUCCESS", 0, raising=False)
    monkeypatch.setattr(mqtt_module.mqtt, "Client", lambda *args, **kwargs: fake_client)

    publisher = MqttPublisher(make_config())

    publisher.publish_payload({"vehicle_id": "X1"})
    publisher.publish_raw("plain-text")
    # Sentinel to break the drain loop.
    publisher._queue.put(None)  # type: ignore[attr-defined]

    publisher._drain_queue()  # type: ignore[attr-defined]

    assert json.loads(fake_client.published[0])["vehicle_id"] == "X1"
    assert "plain-text" in fake_client.published
