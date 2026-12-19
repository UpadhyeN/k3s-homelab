"""UAV-T1: contract checks for UAV-R1, including real MAVLink UDP processes."""

from contextlib import redirect_stderr
from io import BytesIO, StringIO
import math
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2] / "code" / "uavsim"
sys.path.insert(0, str(ROOT))

from pymavlink import mavutil
import uav_simulator as sim


SETTINGS = ("MAVLINK_ENDPOINT", "MAVLINK_SYSTEM_ID", "MAVLINK_COMPONENT_ID", "SIM_RATE_HZ")


class ConfigTests(unittest.TestCase):
    def test_defaults_and_environment(self):
        config = sim.Config.from_env({})
        self.assertEqual((config.endpoint, config.system_id, config.component_id, config.rate_hz),
                         ("udpout:127.0.0.1:14550", 1, 1, 1))
        with patch.dict(os.environ, {"MAVLINK_SYSTEM_ID": "42"}, clear=True):
            self.assertEqual(sim.Config.from_env().system_id, 42)

    def test_valid_overrides_and_boundaries(self):
        for endpoint in ("udpout:localhost:1", "udpout:127.0.0.1:65535",
                         "udpout:receiver.default.svc.cluster.local:14550"):
            for ident, rate in (("1", "0.1"), ("255", "50")):
                with self.subTest(endpoint=endpoint, ident=ident, rate=rate):
                    config = sim.Config.from_env(dict(zip(SETTINGS, (endpoint, ident, ident, rate))))
                    self.assertEqual(config.endpoint, endpoint)
                    self.assertEqual((config.system_id, config.component_id), (int(ident), int(ident)))
                    self.assertEqual(config.rate_hz, float(rate))

    def test_invalid_configuration_names_setting(self):
        bad_values = {
            "MAVLINK_ENDPOINT": ("", "udpout::14550", "udpin:127.0.0.1:14550", "tcp:host:10",
                                 "/dev/ttyUSB0", "udpout:host:0", "udpout:host:65536",
                                 "udpout:host:abc", "udpout:host", "udpout:ho st:14550",
                                 "udpout:[::1]:14550", "udpout://host:14550"),
            "MAVLINK_SYSTEM_ID": ("", "0", "256", "1.5", "abc"),
            "MAVLINK_COMPONENT_ID": ("", "0", "256", "1.5", "abc"),
            "SIM_RATE_HZ": ("", "0", "-1", "0.09", "50.1", "nan", "inf", "-inf", "abc"),
        }
        for key, values in bad_values.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    with self.assertRaisesRegex(ValueError, key):
                        sim.Config.from_env({key: value})


class PositionTests(unittest.TestCase):
    def test_units_circle_repeat_and_velocity(self):
        expected_fields = {"time_boot_ms", "lat", "lon", "alt", "relative_alt", "vx", "vy", "vz", "hdg"}
        first = sim.position_at(0)
        self.assertNotEqual((first["lat"], first["lon"]),
                            (sim.position_at(15)["lat"], sim.position_at(15)["lon"]))
        for elapsed in (0, 0.125, 10, 15, 30, 45, 60, 3600):
            with self.subTest(elapsed=elapsed):
                p = sim.position_at(elapsed)
                self.assertEqual(p, sim.position_at(elapsed))
                self.assertEqual(set(p), expected_fields)
                self.assertTrue(all(type(v) is int for v in p.values()))
                self.assertEqual(p["time_boot_ms"], round(elapsed * 1000) % 2**32)
                self.assertEqual((p["alt"], p["relative_alt"], p["vz"]), (500000, 10000, 0))
                north = (p["lat"] / 1e7 - 47.397742) * 111320
                east = (p["lon"] / 1e7 - 8.545594) * 111320 * math.cos(math.radians(47.397742))
                self.assertAlmostEqual(math.hypot(north, east), 10, delta=0.2)
                self.assertAlmostEqual(math.hypot(p["vx"], p["vy"]), 100 * 2 * math.pi * 10 / 60, delta=2)
                self.assertTrue(0 <= p["hdg"] < 36000)
                expected_heading = math.degrees(math.atan2(p["vy"], p["vx"])) % 360
                heading_error = (p["hdg"] / 100 - expected_heading + 180) % 360 - 180
                self.assertAlmostEqual(heading_error, 0, delta=1)
                later = sim.position_at(elapsed + 0.1)
                north_speed = (later["lat"] - p["lat"]) / 1e7 * 111320 / 0.1
                east_speed = (later["lon"] - p["lon"]) / 1e7 * 111320 * math.cos(math.radians(47.397742)) / 0.1
                self.assertAlmostEqual(p["vx"] / 100, north_speed, delta=0.2)
                self.assertAlmostEqual(p["vy"] / 100, east_speed, delta=0.2)
        for key in expected_fields - {"time_boot_ms"}:
            self.assertEqual(first[key], sim.position_at(60)[key])

    def test_timestamp_wrap_and_bad_times(self):
        self.assertEqual(sim.position_at(2**32 / 1000 + 1)["time_boot_ms"], 1000)
        for elapsed in (-1, float("nan"), float("inf"), -float("inf")):
            with self.subTest(elapsed=elapsed), self.assertRaises(ValueError):
                sim.position_at(elapsed)


