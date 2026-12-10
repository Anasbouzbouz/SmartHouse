
import numpy as np
import time
from pathlib import Path

from ai.predictor import VoicePredictor

# Charger le modele une seule fois
predictor = VoicePredictor()

# Dossier des fichiers de test
TEST_DIR = Path("audio/test")

# Parcourir tous les fichiers NPY
for file in sorted(TEST_DIR.glob("*.npy")):

    print("\n================================")
    print("Fichier :", file.name)

    # Charger les MFCC
    mfcc = np.load(file)

    # Mesurer le temps de prediction
    start = time.perf_counter()

    command, confidence = predictor.predict(mfcc)

    latency = (time.perf_counter() - start) * 1000

    print("\n--- RESULTAT ---")
    print("Commande :", command)
    print("Confiance :", round(confidence * 100, 2), "%")
    print("Latence :", round(latency, 2), "ms")
