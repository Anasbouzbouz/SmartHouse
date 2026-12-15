
from pathlib import Path
from threading import Lock
from tempfile import TemporaryDirectory

import subprocess
import sys
import math


class Speaker:

    def __init__(self):

        base_dir = Path(__file__).resolve().parent

        self.audio_dir = base_dir / "responses"

        self.voice_model = (
            base_dir / "voices" / "fr_FR-tom-medium.onnx"
        )

        self.lock = Lock()

    # Lecture des fichiers MP3
    def play_audio(self, response):

        audio_file = self.audio_dir / f"{response}.mp3"

        if not audio_file.is_file():

            print("Audio introuvable:", audio_file)
            return False

        subprocess.run(
            [
                "ffplay",
                "-nodisp",
                "-autoexit",
                "-loglevel", "error",
                str(audio_file)
            ],
            check=True,
            timeout=30
        )

        return True

    # Reponses dynamiques
    def speak_dynamic(self, response):

        measurement = response.get("type")
        value = response.get("value")

        if (
            not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):

            return self.play_audio(
                "sensor_unavailable"
            )

        value = f"{value:.1f}".replace(".", ",")

        if measurement == "temperature":

            text = (
                f"La température ambiante est de "
                f"{value} degrés Celsius."
            )

        elif measurement == "humidity":

            text = (
                f"Le taux d'humidité est de "
                f"{value} pour cent."
            )

        else:

            return False

        if not self.voice_model.is_file():

            print("Modele TTS introuvable.")
            return False

        with TemporaryDirectory() as directory:

            original = Path(directory) / "voice.wav"
            modified = Path(directory) / "alumo.wav"

            subprocess.run(
                [
                    sys.executable,
                    "-m", "piper",
                    "--model",
                    str(self.voice_model),
                    "--output_file",
                    str(original)
                ],
                input=text,
                text=True,
                encoding="utf-8",
                check=True,
                timeout=30
            )

            subprocess.run(
                [
                    "sox",
                    str(original),
                    str(modified),
                    "gain", "-3",
                    "pitch", "-100",
                    "tempo", "0.95"
                ],
                check=True,
                timeout=15
            )

            subprocess.run(
                ["pw-play", str(modified)],
                check=True,
                timeout=30
            )

        return True

    # Gestion globale des reponses
    def speak(self, response):

        with self.lock:

            try:

                print("ALUMO response:", response)

                if isinstance(response, str):

                    return self.play_audio(response)

                if isinstance(response, dict):

                    return self.speak_dynamic(response)

                return False

            except (
                OSError,
                subprocess.SubprocessError
            ) as error:

                print("Erreur audio:", error)

                return False
