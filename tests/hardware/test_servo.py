if __name__ == "__main__":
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

            value = input("Angle (0-180) ou q pour quitter : ")

            if value.lower() == "q":
                break

            try:
                angle = float(value)

                if 0 <= angle <= 180:

                    servo.angle = angle
                    print("Position :", angle)
                    sleep(1)
                    servo.detach()

                else:
                    print("Angle invalide.")

            except ValueError:
                print("Entrez un nombre.")

    finally:
        servo.detach()
        servo.close()
