"""Prétraitement des commandes  mono, 16 kHz, selon Lab_WAV_Renommage."""
import numpy as np

SAMPLE_RATE = 16000
TARGET_LENGTH = 3 * SAMPLE_RATE
TOP_DB = 25
FRAME_LENGTH = SAMPLE_RATE // 50  # 20 ms


def prepare_waveform(audio):
    """Reproduire la découpe énergétique et le centrage du dataset."""
    signal = np.asarray(audio, dtype=np.float32)
    if signal.ndim != 1 or not signal.size or not np.isfinite(signal).all():
        raise ValueError("Signal mono vide ou invalide.")
    if not signal.any():
        raise ValueError("Signal silencieux.")

    frames = np.pad(signal.astype(np.float64), (0, -len(signal) % FRAME_LENGTH))
    energy = np.mean(frames.reshape(-1, FRAME_LENGTH) ** 2, axis=1)
    active = np.flatnonzero(energy >= energy.max() * 10 ** (-TOP_DB / 10))
    start = max(0, (int(active[0]) - 3) * FRAME_LENGTH)
    end = min(len(signal), (int(active[-1]) + 4) * FRAME_LENGTH)
    signal = signal[start:end][:TARGET_LENGTH]
    missing = TARGET_LENGTH - len(signal)
    return np.pad(signal, (missing // 2, missing - missing // 2)).astype(np.float32)
