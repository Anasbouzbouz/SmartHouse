import time
import math
from datetime import datetime, timezone
import board
import adafruit_dht

from threading import RLock, Event, Thread
from gpiozero import DistanceSensor

from config import (
    DHT_PIN,
    DHT_READ_INTERVAL,
    ULTRASONIC_ENABLED,
    ULTRASONIC_TRIGGER_PIN,
    ULTRASONIC_ECHO_PIN
)


class SensorManager:

    def __init__(self):

        self.lock = RLock()
        self.stop_polling = Event()
        self.poller = None

        self.dht = None
        self.ultrasonic = None

        self.temperature = None
        self.humidity = None
        self.read_ok = False
        self.valid_at = None
        self.failures = 0
        self.report_error = None
        self.last_read = float("-inf")

        # Initialiser le DHT22
        try:

            self.dht = adafruit_dht.DHT22(
                getattr(board, f"D{DHT_PIN}"),
                use_pulseio=False
            )

            print("DHT22 initialized.")

        except Exception as error:

            print("DHT22 initialization error:", error)

        # Initialiser le capteur ultrasonique
        if ULTRASONIC_ENABLED:

            try:

                self.ultrasonic = DistanceSensor(
                    echo=ULTRASONIC_ECHO_PIN,
                    trigger=ULTRASONIC_TRIGGER_PIN,
                    max_distance=4,
                    queue_len=5,
                    partial=True
                )

                print("Ultrasonic sensor initialized.")

            except Exception as error:

                print("Ultrasonic initialization error:", error)

    def start_polling(self):
        # Même cadence pour les nouvelles lectures et les reprises après erreur.
        if self.poller or self.dht is None:
            return

        def poll():
            while not self.stop_polling.is_set():
                self.read_dht()
                with self.lock:
                    remaining = DHT_READ_INTERVAL - (time.monotonic() - self.last_read)
                self.stop_polling.wait(max(0.1, remaining))

        self.poller = Thread(target=poll, name="dht22", daemon=True)
        self.poller.start()

    # Lecture DHT22
    def read_dht(self):

        with self.lock:

            if self.dht is None:
                return

            now = time.monotonic()

            if now - self.last_read < DHT_READ_INTERVAL:
                return

            self.last_read = now
            self.read_ok = False

            try:

                temperature = self.dht.temperature
                humidity = self.dht.humidity

                if (not math.isfinite(temperature) or not math.isfinite(humidity)
                        or not -40 <= temperature <= 80 or not 0 <= humidity <= 100):
                    raise ValueError("Données DHT22 invalides")
                self.temperature, self.humidity = round(temperature, 1), round(humidity, 1)
                self.valid_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
                self.read_ok = True
                self.failures = 0
            except (RuntimeError, TypeError, ValueError, OSError) as error:
                self.failures += 1
                if self.failures == 3 and self.report_error:
                    self.report_error("DHT22 (3 échecs consécutifs)", error)

    # Temperature
    def get_temperature(self):

        with self.lock:

            self.read_dht()

            return self.temperature if self.read_ok else None

    # Humidite
    def get_humidity(self):

        with self.lock:

            self.read_dht()

            return self.humidity if self.read_ok else None

    # Distance en centimetres
    def get_distance(self):

        with self.lock:

            if self.ultrasonic is None:
                return None

            try:

                return round(
                    self.ultrasonic.distance * 100,
                    1
                )

            except Exception as error:

                print("Ultrasonic error:", error)
                if self.report_error:
                    self.report_error("Ultrasonic", error)

                return None

    # Disponibilite du capteur
    def ultrasonic_available(self):

        return self.ultrasonic is not None

    # Etat global des capteurs
    def get_status(self):

        with self.lock:

            self.read_dht()

            return {
                "temperature": self.temperature,
                "humidity": self.humidity,
                "dht_ok": self.read_ok,
                "dht_last_valid": self.valid_at,
                "dht_failures": self.failures,
                "distance": self.get_distance(),
                "ultrasonic_available":
                    self.ultrasonic_available()
            }

    def journal_snapshot(self):
        with self.lock:
            self.read_dht()
            distance = self.get_distance()
            issues = []
            if not self.read_ok:
                issues.append("DHT22 indisponible")
            if distance is None:
                issues.append("Distance indisponible")
            return dict(temperature=self.temperature if self.read_ok else None,
                        humidity=self.humidity if self.read_ok else None,
                        distance=distance, status=", ".join(issues) or "OK")

    # Liberation des ressources
    def close(self):

        self.stop_polling.set()
        if self.poller:
            self.poller.join(timeout=4)
        with self.lock:

            if self.dht is not None:

                self.dht.exit()
                self.dht = None

            if self.ultrasonic is not None:

                self.ultrasonic.close()
                self.ultrasonic = None