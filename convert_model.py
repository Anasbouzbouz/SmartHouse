import tensorflow as tf
from pathlib import Path

# Rechercher les modeles dans le projet
files = list(Path(".").rglob("*.keras"))

if not files:
    raise FileNotFoundError("Aucun fichier .keras trouve.")

# Afficher les modeles disponibles
for i, file in enumerate(files, start=1):
    print(f"{i}. {file}")

# Choisir le modele
choice = int(input("Choisir le numero du modele : "))

if not 1 <= choice <= len(files):
    raise ValueError("Choix invalide.")

model_path = files[choice - 1]

# Charger le modele
model = tf.keras.models.load_model(
    model_path,
    compile=False
)

# Convertir vers LiteRT
converter = tf.lite.TFLiteConverter.from_keras_model(model)

converter.optimizations = [tf.lite.Optimize.DEFAULT]

tflite_model = converter.convert()

# Sauvegarder
output_path = model_path.with_suffix(".tflite")
output_path.write_bytes(tflite_model)

print("\nConversion reussie !")
print("Fichier :", output_path)