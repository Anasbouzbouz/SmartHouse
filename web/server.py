import time
BENCH_START = time.perf_counter()
from benchmarks.monitor import Monitor, register as register_monitor

from flask import Flask, render_template, request, jsonify
from flask_sock import Sock
from database.logger import Journal, register

from pathlib import Path
from threading import Lock, Event, Thread
from config import (
    ASSISTANT_NAME,
    AUDIO_COOLDOWN,
    LCD_ENABLED,
    WAKE_WORD_ENABLED
)
import os
import atexit
import json
import numpy as np


from control.state_manager import StateManager, AssistantState
from control.command_manager import CommandManager
from control.security_manager import SecurityManager

from hardware.actuators import ActuatorManager
from hardware.sensors import SensorManager

from audio.speaker import Speaker
from audio.stream_processor import StreamProcessor
from ai.wakeword_predictor import WakeWordPredictor, WakeWordStream


# ==========================================
# INITIALISATION
# ==========================================

app = Flask(__name__)
sock = Sock(app)

BASE_DIR = Path(__file__).resolve().parent
CERT_DIR = BASE_DIR / "certs"

# Wav2Vec2 pour les commandes. Le réveil DS-CNN + Ridge reste indépendant.
import torch
from ai.wav2vec_predictor import Wav2VecPredictor

if os.environ.get("ALUMO_MODEL", "wav2vec2").strip().lower() != "wav2vec2":
    raise ValueError("Utiliser ALUMO_MODEL=wav2vec2")
torch.set_num_threads(2)
predictor = Wav2VecPredictor()
print("ALUMO command model: wav2vec2", flush=True)


def predict_command_audio(audio):
    return predictor.predict(audio)


wake_enabled = WAKE_WORD_ENABLED and os.environ.get("ALUMO_WAKE_WORD", "1") != "0"
wake_model = WakeWordPredictor() if wake_enabled else None
state_manager = StateManager()

actuators = ActuatorManager()
sensors = SensorManager()
speaker = Speaker()
journal = Journal()
atexit.register(journal.close)
register(app, journal)
sensors.report_error = journal.error

def record_command(command, source, response):
    if isinstance(response, dict):
        value = response.get("value")
        result = "Indisponible" if value is None else str(value) + (" °C" if response.get("type") == "temperature" else " %")
    else:
        result = response or "Échec"
    journal.add("commands", command or "Non reconnue", source, result)
    if command in ("active_la_securite", "desactive_la_securite"):
        journal.add("security_events", command, source, result)

def measured_detection(model):
    detect = model.detect
    def traced(segment):
        before = time.perf_counter()
        score = detect(segment)
        elapsed = (time.perf_counter() - before) * 1000
        monitor.add("wake", elapsed, "vocal", "accepted" if score is not None else "rejected", score)
        journal.add("ai_metrics", "Détection ALUMO", "DS-CNN + Ridge" if model.profile is not None else "DS-CNN",
                    "Accepté" if score is not None else "Rejeté", confidence=score, ms=elapsed)
        return score
    return traced

if wake_model is not None:
    wake_model.detect = measured_detection(wake_model)


# Initialisation du LCD
display = None

if LCD_ENABLED:

    try:

        from hardware.display import DisplayManager

        display = DisplayManager(state_manager)

        display.start()

        print("ALUMO LCD started.")

    except Exception as error:

        print("LCD initialization error:", error)
        journal.error("Écran", error)

        display = None

prediction_lock = Lock()
session_lock = Lock()
interaction_lock = Lock()

intrusion_pending = Event()
manual_busy = Event()
audio_epoch = 0
mic_ready = False


# ==========================================
# SECURITE
# ==========================================

shutdown_alerts = Event()


def on_intrusion():
    journal.add("security_events", "Intrusion", "ultrasons", "Alarme", d=security.get_status()["distance"])

    intrusion_pending.set()


security = SecurityManager(
    sensors,
    actuators,
    on_intrusion=on_intrusion
)

command_manager = CommandManager(
    actuators,
    sensors,
    security
)


