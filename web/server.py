
from flask import Flask, render_template
from flask_sock import Sock
from pathlib import Path

import json
import numpy as np

app = Flask(__name__)
sock = Sock(app)

BASE_DIR = Path(__file__).resolve().parent
CERT_DIR = BASE_DIR / "certs"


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

    print("Microphone connecté.")

    sample_rate = None
    total_samples = 0
    received_blocks = 0

    try:

        while True:

            message = ws.receive()

            if message is None:
                break

            # Reception de la configuration
            if isinstance(message, str):

                config = json.loads(message)

                if config.get("type") == "config":

                    sample_rate = int(config["sample_rate"])

                    if not 8000 <= sample_rate <= 192000:
                        break

                    print("Sample rate :", sample_rate)

                continue

            # Reception des echantillons audio
            if isinstance(message, bytes):

                if sample_rate is None:
                    continue

                if len(message) != 4096 * 4:
                    continue

                audio = np.frombuffer(
                    message,
                    dtype="<f4"
                )

                if not np.isfinite(audio).all():
                    continue

                total_samples += len(audio)
                received_blocks += 1

                rms = np.sqrt(np.mean(audio ** 2))

                # Afficher un bloc sur dix
                if received_blocks % 10 == 0:

                    print(
                        "Bloc :", received_blocks,
                        "| Samples :", total_samples,
                        "| RMS :", round(float(rms), 4)
                    )

    except Exception as error:

        print("Connexion terminée :", error)

    finally:

        print("Microphone déconnecté.")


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
