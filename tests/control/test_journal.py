import tempfile
import unittest
from pathlib import Path
from threading import Event
from flask import Flask
from database.logger import Journal, register, ROOT

class JournalTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.j = Journal(self.root, interval=30)
        self.addCleanup(self.j.close)

    def test_background_and_shutdown(self):
        tick = Event()
        class Sensor:
            def journal_snapshot(self):
                tick.set()
                return dict(temperature=23.4,humidity=55,distance=None,status="OK")
        self.j.start(Sensor())
        self.assertTrue(tick.wait(2))
        self.j.close()
        self.assertEqual(len(list(self.j.rows("events"))),2)
        row, = self.j.rows("measurements")
        self.assertAlmostEqual(row["temperature_c"],23.4)
        self.assertIsNone(row["distance_cm"])

    def test_display_csv_and_filters(self):
        self.j.add("events","<script>alert(0)</script>")
        for i in range(51):
            self.j.add("ai_metrics","Analyse",confidence=.95,ms=i)
        self.j.close()
        reader = Journal(self.root)
        self.addCleanup(reader.close)
        app = Flask(__name__,template_folder=str(ROOT/'web/templates'))
        register(app,reader)
        c = app.test_client()
        self.assertIn(b'Suivante',c.get('/history').data)
        self.assertIn(b'&lt;script&gt;',c.get('/history?type=events').data)
        self.assertEqual(c.get('/history?date=bad').status_code,400)
        self.assertEqual(c.get('/history?type=xyz').status_code,400)
        self.assertEqual(len(c.get('/history.csv?type=ai_metrics').data.splitlines()),52)
        date = next(reader.rows())["utc"][:10]
        self.assertTrue(list(reader.rows(day=date)))
        self.assertEqual(c.get('/history?page=-1').status_code,400)

    def test_security(self):
        self.j.add("security_events","Intrusion",d=12.0)
        self.j.add("security_events","Acquittement")
        self.j.close()
        self.assertEqual([r["action"] for r in self.j.rows("security_events")],
                         ["Acquittement","Intrusion"])

if __name__=="__main__":
    unittest.main()
