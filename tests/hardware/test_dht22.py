if __name__ == "__main__":
    import time
    import board
    import adafruit_dht

    # DHT22 connecte au GPIO 23
    dht = adafruit_dht.DHT22(
        board.D23,
        use_pulseio=False
    )

    try:
        while True:

            try:
                temperature = dht.temperature
                humidity = dht.humidity

                print("------------------------")
                print(f"Temperature : {temperature:.1f} °C")
                print(f"Humidite    : {humidity:.1f} %")

            except RuntimeError as error:
                print("Erreur de lecture :", error)

            time.sleep(3)

    except KeyboardInterrupt:
        print("Test termine.")

    finally:
        dht.exit()
