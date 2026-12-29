"""Tests du détecteur sans téléphone, microphone ni GPIO."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from ai.wakeword_predictor import MODEL_DIR, WakeWordPredictor, WakeWordStream
from ai.wakeword_profile import DIM, load_profile, profile_signatures


def flux(rate=16000):
    model = Mock(sr=16000, hop=1600, n=24000)
    model.detect.return_value = 0.98
    return WakeWordStream(model, rate)


def blocs(levels, rate=16000):
    return np.repeat(np.asarray(levels, dtype=np.float32), rate // 10)


class TestStream(unittest.TestCase):
    def test_calibration_et_reset(self):
        stream = flux()
        stream.process(blocs([0.001] * 29))
        self.assertTrue(stream.calibrating)
        stream.process(blocs([0.1]))
        self.assertAlmostEqual(stream.floor, -60, places=3)
        stream.process(blocs([0.1] * 3))
        stream.reset()
        self.assertFalse(stream.calibrating)
        stream.process(blocs([0.001] * 20))
        stream.model.detect.assert_not_called()

    def test_flux_websocket(self):
        for rate in (16000, 44100, 48000):
            with self.subTest(rate=rate):
                stream = flux(rate)
                samples = blocs([0.001] * 32 + [0.05] * 5 + [0.001] * 10, rate)
                events = []
                for i in range(0, samples.size, 4096):
                    score = stream.process(samples[i:i + 4096])
                    if score is not None:
                        events.append(score)
                self.assertEqual(events, [0.98])
                stream.model.detect.assert_called_once()
                clip = stream.model.detect.call_args.args[0]
                self.assertEqual(clip.shape, (24000,))
                self.assertEqual(clip.dtype, np.float32)
                self.assertTrue(np.isfinite(clip).all())

    def test_hysteresis_et_centrage(self):
        stream = flux()
        stream.process(blocs([0.001] * 31))
        # 0,002 est entre les seuils de début et de fin.
        self.assertIsNone(stream.process(blocs([0.05, 0.05, 0.002, 0.001, 0.001])))
        stream.model.detect.assert_not_called()
        self.assertEqual(stream.process(blocs([0.001])), 0.98)
        expected = np.pad(blocs([0.001, 0.05, 0.05, 0.002, 0.001]), 8000)
        np.testing.assert_array_equal(stream.model.detect.call_args.args[0], expected)

    def test_segments_trop_courts_ou_trop_longs(self):
        stream = flux()
        stream.process(blocs([0.001] * 32 + [0.05] + [0.001] * 4))
        stream.process(blocs([0.05] * 40 + [0.001] * 5))
        stream.model.detect.assert_not_called()

    def test_rejet_puis_reveil(self):
        stream = flux()
        stream.model.detect.side_effect = [None, 0.92]
        stream.process(blocs([0.001] * 31))
        mot = blocs([0.06] * 4 + [0.001] * 4)
        self.assertIsNone(stream.process(mot))
        self.assertEqual(stream.process(mot), 0.92)


class TestRidge(unittest.TestCase):
    def test_decision_conditionnelle(self):
        model = WakeWordPredictor.__new__(WakeWordPredictor)
        model._mel = Mock(return_value=np.zeros((148, 40), dtype=np.float32))
        model._infer = Mock(return_value=0.85)
        model.threshold = 0.87
        model.profile = np.zeros(DIM + 1, dtype=np.float32)
        x = np.zeros(24000, dtype=np.float32)
        with patch("ai.wakeword_predictor.voice_features") as features:
            self.assertIsNone(model.detect(x))
            features.assert_not_called()

        model._infer.return_value = 0.998
        self.assertIsNone(model.detect(x))
        model.profile[-1] = 0.5
        self.assertEqual(model.detect(x), 0.998)
        model.profile[-1] = -0.5
        self.assertIsNone(model.detect(x))
        model.profile = None
        self.assertEqual(model.detect(x), 0.998)

    def test_profils_windows_linux_et_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("alumo.tflite", "frontend.npz"):
                (root / name).write_bytes(name.encode())
            cfg = root / "config.json"
            cfg.write_bytes(b'{\n  "threshold": 0.87\n}')
            signatures = profile_signatures(root)
            cfg.write_bytes(cfg.read_bytes().replace(b"\n", b"\r\n"))
            self.assertEqual(signatures, profile_signatures(root))
            a, b = sorted(signatures)
            weights = np.ones(DIM + 1, dtype=np.float32)
            np.savez(root / f"{a}_01.npz", poids=-weights)
            np.savez(root / f"{b}_02.npz", poids=weights)
            np.savez(root / f"{b}_03.npz", poids=weights[:-1])
            np.testing.assert_array_equal(load_profile(root, root), weights)
            cfg.write_bytes(b'{"threshold": 0.5}')
            with self.assertRaises(ValueError):
                load_profile(root, root)

    def test_export_alumo(self):
        model = WakeWordPredictor(MODEL_DIR, profile_dir="")
        self.assertAlmostEqual(model.threshold, 0.87)
        silence = np.zeros(model.n, dtype=np.float32)
        self.assertEqual(model.logmel(silence).shape, (148, 40, 1))
        self.assertIsNone(model.detect(silence))


if __name__ == "__main__":
    unittest.main()
