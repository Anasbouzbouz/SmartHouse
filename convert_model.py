
import tensorflow as tf
from pathlib import Path

MODEL_DIR = Path("ai/models")

# Charger le modele deja entraine
model = tf.keras.models.load_model(
    MODEL_DIR / "amiNas_model.keras",
    compile=False
)

# Verifier les dimensions du modele
print("Input :", model.input_shape)
print("Output :", model.output_shape)

assert model.output_shape[-1] == 6, "Le modele doit avoir 6 classes"

# Convertir le modele en TFLite
converter = tf.lite.TFLiteConverter.from_keras_model(model)

tflite_model = converter.convert()

# Sauvegarder le modele converti
output_path = MODEL_DIR / "amiNas_model.tflite"
output_path.write_bytes(tflite_model)

print("Conversion reussie !")
print("Modele :", output_path)
