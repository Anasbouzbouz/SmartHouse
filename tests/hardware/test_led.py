if __name__ == "__main__":
    from gpiozero import LED
    from time import sleep

    led = LED(16)

    try:
        for i in range(5):

            led.on()
            print("LED allumee")
            sleep(2)

            led.off()
            print("LED eteinte")
            sleep(2)

    finally:
        led.off()
        led.close()
