if __name__ == "__main__":
    from gpiozero import OutputDevice
    from time import sleep

    # Ventilateur sur GPIO 17
    fan = OutputDevice(17, initial_value=False)

    try:
        for i in range(3):

            print("Ventilateur active")
            fan.on()
            sleep(3)

            print("Ventilateur desactive")
            fan.off()
            sleep(3)

    finally:
        fan.off()
        fan.close()
