from gpiozero import AngularServo
from time import sleep

servo = AngularServo(
    12,
    min_angle=0,
    max_angle=180,
    min_pulse_width=0.001,
    max_pulse_width=0.002,
    initial_angle=None
)

try:
    print("Position : 0 degres")
    servo.angle = 0
    sleep(3)

    print("Position : 90 degres")
    servo.angle = 90
    sleep(3)

    print("Position : 180 degres")
    servo.angle = 180
    sleep(3)

    print("Retour : 90 degres")
    servo.angle = 90
    sleep(3)

    print("Retour : 0 degres")
    servo.angle = 0
    sleep(3)

finally:
    servo.detach()
    servo.close()