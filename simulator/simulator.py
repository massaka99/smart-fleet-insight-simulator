from __future__ import annotations

import os
import random
import sys

from smartfleet_sim import Config, MqttPublisher, VehicleFleet, load_driver_registry
from smartfleet_sim.commands import RouteCommandDispatcher


def seed_random_generator() -> None:
    seed_value = os.getenv("SIMULATOR_SEED")
    if not seed_value:
        return
    try:
        random.seed(int(seed_value))
    except ValueError:
        random.seed(seed_value)


def main() -> None:
    config = Config.from_env()
    seed_random_generator()

    drivers = load_driver_registry(config.driver_assignments_path)
    publisher = MqttPublisher(config)
    fleet = VehicleFleet(config, publisher, drivers)

    if not fleet.vehicles:
        print("No vehicles initialised; exiting.", flush=True)
        sys.exit(1)

    dispatcher = None
    command_topic = (config.mqtt_command_topic or "").strip()
    if command_topic:
        dispatcher = RouteCommandDispatcher(
            config,
            {vehicle.vehicle_id: vehicle for vehicle in fleet.vehicles},
        )

        def handle_command_connect(client, _userdata, _flags, rc, properties=None):
            # re-subscribe after every successful connect to survive MQTT reconnects
            if rc != 0:
                print(
                    f"Command channel connection failed with code {rc}; will retry.",
                    flush=True,
                )
                return
            try:
                client.subscribe(command_topic, qos=1)
                print(
                    f"Subscribed to command topic '{command_topic}' "
                    f"on {config.mqtt_host}:{config.mqtt_port}",
                    flush=True,
                )
            except Exception as exc:
                print(
                    f"Failed to subscribe to command topic '{command_topic}': {exc}",
                    flush=True,
                )

        publisher.client.on_connect = handle_command_connect
        publisher.client.on_message = dispatcher.handle_message

    try:
        publisher.start()
    except Exception as exc:
        print(f"Failed to connect to MQTT broker: {exc}", flush=True)
        sys.exit(1)

    try:
        fleet.run()
    finally:
        publisher.close()


if __name__ == "__main__":
    main()
