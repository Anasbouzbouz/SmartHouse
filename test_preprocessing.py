
import librosa
import numpy as np

from audio.preprocessing import extract_mfcc

# Charger un fichier audio de test
audio, sr = librosa.load(
    r"C:\Users\Venom\Desktop\Master S1\Systeme embarque\Projet\DATA\wav\TEST\test1.wav",
    sr=16000,
    mono=True
)

print("Sample rate :", sr)
print("Audio shape :", audio.shape)

# Extraire les MFCC
mfcc = extract_mfcc(audio)

print("MFCC shape :", mfcc.shape)
print("MFCC dtype :", mfcc.dtype)
print("Valeurs finies :", np.isfinite(mfcc).all())

# Vérification
assert mfcc.shape == (40, 301), "Dimensions MFCC incorrectes !"

print("\nPreprocessing fonctionne correctement !")
