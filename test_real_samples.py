
import os
import numpy as np
from ai.predictor import VoicePredictor

predictor = VoicePredictor()

TEST_PATH = r"C:\Users\Venom\Desktop\Master S1\Systeme embarque\Projet\DATA\npy\TEST"

files = sorted(
    f for f in os.listdir(TEST_PATH)
    if f.endswith(".npy")
)

for filename in files:
    print("\n==============================")
    print("Fichier :", filename)

    mfcc = np.load(os.path.join(TEST_PATH, filename))

    print("MFCC shape :", mfcc.shape)

    command, confidence = predictor.predict(mfcc)

    print("Commande prédite :", command)
    print("Confiance :", round(confidence * 100, 2), "%")
