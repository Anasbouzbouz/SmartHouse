import unittest
import time
from pathlib import Path
from flask import Flask
from benchmarks.monitor import Monitor, register, usage

class Tests(unittest.TestCase):
    def setUp(self):
        self.m=Monitor(lambda:"sleep",lambda:False)
        self.addCleanup(self.m.close)
        app=Flask(__name__,template_folder=str(Path(__file__).resolve().parents[2]/"web/templates"))
        register(app,self.m)
        self.client=app.test_client()

    def test_cpu(self):
        self.assertEqual(usage((10,4),(110,79)),25)
        self.assertIsNone(usage(None,(1,1)))

    def test_metrics(self):
        for i in range(1,21):
            self.m.add("command",i,"vocal")
        data=self.client.get("/api/benchmark").get_json()
        self.assertEqual(data["summary"]["command"]["p95"],19)
        self.assertEqual(data["summary"]["command"]["avg"],10.5)
        self.assertIsNone(data["summary"]["wake"]["avg"])
        self.assertEqual(self.client.get("/benchmark").status_code,200)
        self.assertEqual(len(self.client.get("/benchmark.csv").data.splitlines()),21)

    def test_capacity(self):
        for i in range(501):
            self.m.add("wake",i,"vocal")
        self.assertEqual(len(self.m.snapshot()[1]),500)

    def test_call(self):
        self.assertTrue(self.m.call("speech","manuel",lambda:True))
        with self.assertRaises(ValueError):
            self.m.call("execute","manuel",int,"abc")
        self.assertEqual(self.m.snapshot()[1][-1]["result"],"exception")

    def test_collect(self):
        self.m.start(time.perf_counter())
        for i in range(45):
            if self.m.snapshot()[0]:
                break
            time.sleep(.1)
        self.assertEqual(self.m.snapshot()[0][-1]["state"],"sleep")

if __name__=="__main__":
    unittest.main()
