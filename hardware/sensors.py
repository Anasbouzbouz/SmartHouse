import time
import board
import adafruit_dht

from threading import RLock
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

        self.dht = None
        self.ultrasonic = None

        self.temperature = None
        self.humidity = None
        self.read_ok = False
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

                if temperature is not None:
                    self.temperature = round(temperature, 1)

                if humidity is not None:
                    self.humidity = round(humidity, 1)
                self.read_ok = temperature is not None and humidity is not None

            except (RuntimeError, TypeError) as error:

                print("DHT22 error:", error)
                if self.report_error:
                    self.report_error("DHT22", error)

    # Temperature
    def get_temperature(self):

        with self.lock:

            self.read_dht()

            return self.temperature

    # Humidite
    def get_humidity(self):

        with self.lock:

            self.read_dht()

            return self.humidity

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

        with self.lock:

            if self.dht is not None:

                self.dht.exit()
                self.dht = None

            if self.ultrasonic is not None:

                self.ultrasonic.close()
                self.ultrasonic = None