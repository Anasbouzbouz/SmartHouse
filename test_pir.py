from gpiozero import MotionSensor
from time import sleep

pir = MotionSensor(27)

try:
    print("Initialisation du PIR...")
    sleep(60)

    print("Attente de stabilisation...")
    pir.wait_for_no_motion()

    print("Capteur pret.")

    while True:

        pir.wait_for_motion()
        print("Mouvement detecte !")

        pir.wait_for_no_motion()
        print("Aucun mouvement.")

except KeyboardInterrupt:
    print("Test termine.")

finally:
    pir.close()