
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

total = 0
correct = 0
accepted = 0
rejected = 0
confused = 0

for folder_name, expected in folders.items():

    folder_path = os.path.join(DATA_PATH, folder_name)
    files = [f for f in os.listdir(folder_path) if f.endswith(".npy")]

    class_total = 0
    class_correct = 0

    for filename in files:

        mfcc = np.load(os.path.join(folder_path, filename))

        # Même preprocessing que pendant l'entraînement
        mfcc_2d = mfcc.reshape(-1, 40)
        mfcc_scaled = predictor.scaler.transform(mfcc_2d)
        mfcc_scaled = mfcc_scaled.reshape(40, 301)

        X = mfcc_scaled[np.newaxis, ..., np.newaxis]

        probabilities = predictor.model.predict(X, verbose=0)[0]

        index = int(np.argmax(probabilities))
        confidence = float(probabilities[index])

        predicted = predictor.class_names[str(index)]

        total += 1
        class_total += 1

        if predicted == expected:
            correct += 1
            class_correct += 1
        else:
            confused += 1

        if confidence >= 0.70:
            accepted += 1
        else:
            rejected += 1

    print("\n", expected)
    print("Fichiers testés :", class_total)
    print("Prédictions correctes :", class_correct)
    print("Accuracy :", round(class_correct / class_total * 100, 2), "%")

print("\n========== RESULTATS GLOBAUX ==========")
print("Total fichiers :", total)
print("Prédictions correctes :", correct)
print("Accuracy globale :", round(correct / total * 100, 2), "%")
print("Prédictions acceptées (>=70%) :", accepted)
print("Prédictions rejetées (<70%) :", rejected)
print("Prédictions incorrectes :", confused)
