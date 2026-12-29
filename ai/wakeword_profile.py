"""Filtre Ridge facultatif, compatible avec les profils du carnet 04."""
from hashlib import sha256
from pathlib import Path
from zipfile import BadZipFile

import numpy as np


INTERVALS = 12
COEFFICIENTS = 12
BANDS = 40
DIM = INTERVALS * (COEFFICIENTS + 1)

DCT = (
    np.sqrt(2 / BANDS)
    * np.cos((np.arange(BANDS)[:, None] + 0.5)
             * np.arange(1, COEFFICIENTS + 1) * np.pi / BANDS)
).astype(np.float32)


def profile_signatures(folder):
    """Git peut changer les fins de ligne du JSON entre Windows et le Pi."""
    weights = (folder / "alumo.tflite").read_bytes()
    frontend = (folder / "frontend.npz").read_bytes()
    config = (folder / "config.json").read_bytes().replace(b"\r\n", b"\n")
    prefix = b"Alumo-voix-v1" + weights + frontend
    return {
        sha256(prefix + data).hexdigest()[:16]
        for data in (config, config.replace(b"\n", b"\r\n"))
    }


def load_profile(folder, directory):
    """Cherche le dernier profil valide dans le seul dossier choisi."""
    root = Path(directory).expanduser()
    if not root.is_dir():
        raise FileNotFoundError("Dossier ALUMO_PROFILE_DIR introuvable.")

    signatures = profile_signatures(folder)
    candidates = [
        file for file in root.glob("*.npz")
        if file.name.partition("_")[0] in signatures
    ]
    # Le carnet nomme les fichiers signature_date_heure.npz.
    for file in sorted(candidates, key=lambda p: p.name.partition("_")[2], reverse=True):
        try:
            with np.load(file, allow_pickle=False) as data:
                weights = data["poids"]
        except (OSError, ValueError, KeyError, TypeError, EOFError, BadZipFile):
            continue
        if (weights.shape == (DIM + 1,) and weights.dtype == np.float32
                and np.isfinite(weights).all()):
            return weights
    raise ValueError("Aucun profil Ridge compatible dans ALUMO_PROFILE_DIR.")


def _unit(x):
    return x / max(float(np.linalg.norm(x)), 1e-7)


def voice_features(mel):
    """Reprend les 156 valeurs du carnet 04 à partir du Log-Mel brut."""
    energy = np.logaddexp.reduce(mel, axis=1)
    active = np.flatnonzero(energy >= energy.max() - 25 * np.log(10) / 10)
    start = max(0, int(active[0]) - 1)
    end = min(len(energy), int(active[-1]) + 2)
    energy, mel = energy[start:end], mel[start:end]

    cepstra = np.maximum(mel, mel.max(axis=1, keepdims=True) - 11.5) @ DCT
    edges = np.linspace(0, len(mel), INTERVALS + 1)
    groups = np.floor((np.arange(len(mel)) + 0.5) * INTERVALS / len(mel)).astype(int)
    rows, curve = [], []
    for i in range(INTERVALS):
        ids = np.flatnonzero(groups == i)
        if not ids.size:
            ids = [min(len(mel) - 1, int(edges[i]))]
        rows.append(cepstra[ids].mean(axis=0))
        curve.append(energy[ids].mean())

    rows, curve = np.asarray(rows), np.asarray(curve)
    spectrum = _unit((rows - 0.75 * rows.mean(axis=0)).ravel())
    contour = _unit(curve - curve.mean())
    return _unit(np.r_[spectrum, 0.45 * contour]).astype(np.float32)
