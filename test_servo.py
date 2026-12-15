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
    while True:

        print("Porte fermee : 0 degre")
        servo.angle = 90
        sleep(3)

        print("Porte ouverte : 120 degres")
        servo.angle = 180
        sleep(3)

except KeyboardInterrupt:
    print("Test termine.")

finally:
    servo.detach()
    servo.close()