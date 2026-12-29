"""Détection d'Alumo sur le flux du téléphone, avec un profil Ridge facultatif."""
import json
import os
from math import gcd
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from .wakeword_profile import BANDS, load_profile, voice_features

MODEL_DIR = Path(__file__).resolve().parent / "models" / "wakeword"


def dbfs(signal):
    power = float(np.mean(signal * signal, dtype=np.float64))
    return float(10 * np.log10(max(1e-12, power)))


def _interpreter():
    # LiteRT sur le Pi, avec les mêmes alternatives que dans le carnet sur PC.
    try:
        from ai_edge_litert.interpreter import Interpreter
    except ImportError:
        try:
            from tflite_runtime.interpreter import Interpreter
        except ImportError:
            import tensorflow as tf
            Interpreter = tf.lite.Interpreter
    return Interpreter


class WakeWordPredictor:
    def __init__(self, folder=MODEL_DIR, profile_dir=None):
        folder = Path(folder)
        cfg = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        self.sr, self.n, self.hop, self.repeats = (
            int(cfg[k]) for k in ("sr", "samples", "hop", "repeats")
        )
        self.frame, self.step, self.fft = (
            int(cfg[k]) for k in ("frame", "step", "fft")
        )
        self.threshold = float(cfg["threshold"])
        if (cfg["labels"] != ["negative", "alumo"] or not 0 < self.threshold < 1
                or (self.sr, self.n, self.hop) != (16000, 24000, 1600)
                or (self.frame, self.step, self.fft) != (400, 160, 512)):
            raise ValueError("Configuration wake word incompatible")
        with np.load(folder / "frontend.npz", allow_pickle=False) as data:
            self.filters = data["filters"].astype(np.float32)
            self.window = data["window"].astype(np.float32)
        if self.filters.shape != (self.fft // 2 + 1, BANDS) or self.window.shape != (self.frame,):
            raise ValueError("Dimensions du frontend Log-Mel incompatibles")

        Interpreter = _interpreter()
        self.rt = Interpreter(model_path=str(folder / "alumo.tflite"), num_threads=2)
        self.rt.allocate_tensors()
        inp = self.rt.get_input_details()[0]
        out = self.rt.get_output_details()[0]
        self.inp, self.out = inp["index"], out["index"]
        zero = np.zeros(self.n, dtype=np.float32)
        if tuple(inp["shape"]) != (1, *self.logmel(zero).shape) or inp["dtype"] != np.float32:
            raise ValueError("Frontend Log-Mel incompatible")
        if tuple(out["shape"]) != (1, 1) or out["dtype"] != np.float32:
            raise ValueError("Sortie wake word incompatible")
        silence = self.score(zero)
        if not np.isfinite(silence) or silence >= self.threshold:
            raise ValueError("Le modèle détecte le silence numérique")

        if profile_dir is None:
            profile_dir = os.environ.get("ALUMO_PROFILE_DIR", "").strip()
        self.profile = load_profile(folder, profile_dir) if profile_dir else None
        mode = "DS-CNN + Ridge" if self.profile is not None else "DS-CNN seul"
        print(f"Wake Word ALUMO : {mode}, seuil {self.threshold:.2f}, silence {silence:.4f}", flush=True)

    def _mel(self, x):
        frames = np.lib.stride_tricks.sliding_window_view(x, self.frame)[::self.step]
        power = np.abs(np.fft.rfft(frames * self.window, n=self.fft)) ** 2
        return np.log(np.maximum(power.astype(np.float32) @ self.filters, 1e-8))

    @staticmethod
    def _standardize(mel):
        scaled = (mel - mel.mean(dtype=np.float64)) / (mel.std(dtype=np.float64) + 1e-5)
        return scaled.astype(np.float32)[..., None]

    def logmel(self, x):
        return self._standardize(self._mel(x))

    def _infer(self, mel):
        self.rt.set_tensor(self.inp, self._standardize(mel)[None, ...])
        self.rt.invoke()
        return float(self.rt.get_tensor(self.out)[0, 0])

    def score(self, x):
        """Score brut du DS-CNN pour les tests du modèle."""
        return self._infer(self._mel(x))

    def detect(self, x):
        """Le serveur attend le score accepté ou None."""
        mel = self._mel(x)
        score = self._infer(mel)
        if not self.threshold <= score <= 1.0:
            return None
        if self.profile is not None:
            margin = float(voice_features(mel) @ self.profile[:-1] + self.profile[-1])
            if not np.isfinite(margin) or margin <= 0:
                return None
        return score


class WakeWordStream:
    """Consomme les blocs WebSocket à leur fréquence native."""
    START_DB = 8.0
    END_DB = 4.0
    QUIET_BLOCKS = 3  # 300 ms de silence pour terminer le segment

    def __init__(self, model, sample_rate):
        self.model = model
        self.source_hop = round(sample_rate * model.hop / model.sr)
        if self.source_hop < 1:
            raise ValueError("Fréquence audio invalide")
        d = gcd(self.source_hop, model.hop)
        self.up, self.down = model.hop // d, self.source_hop // d
        self.max_blocks = model.n // model.hop
        self.floor = None
        self.reset()
        print("Wake Word : restez silencieux pendant la calibration (3 s).", flush=True)

    @property
    def calibrating(self):
        return self.floor is None

    def reset(self):
        # Le serveur réinitialise le flux entre les commandes. Conserver le bruit de fond.
        self.pending = np.empty(0, dtype=np.float32)
        self.calibration = []
        self._reset_segment()

    def _reset_segment(self, previous=None):
        self.previous = previous
        self.parts = []
        self.active = self.quiet = 0
        self.too_long = False

    def _segment(self, block, level):
        above = level - self.floor
        if not self.parts:
            if above <= self.START_DB:
                self.previous = block
                return None
            if self.previous is not None:
                self.parts.append(self.previous)

        self.parts.append(block)
        self.active += int(above > self.START_DB)
        self.quiet = self.quiet + 1 if above <= self.END_DB else 0
        if len(self.parts) > self.max_blocks + self.QUIET_BLOCKS + 1:
            self.parts.pop(0)
            self.too_long = True
        if self.quiet < self.QUIET_BLOCKS:
            return None

        clip = None
        if not self.too_long and 2 <= self.active <= self.max_blocks:
            # Conserver un bloc de silence après le mot, puis centrer sur 1,5 s.
            end = len(self.parts) - self.QUIET_BLOCKS + 1
            samples = np.concatenate(self.parts[:end])
            n = self.model.n
            start = max(0, (len(samples) - n) // 2)
            samples = samples[start:start + n]
            pad = n - len(samples)
            clip = np.pad(samples, (pad // 2, pad - pad // 2))

        self._reset_segment(block)
        return clip

    def process(self, audio):
        self.pending = np.concatenate((self.pending, audio))
        while len(self.pending) >= self.source_hop:
            block = self.pending[:self.source_hop]
            self.pending = self.pending[self.source_hop:]
            if self.up != self.down:
                block = resample_poly(block, self.up, self.down).astype(np.float32)

            level = dbfs(block)
            if self.calibrating:
                self.calibration.append(level)
                if len(self.calibration) * self.model.hop >= 3 * self.model.sr:
                    self.floor = float(np.median(self.calibration))
                    self.calibration.clear()
                    print(f"Wake Word prêt : bruit {self.floor:.1f} dBFS", flush=True)
                continue

            clip = self._segment(block, level)
            if clip is not None:
                confidence = self.model.detect(clip)
                if confidence is not None:
                    self.reset()
                    return confidence
        return None