# ==========================================
# LIBERATION DES RESSOURCES
# ==========================================

monitor = Monitor(state_manager.get_state, lambda: security.get_status()["enabled"],
                  lambda: mic_ready)
register_monitor(app, monitor)


def cleanup():
    monitor.close()

    shutdown_alerts.set()
    journal.close()
    intrusion_pending.set()

    if display is not None:
        display.close()

    security.close()
    sensors.close()
    actuators.close()

atexit.register(cleanup)
sensors.start_polling()
journal.start(sensors)


# ==========================================
# ETAT GLOBAL
# ==========================================

def device_status():

    status = actuators.get_status()
    security_status = security.get_status()

    return {
        "light": status["light"],
        "door": status["door_open"],
        "ac": status["fan"],
        "buzzer": status["buzzer"],
        "security": security_status["enabled"],
        "security_available": security_status["available"],
        "intrusion": security_status["intrusion"],
        "alarm_silenced": security_status["alarm_silenced"]
    }


def send_state(ws, state, message=None, resume_audio=False):
    data = {"type": "state", "state": state}
    if message is not None:
        data["message"] = message
    if resume_audio:
        data["resume_audio"] = True
    ws.send(json.dumps(data))


# ==========================================
# REPONSE VOCALE
# ==========================================

def speak_response(ws, processor, response, resume_audio=False):

    try:

        if isinstance(response, (str, dict)):

            if state_manager.set_state(
                AssistantState.TALKING
            ):

                send_state(ws, "talking")

                processor.reset()

                if not monitor.call("speech", "vocal", speaker.speak, response):
                    journal.add("errors", "Lecture audio", "vocal", "Indisponible")

                time.sleep(AUDIO_COOLDOWN)

    finally:

        processor.reset()

        if state_manager.set_state(
            AssistantState.WAITING
        ):

            send_state(ws, "waiting", resume_audio=resume_audio)


def announce_intrusions():
    global audio_epoch
    while True:
        intrusion_pending.wait()
        with interaction_lock:
            if shutdown_alerts.is_set():
                return
            if not intrusion_pending.is_set():
                continue
            intrusion_pending.clear()
            try:
                status = security.get_status()
                if not (status["enabled"] and status["intrusion"]) or status["alarm_silenced"]:
                    continue
                previous = state_manager.get_state()
                manual_busy.set()
                audio_epoch += 1
                try:
                    # La securite reste autonome meme si la reconnaissance est arretee.
                    state_manager.set_state(AssistantState.TALKING)
                    print("[ALUMO] Lecture intrusion.mp3", flush=True)
                    if monitor.call("speech", "intrusion", speaker.speak, "intrusion"):
                        print("[ALUMO] Lecture terminee", flush=True)
                        time.sleep(AUDIO_COOLDOWN)
                    else:
                        print("[ALUMO] Echec lecture intrusion.mp3", flush=True)
                finally:
                    audio_epoch += 1
                    manual_busy.clear()
                    target = (AssistantState.SLEEP if not mic_ready or previous == "sleep"
                              else AssistantState.WAITING)
                    state_manager.set_state(target)
            except Exception as error:
                print("[ALUMO] Erreur annonce intrusion:", error, flush=True)


Thread(target=announce_intrusions, name="alumo-intrusion", daemon=True).start()


def manual_response(command):
    global audio_epoch
    with interaction_lock:
        manual_busy.set()
        audio_epoch += 1
        previous = state_manager.get_state()
        try:
            response = monitor.call("execute", "manuel", command_manager.execute, command)
            record_command(command, "manuel", response)
            if command == "desactive_la_securite":
                intrusion_pending.clear()
            state_manager.set_state(AssistantState.TALKING)
            spoken = monitor.call("speech", "manuel", speaker.speak, response)
            if not spoken:
                journal.add("errors", "Lecture audio", "manuel", "Indisponible")
            time.sleep(AUDIO_COOLDOWN)
            return response, spoken
        finally:
            audio_epoch += 1
            target = (AssistantState.SLEEP if not mic_ready or previous == "sleep"
                      else AssistantState.WAITING)
            state_manager.set_state(target)
            manual_busy.clear()


