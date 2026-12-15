
import spidev
from gpiozero import OutputDevice
from time import sleep

# Configuration GPIO
DC = OutputDevice(22, initial_value=False)
RST = OutputDevice(27, initial_value=True)
BL = OutputDevice(18, initial_value=True)

# Resolution LCD
WIDTH = 320
HEIGHT = 480

# Configuration SPI
spi = spidev.SpiDev()
spi.open(0, 0)
spi.max_speed_hz = 4000000
spi.mode = 0
spi.bits_per_word = 8


def command(value):
    DC.off()
    spi.writebytes([value])


def data(values):
    DC.on()
    spi.writebytes2(values)


def init_lcd():

    print("Reset materiel...")

    RST.on()
    sleep(0.2)

    RST.off()
    sleep(0.2)

    RST.on()
    sleep(0.3)

    # Reset logiciel
    command(0x01)
    sleep(0.2)

    # Sortie du mode veille
    command(0x11)
    sleep(0.3)

    # Format RGB565
    command(0x3A)
    data([0x55])

    # Orientation
    command(0x36)
    data([0x48])

    # Inversion des couleurs
    command(0x21)

    # Mode normal
    command(0x13)
    sleep(0.1)

    # Activer affichage
    command(0x29)
    sleep(0.2)

    # Activer retroeclairage
    BL.on()

    print("LCD initialise.")


def fill_screen(color):

    x_end = WIDTH - 1
    y_end = HEIGHT - 1

    # Zone horizontale
    command(0x2A)

    data([
        0, 0,
        (x_end >> 8) & 0xFF,
        x_end & 0xFF
    ])

    # Zone verticale
    command(0x2B)

    data([
        0, 0,
        (y_end >> 8) & 0xFF,
        y_end & 0xFF
    ])

    # Ecriture dans la memoire LCD
    command(0x2C)

    high = (color >> 8) & 0xFF
    low = color & 0xFF

    pixels = bytes([high, low]) * (WIDTH * HEIGHT)

    DC.on()

    # Transmission par blocs
    for i in range(0, len(pixels), 4096):
        spi.writebytes2(pixels[i:i + 4096])


try:

    print("Initialisation LCD...")

    init_lcd()

    colors = [
        ("Rouge", 0xF800),
        ("Vert", 0x07E0),
        ("Bleu", 0x001F),
        ("Blanc", 0xFFFF)
    ]

    for name, color in colors:

        print(name)

        fill_screen(color)

        BL.on()

        sleep(3)

    print("Test termine.")
    print("LCD maintenu allume.")
    print("Ctrl+C pour quitter.")

    while True:
        sleep(1)

except KeyboardInterrupt:

    print("\nArret du test.")

except Exception as error:

    print("Erreur LCD :", error)
    raise

finally:

    BL.off()

    spi.close()

    DC.close()
    RST.close()
    BL.close()

    print("Ressources liberees.")
