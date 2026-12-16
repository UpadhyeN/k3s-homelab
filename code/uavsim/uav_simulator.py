"""One synthetic quadcopter emitting MAVLink heartbeat and position over UDP."""

from dataclasses import dataclass
from fractions import Fraction
import ipaddress
import math
import os
import re
import signal
import socket
import sys
import threading
import time

from pymavlink import mavutil


@dataclass(frozen=True)
class Config:
    endpoint: str
    system_id: int
    component_id: int
    rate_hz: float

    @classmethod
    def from_env(cls, mapping=None):
        env = os.environ if mapping is None else mapping
        endpoint = env.get("MAVLINK_ENDPOINT", "udpout:127.0.0.1:14550")
        match = re.fullmatch(r"udpout:([A-Za-z0-9.-]+):([0-9]+)", endpoint)
        if not match:
            raise ValueError("MAVLINK_ENDPOINT must be udpout:<hostname-or-IPv4>:<port>")
        host, port = match.groups()
        if not 1 <= int(port) <= 65535:
            raise ValueError("MAVLINK_ENDPOINT port must be 1–65535")
        if re.fullmatch(r"[0-9.]+", host):
            try:
                ipaddress.IPv4Address(host)
            except ValueError as error:
                raise ValueError("MAVLINK_ENDPOINT has an invalid IPv4 address") from error
        elif len(host) > 253 or any(
            not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
            for label in host.rstrip(".").split(".")
        ):
            raise ValueError("MAVLINK_ENDPOINT has an invalid hostname")

        ids = []
        for name in ("MAVLINK_SYSTEM_ID", "MAVLINK_COMPONENT_ID"):
            raw = env.get(name, "1")
            if not re.fullmatch(r"[0-9]+", raw) or not 1 <= int(raw) <= 255:
                raise ValueError(f"{name} must be an integer from 1 through 255")
            ids.append(int(raw))
        try:
            rate = float(env.get("SIM_RATE_HZ", "1"))
        except ValueError as error:
            raise ValueError("SIM_RATE_HZ must be a finite number from 0.1 through 50") from error
        if not math.isfinite(rate) or not 0.1 <= rate <= 50:
            raise ValueError("SIM_RATE_HZ must be a finite number from 0.1 through 50")
        return cls(endpoint, *ids, rate)


def position_at(elapsed_seconds):
    """A 10 m circle using a local 111320 m/degree flat-Earth approximation."""
    if not math.isfinite(elapsed_seconds) or elapsed_seconds < 0:
        raise ValueError("elapsed_seconds must be finite and nonnegative")
    phase = (elapsed_seconds % 60) * math.tau / 60
    north, east = 10 * math.cos(phase), 10 * math.sin(phase)
    speed = 10 * math.tau / 60
    north_speed, east_speed = -speed * math.sin(phase), speed * math.cos(phase)
    # Rational rounding avoids overflow in elapsed_seconds * 1000 at large times.
    timestamp = round(Fraction(elapsed_seconds) * 1000) % (2**32)
    return {
        "time_boot_ms": timestamp,
        "lat": round((47.397742 + north / 111320) * 10**7),
        "lon": round((8.545594 + east / (111320 * math.cos(math.radians(47.397742)))) * 10**7),
        "alt": 500000,
        "relative_alt": 10000,
        "vx": round(north_speed * 100),
        "vy": round(east_speed * 100),
        "vz": 0,
        "hdg": round((math.degrees(math.atan2(east_speed, north_speed)) % 360) * 100) % 36000,
    }


class _UDPWriter:
    """Propagate send failures that pymavlink's default UDP writer suppresses."""

    def __init__(self, port, destination):
        self.port = port
        self.destination = destination

    def write(self, packet):
        return self.port.sendto(packet, self.destination)


class Simulator:
    def __init__(self, config, connection=None):
        self.connection = connection
        if connection is None:
            _, host, port = config.endpoint.split(":")
            # Resolve once, with errors visible rather than silently dropped packets.
            destination = (socket.gethostbyname(host), int(port))
            self.connection = mavutil.mavlink_connection(
                config.endpoint, source_system=config.system_id,
                source_component=config.component_id,
            )
            if isinstance(self.connection, mavutil.mavudp):
                self.connection.mav.file = _UDPWriter(self.connection.port, destination)

    def send_once(self, elapsed_seconds):
        position = position_at(elapsed_seconds)
        self.connection.mav.heartbeat_send(
            mavutil.mavlink.MAV_TYPE_QUADROTOR,
            mavutil.mavlink.MAV_AUTOPILOT_GENERIC,
            0, 0, mavutil.mavlink.MAV_STATE_ACTIVE,
        )
        self.connection.mav.global_position_int_send(**position)

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None


def main():
    stop = threading.Event()
    previous_handlers = {}
    sender = None
    try:
        config = Config.from_env()
        for signum in (signal.SIGINT, signal.SIGTERM):
            previous_handlers[signum] = signal.signal(signum, lambda *_: stop.set())
        sender = Simulator(config)
        print(f"UAV telemetry to {config.endpoint}, system={config.system_id}, "
              f"component={config.component_id}, rate={config.rate_hz:g} Hz", flush=True)
        started = time.monotonic()
        interval = 1 / config.rate_hz
        while not stop.is_set():
            tick = time.monotonic()
            sender.send_once(tick - started)
            stop.wait(max(0, interval - (time.monotonic() - tick)))
        return 0
    except (ValueError, OSError) as error:
        print(f"UAV simulator error: {error}", file=sys.stderr, flush=True)
        return 1
    finally:
        if sender is not None:
            sender.close()
        for signum, handler in previous_handlers.items():
            signal.signal(signum, handler)


if __name__ == "__main__":
    sys.exit(main())
