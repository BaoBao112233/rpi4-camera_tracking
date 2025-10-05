import argparse
import json
import logging
import signal
import sys
import threading
from typing import Optional

from paho.mqtt import client as mqtt


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Subscribe and print MQTT messages for the people counter")
    parser.add_argument("--host", default="localhost", help="MQTT broker host (default: localhost)")
    parser.add_argument("--port", type=int, default=1883, help="MQTT broker port (default: 1883)")
    parser.add_argument("--topic", default="rpi4/people_counter", help="Topic to subscribe (default: rpi4/people_counter)")
    parser.add_argument("--username", help="MQTT username if required", default=None)
    parser.add_argument("--password", help="MQTT password if required", default=None)
    parser.add_argument("--keep-alive", type=int, default=60, help="Keep alive interval in seconds (default: 60)")
    parser.add_argument("--log-level", default="INFO", choices=["CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"], help="Logging level")
    return parser.parse_args()


def configure_logging(level: str):
    logging.basicConfig(level=getattr(logging, level.upper(), logging.INFO), format="[%(asctime)s] %(levelname)s %(message)s")


def format_payload(payload: bytes) -> str:
    try:
        data = json.loads(payload.decode("utf-8"))
        return json.dumps(data, ensure_ascii=False, indent=2)
    except Exception:
        return payload.decode("utf-8", errors="replace")


def main():
    args = parse_args()
    configure_logging(args.log_level)

    client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
    if args.username and args.password:
        client.username_pw_set(args.username, args.password)

    stop_event = threading.Event()

    def on_connect(_client, _userdata, _flags, rc, properties=None):
        if rc == mqtt.CONNACK_ACCEPTED:
            logging.info("Connected to MQTT broker %s:%s", args.host, args.port)
            _client.subscribe(args.topic)
            logging.info("Subscribed to topic '%s'", args.topic)
        else:
            logging.error("Connection refused (rc=%s). Check broker status and credentials.", rc)

    def on_message(_client, _userdata, msg):
        formatted = format_payload(msg.payload)
        logging.info("Message on %s:\n%s", msg.topic, formatted)

    def on_disconnect(_client, _userdata, rc, properties=None):
        if rc == 0:
            logging.info("Disconnected from broker")
        else:
            logging.warning("Unexpected disconnect (rc=%s). Broker might be unreachable.", rc)
        stop_event.set()

    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    def handle_signal(signum, _frame):
        logging.info("Received signal %s, stopping...", signum)
        stop_event.set()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    try:
        client.connect(args.host, args.port, keepalive=args.keep_alive)
    except Exception as exc:
        logging.error("Could not connect to MQTT broker: %s", exc)
        sys.exit(1)

    client.loop_start()

    try:
        stop_event.wait()
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
