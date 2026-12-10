
import os
import numpy as np
from ai.predictor import VoicePredictor

predictor = VoicePredictor()

DATA_PATH = r"C:\Users\Venom\Desktop\Master S1\Systeme embarque\Projet\DATA\npy"

folders = {
    "OUVRE LA PORTE": "OPEN_DOOR",
    "FERME LA PORTE": "CLOSE_DOOR",
    "ALUMER LA LUMIERE": "TURN_ON_LIGHTS",
    "ETEINS LA LUMIERE": "TURN_OFF_LIGHTS"
}

for folder_name, expected_command in folders.items():

    folder_path = os.path.join(DATA_PATH, folder_name)
    files = [f for f in os.listdir(folder_path) if f.endswith(".npy")]

    if not files:
        print(f"Aucun fichier dans {folder_name}")
        continue

    file_path = os.path.join(folder_path, files[0])
    mfcc = np.load(file_path)

    command, confidence = predictor.predict(mfcc)

    print("\n------------------------------")
    print("Commande réelle :", expected_command)
    print("Commande prédite :", command)
    print("Confiance :", round(confidence * 100, 2), "%")
    print("Résultat :", "CORRECT" if command == expected_command else "INCORRECT")
