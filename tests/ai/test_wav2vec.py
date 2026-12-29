"""Test indépendant sur un fichier audio. Ne touche pas aux GPIO."""
import argparse
import time
from pathlib import Path

import librosa
import torch

from ai.wav2vec_predictor import Wav2VecPredictor
from audio.wav2vec_preprocessing import SAMPLE_RATE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", nargs="?", type=Path, help="WAV ou autre fichier audio")
    parser.add_argument("--prepared", action="store_true", help="WAV du dataset déjà préparé")
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()
    torch.set_num_threads(args.threads)
    start = time.perf_counter()
    predictor = Wav2VecPredictor()
    print(f"Modèle chargé en {time.perf_counter() - start:.2f} s")
    print("Classes :", predictor.classes)
    print("Seuil :", predictor.threshold)
    if args.audio is None:
        print("Chargement OK. Fournir le chemin d'un fichier audio pour la prédiction.")
        return
    signal, _ = librosa.load(args.audio, sr=SAMPLE_RATE, mono=True)
    start = time.perf_counter()
    scores = predictor.probabilities(signal, prepared=args.prepared)
    elapsed = 1000 * (time.perf_counter() - start)
    command, confidence = predictor.decode(scores)
    print(f"Commande : {command or 'inconnue'}")
    print(f"Confiance : {confidence:.2%}")
    print(f"Latence prétraitement + inférence : {elapsed:.1f} ms")
    for label, probability in sorted(zip(predictor.classes, scores), key=lambda x: -x[1]):
        print(f"  {label:25s} {probability:.2%}")


if __name__ == "__main__":
    main()
