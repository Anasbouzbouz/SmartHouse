
import os
import sounddevice as sd
import soundfile as sf

SAMPLE_RATE = 16000
DURATION = 3
CHANNELS = 1

def record_audio(output_path="audio/recordings/command.wav"):

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    print("Parlez maintenant...")

    audio = sd.rec(
        int(DURATION * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype="float32"
    )

    sd.wait()

    sf.write(output_path, audio, SAMPLE_RATE)

    print(f"Enregistrement terminé : {output_path}")

    return output_path
