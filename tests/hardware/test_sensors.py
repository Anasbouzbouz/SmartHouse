if __name__ == "__main__":
    from hardware.sensors import SensorManager
    from time import sleep

    sensors = SensorManager()

    try:

        while True:

            status = sensors.get_status()

            print("----------------------------")

            print(
                "Temperature:",
                status["temperature"],
                "C"
            )

            print(
                "Humidite:",
                status["humidity"],
                "%"
            )

            print(
                "Distance:",
                status["distance"],
                "cm"
            )

            sleep(3)

    except KeyboardInterrupt:

        print("Test termine.")

    finally:

        sensors.close()
