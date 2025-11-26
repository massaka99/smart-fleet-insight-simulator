from __future__ import annotations

import json
import threading
import time
import uuid
from queue import Empty, Queue
from typing import Optional

import paho.mqtt.client as mqtt

from .config import Config


class MqttPublisher:
    def __init__(self, config: Config):
        self._config = config
        self._topic = config.mqtt_topic
        self._client = mqtt.Client(client_id=f"simulator-{uuid.uuid4().hex[:8]}")
        if config.mqtt_username:
            self._client.username_pw_set(config.mqtt_username, config.mqtt_password)

        max_inflight = max(20, config.vehicle_count * 2)
        self._client.max_inflight_messages_set(max_inflight)
        self._client.max_queued_messages_set(max(200, config.vehicle_count * 6))
        self._client.reconnect_delay_set(min_delay=1, max_delay=12)

        self._client.on_disconnect = self._handle_disconnect

        self._queue: "Queue[Optional[str]]" = Queue(maxsize=config.vehicle_count * 4)
        self._stop_event = threading.Event()
        self._worker = threading.Thread(target=self._drain_queue, name="mqtt-publisher", daemon=True)

    @property
    def client(self) -> mqtt.Client:
        return self._client

    def start(self) -> None:
        attempt = 0
        while attempt < 5:
            try:
                self._client.connect(self._config.mqtt_host, self._config.mqtt_port, keepalive=60)
                self._client.loop_start()
                self._worker.start()
                return
            except Exception as exc:
                attempt += 1
                print(
                    f"MQTT connection attempt {attempt} to {self._config.mqtt_host}:{self._config.mqtt_port} failed: {exc}",
                    flush=True,
                )
                time.sleep(1 + attempt)
        raise RuntimeError("Unable to establish MQTT connection after multiple attempts")

    def publish_payload(self, payload: dict) -> None:
        message = json.dumps(payload, separators=(",", ":"), ensure_ascii=True)
        self.publish_raw(message)

    def publish_raw(self, message: str) -> None:
        try:
            self._queue.put(message, timeout=5)
        except Exception:
            print("[mqtt] Publish queue is full; dropping telemetry frame.", flush=True)

    def flush(self) -> None:
        self._queue.join()

    def close(self) -> None:
        self._stop_event.set()
        self._queue.put(None)
        self._worker.join(timeout=5)
        self._client.loop_stop()
        self._client.disconnect()

    def _drain_queue(self) -> None:
        while not self._stop_event.is_set():
            try:
                message = self._queue.get(timeout=0.5)
            except Empty:
                continue
            if message is None:
                self._queue.task_done()
                break
            result = self._client.publish(self._topic, payload=message, qos=0, retain=False)
            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                print(f"[mqtt] Publish failed with rc={result.rc}", flush=True)
            self._queue.task_done()

    @staticmethod
    def _handle_disconnect(_client: mqtt.Client, _userdata, rc: int) -> None:
        if rc != 0:
            print("MQTT client disconnected unexpectedly; attempting to reconnect.", flush=True)