class SenderTests(unittest.TestCase):
    def test_import_does_not_connect(self):
        result = subprocess.run([sys.executable, "-c",
                                 "from unittest.mock import patch; "
                                 "from pymavlink import mavutil; "
                                 "p=patch.object(mavutil, 'mavlink_connection', side_effect=AssertionError('connected')); "
                                 "p.start(); import uav_simulator"], cwd=ROOT, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_send_once_real_encoded_fields_and_close(self):
        stream = BytesIO()
        connection = Mock()
        connection.mav = mavutil.mavlink.MAVLink(stream, srcSystem=7, srcComponent=8)
        sender = sim.Simulator(sim.Config.from_env({}), connection=connection)
        sender.send_once(1.25)
        messages = mavutil.mavlink.MAVLink(None).parse_buffer(stream.getvalue())
        self.assertEqual([m.get_type() for m in messages], ["HEARTBEAT", "GLOBAL_POSITION_INT"])
        hb, position = messages
        self.assertEqual((hb.type, hb.autopilot, hb.base_mode, hb.custom_mode, hb.system_status),
                         (mavutil.mavlink.MAV_TYPE_QUADROTOR, mavutil.mavlink.MAV_AUTOPILOT_GENERIC,
                          0, 0, mavutil.mavlink.MAV_STATE_ACTIVE))
        for field, expected in sim.position_at(1.25).items():
            self.assertEqual(getattr(position, field), expected)
        sender.close()
        self.assertTrue(connection.close.called)

    def test_connection_and_send_errors_exit_clearly(self):
        for stage in ("connect", "send"):
            with self.subTest(stage=stage), patch.dict(os.environ, {}, clear=True):
                output = StringIO()
                with patch.object(mavutil, "mavlink_connection") as connect:
                    if stage == "connect":
                        connect.side_effect = OSError("receiver DNS unavailable")
                    else:
                        connect.return_value.mav.heartbeat_send.side_effect = OSError("UDP send failed")
                    with redirect_stderr(output):
                        try:
                            code = sim.main()
                        except SystemExit as error:
                            code = error.code
                self.assertIsInstance(code, int)
                self.assertNotEqual(code, 0)
                self.assertTrue(output.getvalue().strip())


class ProcessTests(unittest.TestCase):
    def environment(self, endpoint, rate="10"):
        env = os.environ.copy()
        for setting in SETTINGS:
            env.pop(setting, None)
        env.update(MAVLINK_ENDPOINT=endpoint, MAVLINK_SYSTEM_ID="23", MAVLINK_COMPONENT_ID="17", SIM_RATE_HZ=rate)
        return env

    def stop(self, process, signum):
        started = time.monotonic()
        process.send_signal(signum)
        stdout, stderr = process.communicate(timeout=5)
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(process.returncode, 0, stdout + stderr)

    def test_real_udp_telemetry_and_sigterm(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
            receiver.bind(("127.0.0.1", 0))
            receiver.settimeout(0.5)
            port = receiver.getsockname()[1]
            process = subprocess.Popen([sys.executable, "uav_simulator.py"], cwd=ROOT,
                                       env=self.environment(f"udpout:127.0.0.1:{port}"),
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                parser = mavutil.mavlink.MAVLink(None)
                messages = []
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    try:
                        messages.extend(parser.parse_buffer(receiver.recv(65535)) or [])
                    except socket.timeout:
                        continue
                    if sum(m.get_type() == "GLOBAL_POSITION_INT" for m in messages) >= 3:
                        break
                positions = [m for m in messages if m.get_type() == "GLOBAL_POSITION_INT"]
                heartbeats = [m for m in messages if m.get_type() == "HEARTBEAT"]
                self.assertGreaterEqual(len(positions), 3, "No repeated telemetry received")
                self.assertGreaterEqual(len(heartbeats), 3)
                self.assertTrue(all((m.get_srcSystem(), m.get_srcComponent()) == (23, 17) for m in messages))
                self.assertGreater(positions[-1].time_boot_ms, positions[0].time_boot_ms)
                self.assertNotEqual((positions[0].lat, positions[0].lon), (positions[-1].lat, positions[-1].lon))
                self.stop(process, signal.SIGTERM)
            finally:
                if process.poll() is None:
                    process.kill()
                process.communicate(timeout=5)

    def test_no_listener_and_low_rate_signal_shutdown(self):
        # Reserve then release a UDP port: sender starts with no listener/handshake.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        for signum in (signal.SIGTERM, signal.SIGINT):
            with self.subTest(signum=signum):
                process = subprocess.Popen([sys.executable, "uav_simulator.py"], cwd=ROOT,
                                           env=self.environment(f"udpout:127.0.0.1:{port}", "0.1"),
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                try:
                    time.sleep(0.5)
                    self.assertIsNone(process.poll(), "Sender exited without a UDP listener")
                    self.stop(process, signum)
                finally:
                    if process.poll() is None:
                        process.kill()
                    process.communicate(timeout=5)

    def test_cli_bad_configuration(self):
        result = subprocess.run([sys.executable, "uav_simulator.py"], cwd=ROOT,
                                env=self.environment("tcp:localhost:1234"),
                                capture_output=True, text=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MAVLINK_ENDPOINT", result.stderr)


if __name__ == "__main__":
    unittest.main()
