
from flask import Flask, render_template, request, jsonify
from flask_sock import Sock

from pathlib import Path
from threading import Lock
from control.state_manager import StateManager, AssistantState
from config import ASSISTANT_NAME
from hardware.actuators import ActuatorManager
import atexit
import json
import numpy as np
import time

from audio.stream_processor import StreamProcessor
from audio.preprocessing import extract_mfcc
from ai.predictor import VoicePredictor


app = Flask(__name__)
sock = Sock(app)

BASE_DIR = Path(__file__).resolve().parent
CERT_DIR = BASE_DIR / "certs"

# Charger le CNN une seule fois
predictor = VoicePredictor()

state_manager = StateManager()
# Initialiser les composants materiels
actuators = ActuatorManager()

# Liberer les GPIO lors de l'arret normal
atexit.register(actuators.close)

# Proteger le CNN contre les acces simultanes
prediction_lock = Lock()


@app.route("/")
def home():
    return render_template("mobile.html")

@app.route("/assistant")
def assistant():
    return render_template("assistant.html")

@app.route("/status")
def status():
    return {
        "assistant": ASSISTANT_NAME,
        "status": "connected",
        **state_manager.get_status()
    }
@app.route("/api/ai/stop", methods=["POST"])
def stop_ai():

    state_manager.disable_ai()

    return state_manager.get_status()


@app.route("/api/ai/start", methods=["POST"])
def start_ai():

    state_manager.enable_ai()

    return state_manager.get_status()


# Recuperer l'etat des equipements
@app.route("/api/devices", methods=["GET"])
def get_devices():

    status = actuators.get_status()

    return jsonify({
        "light": status["light"],
        "door": status["door_open"],
        "ac": status["fan"],
        "security": False
    })


# Commander un equipement
@app.route("/api/device/<name>", methods=["POST"])
def control_device(name):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid JSON"
        }), 400

    enabled = data.get("enabled")

    if not isinstance(enabled, bool):
        return jsonify({
            "error": "Invalid state"
        }), 400

    try:

        if name == "light":

            if enabled:
                actuators.light_on()
            else:
                actuators.light_off()

        elif name == "door":

            if enabled:
                actuators.open_door()
            else:
                actuators.close_door()

        elif name == "ac":

            if enabled:
                actuators.fan_on()
            else:
                actuators.fan_off()

        elif name == "security":

            return jsonify({
                "error": "Security system unavailable"
            }), 503

        else:

            return jsonify({
                "error": "Unknown device"
            }), 404

        print("Manual command:", name, enabled)

        return get_devices()

    except Exception as error:

        print("Hardware error:", error)

        return jsonify({
            "error": "Hardware error"
        }), 500

@sock.route("/audio")
def receive_audio(ws):

    print("Microphone connecte")

    processor = None

    try:

        while True:

            message = ws.receive()

            if message is None:
                break

            # Configuration audio du telephone
            if isinstance(message, str):

                config = json.loads(message)

                if config.get("type") == "config":

                    sample_rate = int(config["sample_rate"])

                    if not 8000 <= sample_rate <= 192000:
                        break

                    processor = StreamProcessor(sample_rate)

                    print("Sample rate :", sample_rate)
                    state_manager.set_state(AssistantState.WAITING)
                    state_manager.reset_activity()

                continue

            # Reception des blocs audio
            if isinstance(message, bytes):

                if processor is None:
                    continue

                # Bloquer l'audio si AmiNas ne peut pas ecouter
                if not state_manager.can_listen():

                    processor.reset()

                    continue

                if len(message) != 4096 * 4:
                    continue

                audio = np.frombuffer(
                    message,
                    dtype="<f4"
                )

                if not np.isfinite(audio).all():
                    continue

                # Detecter un segment de parole
# Detecter un segment de parole
                was_recording = processor.recording

                command_audio = processor.process(audio)

                # Verifier les 10 secondes d'inactivite
                if not processor.recording and command_audio is None:

                    if state_manager.check_inactivity():

                        ws.send(json.dumps({
                            "type": "state",
                            "state": "sleep"
                        }))

                # Debut de parole
# Debut de parole
                if not was_recording and processor.recording:

                    state_manager.set_state(AssistantState.LISTENING)

                    ws.send(json.dumps({
                        "type": "state",
                        "state": "listening"
                    }))

                # Fin de capture sans commande valide
                if was_recording and not processor.recording:
                    if command_audio is None:
                        state_manager.set_state(AssistantState.WAITING)
                        
                        ws.send(json.dumps({
                            "type": "state",
                            "state": "waiting"
                        }))

                if command_audio is not None:

                    ws.send(json.dumps({
                        "type": "state",
                        "state": "thinking"
                    }))

                    start = time.perf_counter()

                    # Extraire les MFCC
                    mfcc = extract_mfcc(command_audio)

                    with prediction_lock:

                        # Verifier avant de lancer la prediction
                        if not state_manager.can_listen():
                            processor.reset()
                            continue

                        command, confidence = predictor.predict(mfcc)

                    # Ignorer le resultat si l'IA a ete arretee
                    if not state_manager.can_listen():
                        processor.reset()
                        continue

                    latency = (
                        time.perf_counter() - start
                    ) * 1000

                    print("\n--- COMMANDE VOCALE ---")
                    print("Commande :", command)
                    print("Confiance :", round(
                        confidence * 100, 2
                    ), "%")
                    print("Latence :", round(
                        latency, 2
                    ), "ms")

                    # Envoyer le resultat au telephone
                    ws.send(json.dumps({
                        "type": "prediction",
                        "command": command,
                        "confidence": confidence,
                        "latency": latency
                    }))
                    state_manager.set_state(AssistantState.WAITING)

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
