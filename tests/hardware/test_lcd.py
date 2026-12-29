if __name__ == "__main__":
    import spidev
    from gpiozero import OutputDevice
    from time import sleep

    # Configuration GPIO
    DC = OutputDevice(22)
    RST = OutputDevice(27)
    BL = OutputDevice(18)

    WIDTH = 320
    HEIGHT = 480

    # Configuration SPI
    spi = spidev.SpiDev()
    spi.open(0, 0)
    spi.max_speed_hz = 16000000
    spi.mode = 0


    def command(value):
        DC.off()
        spi.writebytes([value])


    def data(values):
        DC.on()
        spi.writebytes2(values)


    def init_lcd():

        # Reset materiel
        RST.on()
        sleep(0.1)
        RST.off()
        sleep(0.1)
        RST.on()
        sleep(0.15)

        # Reset logiciel
        command(0x01)
        sleep(0.15)

        # Sortie du mode veille
        command(0x11)
        sleep(0.15)

        # Format des pixels RGB565
        command(0x3A)
        data([0x55])

        # Orientation
        command(0x36)
        data([0x48])

        # Inversion des couleurs
        command(0x21)

        # Activer l'affichage
        command(0x29)
        sleep(0.1)

        # Activer le retroeclairage
        BL.on()


    def fill_screen(color):

        # Zone horizontale
        command(0x2A)
        data([0, 0, 1, 63])

        # Zone verticale
        command(0x2B)
        data([0, 0, 1, 223])

        # Ecriture dans la memoire LCD
        command(0x2C)

        high = (color >> 8) & 0xFF
        low = color & 0xFF

        pixels = bytes([high, low]) * (WIDTH * HEIGHT)

        data(pixels)


    try:
        print("Initialisation LCD...")
        init_lcd()

        print("Rouge")
        fill_screen(0xF800)
        sleep(3)

        print("Vert")
        fill_screen(0x07E0)
        sleep(3)

        print("Bleu")
        fill_screen(0x001F)
        sleep(3)

        print("Blanc")
        fill_screen(0xFFFF)
        sleep(3)

        print("Test termine.")
        input("Appuyez sur Entree pour quitter...")

    finally:
        BL.off()
        spi.close()
        DC.close()
        RST.close()
        BL.close()
