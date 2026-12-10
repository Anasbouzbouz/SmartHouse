
import os
import json
import joblib
import numpy as np
import tensorflow as tf


# Chemins des fichiers
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(BASE_DIR, "models")

MODEL_PATH = os.path.join(MODEL_DIR, "amiNas_model.keras")
SCALER_PATH = os.path.join(MODEL_DIR, "scaler.pkl")
CLASSES_PATH = os.path.join(MODEL_DIR, "class_names.json")


# Paramètres MFCC
N_MFCC = 40
MAX_LEN = 301

# Seuil de confiance configurable
CONFIDENCE_THRESHOLD = 0.70


class VoicePredictor:

    def __init__(self):

        # Charger le modèle CNN
        self.model = tf.keras.models.load_model(MODEL_PATH)

        # Charger le StandardScaler
        self.scaler = joblib.load(SCALER_PATH)

        # Charger les classes
        with open(CLASSES_PATH, "r", encoding="utf-8") as file:
            self.class_names = json.load(file)

        print("CNN loaded successfully.")
        print("Scaler loaded successfully.")
        print("Classes loaded successfully.")

    def predict(self, mfcc):

        # Vérifier la forme MFCC
        if mfcc.shape != (N_MFCC, MAX_LEN):
            raise ValueError(
                f"Invalid MFCC shape: {mfcc.shape}"
            )

        # Appliquer le même StandardScaler
        mfcc_2d = mfcc.reshape(-1, N_MFCC)

        mfcc_scaled = self.scaler.transform(mfcc_2d)

        mfcc_scaled = mfcc_scaled.reshape(
            N_MFCC, MAX_LEN
        )

        # Ajouter les dimensions pour le CNN
        X_sample = mfcc_scaled[np.newaxis, ..., np.newaxis]

        # Prédiction
        probabilities = self.model.predict(
            X_sample,
            verbose=0
        )[0]

        predicted_index = int(np.argmax(probabilities))
        confidence = float(probabilities[predicted_index])
        print("\n--- DEBUG PREDICTION ---")
        print("Predicted index:", predicted_index)
        print("Predicted class:", self.class_names[str(predicted_index)])
        print("Confidence:", round(confidence * 100, 2), "%")

        print("\nProbabilities:")
        for i, probability in enumerate(probabilities):
            print(
                self.class_names[str(i)],
                ":", round(float(probability) * 100, 2), "%"
            )
        # Refuser la classe inutilisée
        if predicted_index == 3:
            return None, confidence

        # Refuser les prédictions peu fiables
        if confidence < CONFIDENCE_THRESHOLD:
            return None, confidence

        command = self.class_names[str(predicted_index)]

        return command, confidence
