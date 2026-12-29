if __name__ == "__main__":
    from gpiozero import Buzzer
    from time import sleep

    # Buzzer connecte au GPIO 26
    buzzer = Buzzer(26)

    try:
        for i in range(3):

            buzzer.on()
            print("Buzzer active")
            sleep(1)

            buzzer.off()
            print("Buzzer desactive")
            sleep(2)

    finally:
        buzzer.off()
        buzzer.close()