@app.route("/api/measure/<name>", methods=["POST"])
def announce_measure(name):
    commands = {"temperature": "demande_temperature",
                "humidity": "demande_humidite"}
    if name not in commands:
        return jsonify(error="Unknown measurement"), 404
    try:
        response, spoken = manual_response(commands[name])
        return jsonify(response=response, spoken=spoken, **state_manager.get_status())
    except Exception as error:
        print("Measurement error:", error)
        journal.error("Mesure", error)
        return jsonify(error="Measurement error"), 500


# ==========================================
# PAGES WEB
# ==========================================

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
        "manual_busy": manual_busy.is_set(),
        **state_manager.get_status()
    }


# ==========================================
# CONTROLE DE L'IA
# ==========================================

@app.route("/api/ai/stop", methods=["POST"])
def stop_ai():

    state_manager.disable_ai()
    journal.add("events", "IA désactivée")

    return state_manager.get_status()


@app.route("/api/ai/start", methods=["POST"])
def start_ai():

    state_manager.enable_ai()
    journal.add("events", "IA activée")

    return state_manager.get_status()


# ==========================================
# API DES CAPTEURS
# ==========================================

@app.route("/api/sensors", methods=["GET"])
def get_sensors():

    return jsonify(sensors.get_status())


@app.route("/api/security", methods=["GET"])
def get_security():

    return jsonify(security.get_status())


@app.route("/api/security/silence", methods=["POST"])
def silence_security_alarm():
    try:
        status = security.silence_alarm()
        journal.add("security_events","Acquittement","manuel",
                    "Alarme silencieuse" if status["alarm_silenced"] else "Sans alarme")
        return jsonify(status)
    except Exception as error:
        print("Erreur arrêt buzzer:", error)
        journal.error("Buzzer", error)
        return jsonify(error="Impossible de couper le buzzer"), 500


# ==========================================
# API DES ACTIONNEURS
# ==========================================

@app.route("/api/devices", methods=["GET"])
def get_devices():

    return jsonify(device_status())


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

    commands = {

        "light": (
            "eteins_la_lumiere",
            "allume_la_lumiere"
        ),

        "door": (
            "ferme_la_porte",
            "ouvre_la_porte"
        ),

        "ac": (
            "eteins_la_clim",
            "allume_la_clim"
        ),

        "security": (
            "desactive_la_securite",
            "active_la_securite"
        )
    }

    if name not in commands:

        return jsonify({
            "error": "Unknown device"
        }), 404

    try:

        command = commands[name][int(enabled)]

        response, spoken = manual_response(command)

        if response == "security_unavailable":

            return jsonify({
                "error": "Security system unavailable"
            }), 503

        print("Manual command:", command)

        return jsonify(**device_status(), response=response, spoken=spoken, assistant_state=state_manager.get_state())

    except Exception as error:

        print("Hardware error:", error)
        journal.error("Actionneur", error)

        return jsonify({
            "error": "Hardware error"
        }), 500


# ==========================================
# WEBSOCKET AUDIO
# ==========================================

