"""Test du modèle seul, sans GPIO ni microphone."""
import argparse
import numpy as np
from ai.wakeword_predictor import WakeWordPredictor, WakeWordStream

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", nargs="?")
    args = parser.parse_args()
    model = WakeWordPredictor()
    if not args.audio:
        print("Chargement wake word OK")
        return
    import librosa
    audio, _ = librosa.load(args.audio, sr=model.sr, mono=True)
    stream = WakeWordStream(model, model.sr)
    # Calibration simulée par silence numérique pour ce test sur fichier.
    stream.process(np.zeros(3 * model.sr, dtype=np.float32))
    signal = np.concatenate((np.zeros(model.n, dtype=np.float32), audio,
                             np.zeros(model.n, dtype=np.float32)))
    for i in range(0, len(signal), 4096):
        score = stream.process(signal[i:i + 4096])
        if score is not None:
            print(f"ALUMO détecté : {score:.2%}")
            return
    print("ALUMO non détecté")

if __name__ == "__main__":
    main()
