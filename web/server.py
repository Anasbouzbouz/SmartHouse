
from flask import Flask, render_template
from flask_sock import Sock
from pathlib import Path

import json
import numpy as np
import soundfile as sf

from audio.stream_processor import StreamProcessor


app = Flask(__name__)
sock = Sock(app)

BASE_DIR = Path(__file__).resolve().parent
CERT_DIR = BASE_DIR / "certs"

RECORD_DIR = BASE_DIR.parent / "audio" / "recordings"
RECORD_DIR.mkdir(parents=True, exist_ok=True)


@app.route("/")
def home():
    return render_template("mobile.html")


@app.route("/status")
def status():
    return {
        "assistant": "AmiNas",
        "status": "connected"
    }


@sock.route("/audio")
def receive_audio(ws):

    print("Microphone connecte")

    processor = None

    try:

        while True:

            message = ws.receive()

            if message is None:
                break

            # Recevoir la configuration audio
            if isinstance(message, str):

                config = json.loads(message)

                if config.get("type") == "config":

                    sample_rate = int(config["sample_rate"])

                    if not 8000 <= sample_rate <= 192000:
                        break

                    processor = StreamProcessor(sample_rate)

                    print("Sample rate :", sample_rate)

                continue

            # Recevoir les blocs audio
            if isinstance(message, bytes):

                if processor is None:
                    continue

                if len(message) != 4096 * 4:
                    continue

                audio = np.frombuffer(
                    message,
                    dtype="<f4"
                )

                if not np.isfinite(audio).all():
                    continue

                # Detecter automatiquement une commande
                command_audio = processor.process(audio)

                if command_audio is not None:

                    path = RECORD_DIR / "last_command.wav"

                    sf.write(
                        path,
                        command_audio,
                        16000
                    )

                    print("\n--- AUDIO DETECTE ---")
                    print("Sample rate : 16000 Hz")
                    print("Samples :", len(command_audio))
                    print("Duree :", round(
                        len(command_audio) / 16000, 2
                    ), "s")
                    print("Fichier :", path)

    except Exception as error:

        print("Connexion terminee :", error)

    finally:

        print("Microphone deconnecte")


if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=8443,
        ssl_context=(
            str(CERT_DIR / "server.crt"),
            str(CERT_DIR / "server.key")
        ),
        debug=False
    )
