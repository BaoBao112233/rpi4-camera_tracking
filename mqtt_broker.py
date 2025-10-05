import argparse
import asyncio
import logging
import os
import signal
import tempfile
from pathlib import Path
from typing import Optional, Tuple

from amqtt.broker import Broker
from passlib.apps import custom_app_context as pwd_context


def build_broker_config(
    host: str,
    port: int,
    username: Optional[str],
    password: Optional[str]
) -> Tuple[dict, Optional[Path]]:
    allow_anonymous = username is None and password is None
    password_file: Optional[Path] = None

    auth_section = {
        "allow-anonymous": allow_anonymous,
        "plugins": ["auth.anonymous"] if allow_anonymous else ["auth.file"],
    }

    if not allow_anonymous:
        hashed_password = pwd_context.hash(password)
        temp = tempfile.NamedTemporaryFile("w", delete=False, prefix="mqtt-passwd-", suffix=".txt")
        temp.write(f"{username}:{hashed_password}\n")
        temp.flush()
        temp.close()
        password_file = Path(temp.name)
        auth_section.update({
            "password-file": str(password_file),
            "allow-anonymous": False,
        })

    config = {
        "listeners": {
            "default": {
                "type": "tcp",
                "bind": f"{host}:{port}",
            }
        },
        "sys_interval": 30,
        "auth": auth_section,
        "topic-check": {
            "enabled": False
        }
    }

    return config, password_file


async def run_broker(config: dict):
    broker = Broker(config)
    await broker.start()

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            # Windows fallback
            signal.signal(sig, lambda *_: stop_event.set())

    logging.info("MQTT broker started on %s", config["listeners"]["default"]["bind"])
    logging.info("Allow anonymous: %s", config["auth"].get("allow-anonymous", True))

    try:
        await stop_event.wait()
    finally:
        logging.info("Stopping MQTT broker...")
        await broker.shutdown()
        logging.info("MQTT broker stopped")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lightweight MQTT broker for testing people counter events")
    parser.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=1883, help="TCP port (default: 1883)")
    parser.add_argument("--username", help="Optional username required for clients", default=None)
    parser.add_argument("--password", help="Optional password required for clients", default=None)
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"],
        help="Logging level (default: INFO)"
    )
    return parser.parse_args()


def configure_logging(level: str):
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="[%(asctime)s] %(levelname)s %(message)s"
    )


def main():
    args = parse_args()
    configure_logging(args.log_level)

    if (args.username and not args.password) or (args.password and not args.username):
        logging.warning("Both username and password should be provided for authentication. Allowing anonymous access instead.")
        args.username = None
        args.password = None

    config, password_file = build_broker_config(args.host, args.port, args.username, args.password)

    try:
        asyncio.run(run_broker(config))
    except KeyboardInterrupt:
        logging.info("Interrupted by user")
    finally:
        if password_file and password_file.exists():
            try:
                os.remove(password_file)
            except OSError:
                logging.warning("Unable to remove temporary password file: %s", password_file)


if __name__ == "__main__":
    main()
