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
                return False

            self.enabled = True

            print("Security enabled.")

            return True

    # Desactiver la securite
    def disable(self):

        with self.lock:

            self.enabled = False
            self.intrusion = False

            self.actuators.buzzer_off()

            print("Security disabled.")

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

                                if distance <= SECURITY_DISTANCE_CM:

                                    if not self.intrusion:

                                        self.intrusion = True

                                        self.actuators.buzzer_on()

                                        print(
                                            "Intrusion detected:",
                                            distance,
                                            "cm"
                                        )

                                        notify = True

                                elif distance > SECURITY_DISTANCE_CM + 5:

                                    if self.intrusion:

                                        self.intrusion = False

                                        self.actuators.buzzer_off()

                # Notification en dehors du verrou
                if notify and self.on_intrusion is not None:
                    self.on_intrusion()

            except Exception as error:

                print("Security error:", error)

            self.stop_event.wait(0.2)

    # Recuperer l'etat de la securite
    def get_status(self):

        with self.lock:

            return {
                "enabled": self.enabled,
                "intrusion": self.intrusion,
                "distance": self.distance,
                "available":
                    self.sensors.ultrasonic_available()
            }

    # Liberation des ressources
    def close(self):

        self.stop_event.set()

        self.thread.join(timeout=3)

        self.disable()