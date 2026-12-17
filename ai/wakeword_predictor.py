"""Wake Word ALUMO: frontend Log-Mel du notebook, modèle LiteRT."""
from pathlib import Path
from math import gcd
import json
import numpy as np
from scipy.signal import resample_poly

MODEL_DIR = Path(__file__).resolve().parent / "models" / "wakeword"


def dbfs(signal):
    return 10 * np.log10(max(1e-12, float(np.mean(signal * signal))))


class WakeWordPredictor:
    def __init__(self, folder=MODEL_DIR):
        from ai_edge_litert.interpreter import Interpreter
        folder = Path(folder)
        cfg = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        self.sr, self.n, self.hop, self.repeats = (
            int(cfg[k]) for k in ("sr", "samples", "hop", "repeats")
        )
        self.frame, self.step, self.fft = (
            int(cfg[k]) for k in ("frame", "step", "fft")
        )
        self.threshold = float(cfg["threshold"])
        if cfg["labels"] != ["negative", "alumo"] or self.n % self.hop:
            raise ValueError("Configuration wake word incompatible")
        with np.load(folder / "frontend.npz", allow_pickle=False) as data:
            self.filters = data["filters"]
            self.window = data["window"]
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
        print(f"Wake Word ALUMO : seuil {self.threshold:.2f}, silence {silence:.4f}", flush=True)

    def logmel(self, x):
        frames = np.lib.stride_tricks.sliding_window_view(x, self.frame)[::self.step]
        power = np.abs(np.fft.rfft(frames * self.window, n=self.fft)) ** 2
        mel = np.log(np.maximum(power.astype("float32") @ self.filters, 1e-8))
        return ((mel - mel.mean(dtype=np.float64)) /
                (mel.std(dtype=np.float64) + 1e-5)).astype("float32")[..., None]

    def score(self, x):
        self.rt.set_tensor(self.inp, self.logmel(x)[None, ...])
        self.rt.invoke()
        return float(self.rt.get_tensor(self.out)[0, 0])


class WakeWordStream:
    """Consomme les blocs WebSocket à leur fréquence native."""
    def __init__(self, model, sample_rate):
        self.model = model
        self.source_hop = round(sample_rate * model.hop / model.sr)
        d = gcd(self.source_hop, model.hop)
        self.up, self.down = model.hop // d, self.source_hop // d
        self.floor = None
        self.reset()
        print("Wake Word : restez silencieux pendant la calibration (3 s).", flush=True)

    @property
    def calibrating(self):
        return self.floor is None

    def reset(self):
        self.pending = np.empty(0, dtype=np.float32)
        self.buf = np.zeros(self.model.n, dtype=np.float32)
        self.filled = self.hits = 0
        self.calibration = []

    def process(self, audio):
        self.pending = np.concatenate((self.pending, audio))
        m = self.model
        while len(self.pending) >= self.source_hop:
            block = self.pending[:self.source_hop]
            self.pending = self.pending[self.source_hop:]
            if self.up != self.down:
                block = resample_poly(block, self.up, self.down).astype(np.float32)
            if self.calibrating:
                self.calibration.append(block)
                if len(self.calibration) * m.hop >= 3 * m.sr:
                    self.floor = dbfs(np.concatenate(self.calibration))
                    self.calibration.clear()
                    print(f"Wake Word prêt : bruit {self.floor:.1f} dBFS", flush=True)
                continue
            self.buf[:-m.hop] = self.buf[m.hop:]
            self.buf[-m.hop:] = block
            self.filled += m.hop
            if self.filled < m.n:
                continue
            # Le seuil énergétique est identique au kit fourni (+8 dB).
            if dbfs(self.buf) <= self.floor + 8:
                self.hits = 0
                continue
            confidence = m.score(self.buf)
            self.hits = self.hits + 1 if confidence >= m.threshold else 0
            if self.hits >= m.repeats:
                self.reset()
                return confidence
        return None
