"""Tests hors matériel, sans accès à la base de production."""
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from importlib.util import module_from_spec, spec_from_file_location
from flask import Flask
from database.logger import Journal, ROOT, register
from benchmarks.monitor import Monitor, register as register_monitor


class Reliability(unittest.TestCase):
    def test_dht_recovery(self):
        spec = spec_from_file_location("fake_sensors", ROOT / "hardware/sensors.py")
        module = module_from_spec(spec)
        with patch.dict(sys.modules, {n: Mock() for n in ("board", "adafruit_dht", "gpiozero")}):
            spec.loader.exec_module(module)
            module.ULTRASONIC_ENABLED = False
            m = module.SensorManager()
        self.addCleanup(m.close)
        m.report_error = Mock()
        m.dht.temperature, m.dht.humidity = 21, 42
        with patch.object(module, "time") as clock:
            clock.monotonic.return_value = 0
            stamp = m.get_status()["dht_last_valid"]
            self.assertTrue(stamp)
            m.dht.temperature, m.dht.humidity = 30, None
            self.assertEqual(m.get_temperature(), 21)
            for i in range(1, 6):
                clock.monotonic.return_value = i * module.DHT_READ_INTERVAL
                data = m.get_status()
                self.assertEqual(data["dht_last_valid"], stamp)
                self.assertEqual(data["temperature"], 21)
                self.assertFalse(data["dht_ok"])
                self.assertIsNone(m.get_temperature())
                self.assertIsNone(m.journal_snapshot()["humidity"])
                self.assertEqual(m.report_error.call_count, int(i >= 3))
            clock.monotonic.return_value += module.DHT_READ_INTERVAL
            m.dht.humidity = 51
            self.assertEqual(m.get_temperature(), 30)
            self.assertEqual(m.failures, 0)

    def test_disconnect(self):
        journal = Mock()
        for code in (1000, 1001, 1005, 1006, 1011, None):
            Journal.socket_closed(journal, Mock(reason=code))
        self.assertEqual(journal.add.call_count, 3)
        self.assertEqual(journal.error.call_count, 3)

    def test_exports(self):
        with tempfile.TemporaryDirectory() as folder:
            from pathlib import Path
            j = Journal(Path(folder))
            m = Monitor(lambda: "sleep", lambda: False)
            try:
                app = Flask(__name__)
                register(app, j)
                register_monitor(app, m)
                client = app.test_client()
                for path in ("/history.csv?type=events", "/benchmark.csv?type=events"):
                    normal = client.get(path).data.decode("utf-8-sig")
                    excel = client.get(path + "&excel=1").data.decode("utf-8-sig")
                    self.assertTrue(normal.startswith("utc;"))
                    self.assertEqual(excel, "sep=;\r\n" + normal)
            finally:
                m.close()
                j.close()
