
import numpy as np
import librosa

# Paramètres identiques au notebook d'entraînement
SAMPLE_RATE = 16000
DURATION = 3
TARGET_LENGTH = SAMPLE_RATE * DURATION

N_MFCC = 40
N_FFT = 512
HOP_LENGTH = 160
TOP_DB = 25


def extract_mfcc(audio):
    """
    Transforme un signal audio en MFCC
    avec le même prétraitement que le dataset.
    """

    # Vérifier le signal
    if audio is None or len(audio) == 0:
        raise ValueError("Audio vide.")

    # Mono
    if audio.ndim > 1:
        audio = np.mean(audio, axis=1)

    # Suppression du silence
    audio_trimmed, _ = librosa.effects.trim(
        audio,
        top_db=TOP_DB
    )

    if audio_trimmed.size == 0:
        raise ValueError("Aucun signal utile détecté.")

    # Fixer la durée à 3 secondes
    if len(audio_trimmed) < TARGET_LENGTH:
        audio_final = np.pad(
            audio_trimmed,
            (0, TARGET_LENGTH - len(audio_trimmed)),
            mode="constant"
        )
    else:
        audio_final = audio_trimmed[:TARGET_LENGTH]

    # Extraction MFCC
    mfcc = librosa.feature.mfcc(
        y=audio_final,
        sr=SAMPLE_RATE,
        n_mfcc=N_MFCC,
        n_fft=N_FFT,
        hop_length=HOP_LENGTH
    ).astype(np.float32)

    # Vérifier la dimension
    if mfcc.shape != (40, 301):
        raise ValueError(
            f"Dimension MFCC incorrecte : {mfcc.shape}"
        )

    return mfcc
