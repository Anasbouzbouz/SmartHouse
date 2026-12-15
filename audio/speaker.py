
from pathlib import Path
from threading import Lock
from tempfile import TemporaryDirectory

import subprocess
import sys
import math


class Speaker:

    def __init__(self):

        self.voice_model = (
            Path(__file__).resolve().parent
            / "voices"
            / "fr_FR-tom-medium.onnx"
        )

        self.lock = Lock()

        self.responses = {

            "startup":
                "Initialisation terminée. Alumo à votre service.",

            "wake_up":
                "Je vous écoute, monsieur.",

            "sleep":
                "Passage en mode veille.",

            "open_door":
                "Ouverture de la porte effectuée.",

            "close_door":
                "La porte est désormais fermée.",

            "light_on":
                "Éclairage activé, monsieur.",

            "light_off":
                "Éclairage désactivé.",

            "fan_on":
                "Système de ventilation activé.",

            "fan_off":
                "Système de ventilation arrêté.",

            "security_on":
                "Protocole de sécurité activé.",

            "security_off":
                "Protocole de sécurité désactivé.",

            "intrusion":
                "Attention, monsieur. Une présence a été détectée.",

            "security_unavailable":
                "Le système de sécurité est actuellement indisponible.",

            "unknown":
                "Pourriez-vous répéter, monsieur ?",


            "door_already_open":
                "La porte est déjà ouverte.",

            "door_already_closed":
                "La porte est déjà fermée.",

            "light_already_on":
                "L'éclairage est déjà activé.",

            "light_already_off":
                "L'éclairage est déjà désactivé.",

            "fan_already_on":
                "La ventilation est déjà opérationnelle.",

            "fan_already_off":
                "La ventilation est déjà arrêtée.",

            "shutdown":
                "À bientôt, monsieur."
        }

    # Transformer une reponse en texte
    def get_text(self, response):

        if isinstance(response, str):

            return self.responses.get(response)

        if isinstance(response, dict):

            value = response.get("value")
            measurement = response.get("type")

            if (
                not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):

                return (
                    "Les mesures sont actuellement "
                    "indisponibles."
                )

            value = f"{value:.1f}".replace(".", ",")

            if measurement == "temperature":

                return (
                    f"La température ambiante est de "
                    f"{value} degrés Celsius."
                )

            if measurement == "humidity":

                return (
                    f"Le taux d'humidité est de "
                    f"{value} pour cent."
                )

        return None

    # Synthese et lecture vocale
    def speak(self, response):

        text = self.get_text(response)

        if not text:
            return False

        with self.lock:

            try:

                if not self.voice_model.is_file():

                    print("Modele vocal introuvable.")
                    return False

                print("ALUMO :", text)

                with TemporaryDirectory() as directory:

                    original = Path(directory) / "voice.wav"
                    modified = Path(directory) / "alumo.wav"

                    # Generer la voix avec Piper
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

                    # Personnaliser la voix avec SoX
                    subprocess.run(
                        [
                            "sox",
                            str(original),
                            str(modified),
                            "gain", "-3",
                            "pitch", "-100",
                            "tempo", "0.95",
                            "equalizer", "180", "1q", "2"
                        ],
                        check=True,
                        timeout=15
                    )

                    # Lecture sur le haut-parleur
                    subprocess.run(
                        [
                            "pw-play",
                            str(modified)
                        ],
                        check=True,
                        timeout=30
                    )

                return True

            except (
                OSError,
                subprocess.SubprocessError
            ) as error:

                print("Erreur TTS :", error)

                return False
