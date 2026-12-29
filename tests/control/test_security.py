if __name__ == "__main__":
    from hardware.sensors import SensorManager
    from hardware.actuators import ActuatorManager
    from control.security_manager import SecurityManager
    from time import sleep


    sensors = SensorManager()
    actuators = ActuatorManager()

    security = SecurityManager(sensors, actuators)

    try:

        if not security.enable():

            print("Capteur ultrasonique indisponible.")

        else:

            while True:

                print(security.get_status())

                sleep(1)

    except KeyboardInterrupt:

        print("Test termine.")

    finally:

        security.close()
        sensors.close()
        actuators.close()