@sock.route("/audio")
def receive_audio(ws):

    global mic_ready
    seen_epoch = audio_epoch

    # Une seule session microphone active
    if not session_lock.acquire(blocking=False):

        ws.close()
        return

    print("Microphone connecte")
    journal.add("events", "Microphone connecté")

    processor = None
    wake_stream = None
    resume_ack_supported = False
    awaiting_resume = False

    try:

        while True:

            message = ws.receive()

            if message is None:
                break

            # Configuration audio
            if isinstance(message, str):

                config = json.loads(message)

                if config.get("type") == "manual_sleep":
                    with interaction_lock:
                        if (processor is None or awaiting_resume or manual_busy.is_set()
                                or state_manager.get_state() not in ("waiting", "listening")
                                or not state_manager.set_state(AssistantState.SLEEP)):
                            ws.send(json.dumps({"type": "wake_refused",
                                                "state": state_manager.get_state()}))
                            continue
                        processor.reset()
                        if wake_stream is not None:
                            wake_stream.reset()
                        print("Veille manuelle ALUMO", flush=True)
                        journal.add("events", "Veille manuelle")
                        send_state(ws, "sleep", "ALUMO en veille")
                    continue

                if config.get("type") == "manual_wake":
                    # Utiliser uniquement le flux micro déjà configuré.
                    with interaction_lock:
                        if (processor is None or awaiting_resume or manual_busy.is_set()
                                or state_manager.get_state() != "sleep"
                                or not state_manager.set_state(AssistantState.AWAKE)):
                            ws.send(json.dumps({"type": "wake_refused",
                                                "state": state_manager.get_state()}))
                            continue
                        print("Réveil manuel ALUMO", flush=True)
                        journal.add("events", "Réveil manuel")
                        send_state(ws, "awake")
                        processor.reset()
                        if wake_stream is not None:
                            wake_stream.reset()
                        awaiting_resume = resume_ack_supported
                        speak_response(ws, processor, "wake_up", resume_audio=resume_ack_supported)
                    continue

                if config.get("type") == "resume_audio":
                    awaiting_resume = False
                    if processor is not None:
                        processor.reset()
                    continue

                if config.get("type") == "config":

                    sample_rate = int(
                        config["sample_rate"]
                    )

                    if not 8000 <= sample_rate <= 192000:
                        break

                    processor = StreamProcessor(
                        sample_rate
                    )

                    print("Sample rate:", sample_rate)
                    mic_ready = True
                    resume_ack_supported = config.get("resume_ack") is True
                    awaiting_resume = False
                    wake_stream = (WakeWordStream(wake_model, sample_rate)
                                   if wake_model is not None else None)

                    if not manual_busy.is_set():
                        target = AssistantState.SLEEP if wake_stream is not None else AssistantState.WAITING
                        if state_manager.set_state(target):
                            send_state(ws, target.value, "Calibrage du microphone (3 s)..." if wake_stream else None)
                    state_manager.reset_activity()

                continue

            if not isinstance(message, bytes):
                continue

            if processor is None or awaiting_resume:
                continue

            if seen_epoch != audio_epoch:
                processor.reset()
                if wake_stream is not None:
                    wake_stream.reset()
                seen_epoch = audio_epoch
                continue

            if manual_busy.is_set() or not state_manager.can_listen():
                processor.reset()
                if wake_stream is not None:
                    wake_stream.reset()
                continue

            # Verifier le bloc audio
            if len(message) != 4096 * 4:
                continue

            audio = np.frombuffer(
                message,
                dtype="<f4"
            )

            if not np.isfinite(audio).all():
                continue

            # Retour en veille avant une nouvelle capture si 10 s se sont écoulées.
            if not processor.recording and state_manager.check_inactivity():
                journal.add("events", "Veille automatique")
                processor.reset()
                if wake_stream is not None:
                    wake_stream.reset()
                send_state(ws, "sleep")

            # En veille, seul le petit modèle LiteRT reçoit l'audio du téléphone.
            if wake_stream is None and state_manager.get_state() == "sleep":
                continue
            if wake_stream is not None and state_manager.get_state() == "sleep":
                with interaction_lock:
                    if (seen_epoch != audio_epoch or not state_manager.can_listen()
                            or state_manager.get_state() != "sleep"):
                        wake_stream.reset()
                        continue
                    was_calibrating = wake_stream.calibrating
                    confidence = wake_stream.process(audio)
                    if was_calibrating and not wake_stream.calibrating:
                        send_state(ws, "sleep", "Dites ALUMO pour me réveiller")
                    if confidence is not None and state_manager.set_state(AssistantState.AWAKE):
                        print(f"Wake Word ALUMO détecté : {confidence:.2%}", flush=True)
                        journal.add("events", "Réveil vocal")
                        send_state(ws, "awake")
                        processor.reset()
                        wake_stream.reset()
                        time.sleep(0.3)
                        awaiting_resume = resume_ack_supported
                        speak_response(ws, processor, "wake_up", resume_audio=resume_ack_supported)
                continue

            # Détection de parole pour le modèle de commandes.
            was_recording = processor.recording
            command_audio = processor.process(audio)
            if command_audio is not None:
                capture_end = time.perf_counter()

            # Debut de parole
            if not was_recording and processor.recording:

                if state_manager.set_state(
                    AssistantState.LISTENING
                ):

                    send_state(ws, "listening")

            # Capture sans commande valide
            if was_recording and not processor.recording:

                if command_audio is None:

                    if state_manager.set_state(
                        AssistantState.WAITING
                    ):

                        send_state(ws, "waiting")

            if command_audio is None:
                continue

            # ==================================
            # PREDICTION ET EXECUTION
            # ==================================

            with interaction_lock:

                if (seen_epoch != audio_epoch or not state_manager.can_listen()
                        or (wake_stream is not None and state_manager.get_state() == "sleep")):

                    processor.reset()
                    continue

                if not state_manager.set_state(
                    AssistantState.THINKING
                ):
                    continue

                send_state(ws, "thinking")

                start = time.perf_counter()

                with prediction_lock:

                    try:
                        command, confidence = predict_command_audio(
                            command_audio
                        )
                    except ValueError as error:
                        print("Audio rejeté:", error)
                        journal.error("Prétraitement", error)
                        command, confidence = None, 0.0

                latency = (
                    time.perf_counter() - start
                ) * 1000
                monitor.add("command", latency, "vocal", command or "rejected", confidence)
                journal.add("ai_metrics", "Commande", "Wav2Vec2 + MLP", command or "Rejetée",
                            confidence=confidence, ms=latency)

                # Verifier que l'IA n'a pas ete arretee
                if not state_manager.get_status()["ai_enabled"]:

                    processor.reset()
                    continue

                print("\n--- COMMANDE VOCALE ---")
                print("Commande:", command)
                print("Confiance:", round(
                    confidence * 100, 2
                ), "%")
                print("Latence:", round(
                    latency, 2
                ), "ms")

                response = "unknown"
                executed = False

                if command is not None:

                    try:

                        response = monitor.call("execute", "vocal", command_manager.execute, command)

                        executed = (
                            response is not None
                            and response != "unknown"
                            and response != "security_unavailable"
                        )

                        if isinstance(response, dict):

                            executed = (
                                response.get("value") is not None
                            )

                    except Exception as error:

                        print("Execution error:", error)
                        journal.error("Commande vocale", error)

                        response = None
                        executed = False

                record_command(command, "vocal", response)
                # Envoyer le resultat au telephone
                ws.send(json.dumps({

                    "type": "prediction",
                    "command": command,
                    "confidence": confidence,
                    "latency": latency,
                    "response": response,
                    "executed": executed,
                    "devices": device_status()

                }))

                # Confirmation vocale
                awaiting_resume = resume_ack_supported
                speak_response(
                    ws,
                    processor,
                    response,
                    resume_audio=resume_ack_supported
                )
                monitor.add("total", (time.perf_counter()-capture_end)*1000,
                            "vocal", command or "rejected")

    except Exception as error:

        from simple_websocket import ConnectionClosed
        if isinstance(error, ConnectionClosed):
            journal.socket_closed(error)
        else:
            journal.error("Flux audio", error)

    finally:

        if processor is not None:
            processor.reset()

        mic_ready = False
        if not manual_busy.is_set():
            state_manager.set_state(AssistantState.SLEEP)

        session_lock.release()

        print("Microphone deconnecte")
        journal.add("events", "Microphone déconnecté")


# ==========================================
# DEMARRAGE DU SERVEUR HTTPS
# ==========================================

if __name__ == "__main__":

    monitor.start(BENCH_START)
    app.run(
        host="0.0.0.0",
        port=8443,
        ssl_context=(
            str(CERT_DIR / "server.crt"),
            str(CERT_DIR / "server.key")
        ),
        debug=False,
        threaded=True
    )




