
from gpiozero import LED, OutputDevice, AngularServo
from threading import RLock
from time import sleep

from config import (
    LED_PIN,
    FAN_PIN,
    SERVO_PIN,
    BUZZER_PIN,
    DOOR_OPEN_ANGLE,
    DOOR_CLOSED_ANGLE
)


class ActuatorManager:

    def __init__(self):

        self.lock = RLock()

        self.light = LED(LED_PIN)

        self.fan = OutputDevice(
            FAN_PIN,
            initial_value=False
        )

        self.buzzer = OutputDevice(
            BUZZER_PIN,
            initial_value=False
        )

        self.servo = AngularServo(
            SERVO_PIN,
            min_angle=0,
            max_angle=180,
            min_pulse_width=0.001,
            max_pulse_width=0.002,
            initial_angle=None
        )

        self.door_open = None

        print("Alumo actuators initialized.")

    # Lumiere
    def light_on(self):
        with self.lock:
            self.light.on()

    def light_off(self):
        with self.lock:
            self.light.off()

    # Ventilateur
    def fan_on(self):
        with self.lock:
            self.fan.on()

    def fan_off(self):
        with self.lock:
            self.fan.off()

    # Porte
    def open_door(self):
        with self.lock:
            self.servo.angle = DOOR_OPEN_ANGLE
            sleep(1)
            self.servo.detach()
            self.door_open = True

    def close_door(self):
        with self.lock:
            self.servo.angle = DOOR_CLOSED_ANGLE
            sleep(1)
            self.servo.detach()
            self.door_open = False

    # Buzzer
    def buzzer_on(self):
        with self.lock:
            self.buzzer.on()

    def buzzer_off(self):
        with self.lock:
            self.buzzer.off()

    # Etat des actionneurs
    def get_status(self):
        with self.lock:
            return {
                "light": bool(self.light.value),
                "fan": bool(self.fan.value),
                "door_open": self.door_open,
                "buzzer": bool(self.buzzer.value)
            }

    # Liberation des ressources
    def close(self):
        with self.lock:
            self.light.off()
            self.fan.off()
            self.buzzer.off()
            self.servo.detach()

            self.light.close()
            self.fan.close()
            self.buzzer.close()
            self.servo.close()
