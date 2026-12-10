
import os
import json
import joblib
import numpy as np
from ai_edge_litert.interpreter import Interpreter


# Chemins des fichiers
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(BASE_DIR, "models")

MODEL_PATH = os.path.join(MODEL_DIR, "amiNas_model.tflite")
SCALER_PATH = os.path.join(MODEL_DIR, "scaler.pkl")
CLASSES_PATH = os.path.join(MODEL_DIR, "class_names.json")


# Parametres MFCC
N_MFCC = 40
MAX_LEN = 301

CONFIDENCE_THRESHOLD = 0.70


class VoicePredictor:

    def __init__(self):

        # Charger le modele TFLite
        self.interpreter = Interpreter(
            model_path=MODEL_PATH,
            num_threads=2
        )

        self.interpreter.allocate_tensors()

        # Recuperer les informations du modele
        self.input_details = self.interpreter.get_input_details()
        self.output_details = self.interpreter.get_output_details()

        # Charger le scaler
        self.scaler = joblib.load(SCALER_PATH)

        # Charger les classes
        with open(CLASSES_PATH, "r", encoding="utf-8") as file:
            self.class_names = json.load(file)

        # Verifier le nombre de classes
        num_classes = int(self.output_details[0]["shape"][-1])

        if set(self.class_names) != {
            str(i) for i in range(num_classes)
        }:
            raise ValueError("Classes incompatibles avec le modele.")

        print("TFLite model loaded successfully.")
        print("Scaler loaded successfully.")
        print("Classes loaded successfully.")

    def predict(self, mfcc):

        # Verifier la forme MFCC
        if mfcc.shape != (N_MFCC, MAX_LEN):
            raise ValueError(
                f"Invalid MFCC shape: {mfcc.shape}"
            )

        # Appliquer le meme scaler que pendant l'entrainement
        mfcc_2d = mfcc.reshape(-1, N_MFCC)

        mfcc_scaled = self.scaler.transform(mfcc_2d)

        mfcc_scaled = mfcc_scaled.reshape(
            N_MFCC, MAX_LEN
        )

        # Preparer l'entree du CNN
        X_sample = mfcc_scaled[np.newaxis, ..., np.newaxis]
        X_sample = X_sample.astype(np.float32)

        # Envoyer les donnees au modele
        self.interpreter.set_tensor(
            self.input_details[0]["index"],
            X_sample
        )

        # Executer la prediction
        self.interpreter.invoke()

        # Recuperer les probabilites
        probabilities = self.interpreter.get_tensor(
            self.output_details[0]["index"]
        )[0]

        predicted_index = int(np.argmax(probabilities))
        confidence = float(probabilities[predicted_index])

        command = self.class_names[str(predicted_index)]

        print("\n--- DEBUG PREDICTION ---")
        print("Predicted index:", predicted_index)
        print("Predicted class:", command)
        print("Confidence:", round(confidence * 100, 2), "%")

        print("\nProbabilities:")

        for i, probability in enumerate(probabilities):
            print(
                self.class_names[str(i)],
                ":", round(float(probability) * 100, 2), "%"
            )

        # Refuser les predictions peu fiables
        if confidence < CONFIDENCE_THRESHOLD:
            return None, confidence

        return command, confidence
