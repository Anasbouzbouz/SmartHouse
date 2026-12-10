
import tensorflow as tf
import numpy as np

# Charger le modele Keras
model = tf.keras.models.load_model(
    "ai/models/amiNas_model.keras",
    compile=False
)

# Charger le modele TFLite
interpreter = tf.lite.Interpreter(
    model_path="ai/models/amiNas_model.tflite"
)

interpreter.allocate_tensors()

input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

# Generer une entree de test reproductible
rng = np.random.default_rng(42)
X = rng.random((1, 40, 301, 1)).astype(np.float32)

# Prediction Keras
pred_keras = model.predict(X, verbose=0)

# Prediction TFLite
interpreter.set_tensor(input_details[0]["index"], X)
interpreter.invoke()

pred_tflite = interpreter.get_tensor(
    output_details[0]["index"]
)

# Comparaison
print("Keras  :", pred_keras)
print("TFLite :", pred_tflite)

print("Classe Keras  :", np.argmax(pred_keras))
print("Classe TFLite :", np.argmax(pred_tflite))

print("Difference maximale :",
      np.max(np.abs(pred_keras - pred_tflite)))

print("Predictions equivalentes :",
      np.allclose(pred_keras, pred_tflite, atol=1e-5))
