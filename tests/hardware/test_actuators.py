if __name__ == "__main__":
    from hardware.actuators import ActuatorManager
    from time import sleep

    devices = ActuatorManager()

    try:
        print("Test lumiere")
        devices.light_on()
        sleep(2)
        devices.light_off()

        print("Test ventilateur")
        devices.fan_on()
        sleep(2)
        devices.fan_off()

        print("Test porte")
        devices.open_door()
        sleep(2)
        devices.close_door()

        print("Test buzzer")
        devices.buzzer_on()
        sleep(1)
        devices.buzzer_off()

        print(devices.get_status())

    finally:
        devices.close()
