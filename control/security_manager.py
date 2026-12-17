from threading import Thread, Event, RLock
from math import isfinite
from time import monotonic

from config import SECURITY_DISTANCE_CM

# Exiger une seconde de zone libre avant de réarmer une intrusion acquittée.
CLEAR_DELAY = 1.0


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
        self.presence = None
        self.alarm_silenced = False
        self.clear_since = None
        self.generation = 0
        self.thread = Thread(target=self.monitor, daemon=True)
        self.thread.start()
        print("Security manager initialized.")

    def reset_alert(self):
        # Appel sous self.lock.
        self.intrusion = False
        self.alarm_silenced = False
        self.clear_since = None

    def enable(self):
        with self.lock:
            if not self.sensors.ultrasonic_available():
                print("Ultrasonic sensor unavailable.")
                return False
            if self.enabled:
                return True
            self.actuators.buzzer_off()
            self.enabled = True
            self.generation += 1
            self.presence = None
            self.distance = None
            self.reset_alert()
            print("Security enabled.")
            return True

    def disable(self):
        with self.lock:
            self.actuators.buzzer_off()
            self.enabled = False
            self.generation += 1
            self.presence = None
            self.distance = None
            self.reset_alert()
            print("Security disabled. Buzzer OFF")
            return True

    def silence_alarm(self):
        """Couper uniquement le buzzer; conserver la surveillance active."""
        with self.lock:
            self.actuators.buzzer_off()
            if self.enabled and self.intrusion:
                self.alarm_silenced = True
                print("Buzzer OFF - security remains enabled.")
            return self.get_status()

    def observe_distance(self, distance, now, generation):
        with self.lock:
            if not self.enabled or generation != self.generation:
                return False
            if distance is None or not isfinite(distance) or distance < 0:
                self.distance = None
                self.presence = None
                self.clear_since = None
                return False
            self.distance = distance
            self.presence = distance <= SECURITY_DISTANCE_CM

            if self.presence:
                self.clear_since = None
                if not self.intrusion:
                    self.actuators.buzzer_on()
                    self.intrusion = True
                    self.alarm_silenced = False
                    print("Intrusion detected:", distance, "cm. Buzzer ON")
                    return True
            else:
                if self.clear_since is None:
                    self.clear_since = now
                if (self.intrusion and self.alarm_silenced
                        and now - self.clear_since >= CLEAR_DELAY):
                    self.reset_alert()
                    print("Zone libre - surveillance rearmée.")
            return False

    def monitor(self):
        while not self.stop_event.is_set():
            try:
                with self.lock:
                    enabled = self.enabled
                    generation = self.generation
                if enabled:
                    distance = self.sensors.get_distance()
                    notify = self.observe_distance(distance, monotonic(), generation)
                    if notify and self.on_intrusion is not None:
                        self.on_intrusion()
            except Exception as error:
                print("Security error:", error)
            self.stop_event.wait(0.2)

    def get_status(self):
        with self.lock:
            return {
                "enabled": self.enabled,
                "intrusion": self.intrusion,
                "distance": self.distance,
                "presence": self.presence,
                "alarm_silenced": self.alarm_silenced,
                "buzzer_active": self.enabled and self.intrusion and not self.alarm_silenced,
                "available": self.sensors.ultrasonic_available()
            }

    def close(self):
        self.stop_event.set()
        self.thread.join(timeout=3)
        self.disable()

