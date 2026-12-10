
import librosa

from audio.preprocessing import extract_mfcc
from ai.predictor import VoicePredictor

# 1. Charger un fichier audio
audio, sr = librosa.load(
    r"C:\Users\Venom\Desktop\Master S1\Systeme embarque\Projet\DATA\wav\TEST\test1.wav",
    sr=16000,
    mono=True
)

# 2. Extraire les MFCC
mfcc = extract_mfcc(audio)

print("MFCC shape :", mfcc.shape)

# 3. Charger le CNN et prédire
predictor = VoicePredictor()
command, confidence = predictor.predict(mfcc)

# 4. Afficher le résultat
print("\nRésultat de la reconnaissance :")

if command is None:
    print("Commande non reconnue.")
else:
    print("Commande :", command)

print(f"Confiance : {confidence * 100:.2f}%")
