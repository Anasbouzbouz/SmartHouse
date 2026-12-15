
from threading import Thread, Event, RLock
from config import SECURITY_DISTANCE_CM


class SecurityManager:

    def __init__(self, sensors, actuators, on_intrusion=None):

        self.sensors = sensors
        self.actuators = actuators
        self.on_intrusion = on_intrusion

        self.lock = RLock()
        self.stop_event = Event()

        self.enabled = False
        self.intrusion = False
        self.distance = None

        self.thread = Thread(
            target=self.monitor,
            daemon=True
        )

        self.thread.start()

        print("Security manager initialized.")

    # Activer la securite
    def enable(self):

        with self.lock:

            if not self.sensors.ultrasonic_available():
                print("Ultrasonic sensor unavailable.")
                return False

            if self.enabled:
                return True

            self.enabled = True
            self.intrusion = False

            self.actuators.buzzer_off()

            print("Security enabled.")

            return True

    # Desactiver la securite
    def disable(self):

        with self.lock:

            self.enabled = False
            self.intrusion = False

            self.actuators.buzzer_off()

            print("Security disabled.")
            print("Buzzer OFF")

            return True

    # Surveillance automatique
    def monitor(self):

        while not self.stop_event.is_set():

            notify = False

            try:

                with self.lock:
                    enabled = self.enabled

                if enabled:

                    distance = self.sensors.get_distance()

                    with self.lock:

                        if self.enabled:

                            self.distance = distance

                            if distance is not None:

                                if (
                                    0 <= distance <= SECURITY_DISTANCE_CM
                                    and not self.intrusion
                                ):

                                    self.intrusion = True

                                    self.actuators.buzzer_on()

                                    print(
                                        "Intrusion detected:",
                                        distance,
                                        "cm"
                                    )

                                    print("Buzzer ON")

                                    notify = True

                # Notification vocale
                if notify and self.on_intrusion is not None:

                    self.on_intrusion()

            except Exception as error:

                print("Security error:", error)

            self.stop_event.wait(0.2)

    # Etat de la securite
    def get_status(self):

        with self.lock:

            return {
                "enabled": self.enabled,
                "intrusion": self.intrusion,
                "distance": self.distance,
                "available":
                    self.sensors.ultrasonic_available()
            }

    # Arret du systeme
    def close(self):

        self.stop_event.set()

        self.thread.join(timeout=3)

        self.disable()
