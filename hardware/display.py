
import spidev
import numpy as np
import math

from gpiozero import OutputDevice
from PIL import Image, ImageDraw, ImageFont
from threading import Thread, Event
from time import sleep, monotonic

from config import (
    LCD_DC,
    LCD_RST,
    LCD_BL,
    SPI_BUS,
    SPI_DEVICE
)


class DisplayManager:

    WIDTH = 480
    HEIGHT = 320

    SVG_WIDTH = 320
    SVG_HEIGHT = 180

    BACKGROUND = "#080f1c"
    BLUE = "#60a5fa"
    LIGHT_BLUE = "#93c5fd"
    GREEN = "#4ade80"
    RED = "#f87171"
    GRAY = "#64748b"

    def __init__(self, state_manager):

        self.state_manager = state_manager

        self.stop_event = Event()
        self.thread = None

        self.current_state = None
        self.state_start = monotonic()

        self.dc = OutputDevice(LCD_DC)
        self.rst = OutputDevice(LCD_RST)
        self.bl = OutputDevice(LCD_BL)

        self.spi = spidev.SpiDev()
        self.spi.open(SPI_BUS, SPI_DEVICE)
        self.spi.max_speed_hz = 16000000
        self.spi.mode = 0

        try:

            self.sleep_font = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                23
            )

        except OSError:

            self.sleep_font = ImageFont.load_default()

        self.init_lcd()

        print("ALUMO display initialized.")

    # Communication SPI

    def command(self, value):

        self.dc.off()
        self.spi.writebytes([value])

    def data(self, values):

        self.dc.on()
        self.spi.writebytes2(values)

    def init_lcd(self):

        self.rst.on()
        sleep(0.1)

        self.rst.off()
        sleep(0.1)

        self.rst.on()
        sleep(0.15)

        self.command(0x01)
        sleep(0.15)

        self.command(0x11)
        sleep(0.15)

        self.command(0x3A)
        self.data([0x55])

        # Orientation paysage
        self.command(0x36)
        self.data([0x28])

        self.command(0x21)

        self.command(0x29)
        sleep(0.1)

        self.bl.on()

    # Conversion RGB vers RGB565

    def show_image(self, image):

        pixels = np.asarray(
            image.convert("RGB"),
            dtype=np.uint16
        )

        rgb565 = (
            ((pixels[:, :, 0] & 0xF8) << 8)
            |
            ((pixels[:, :, 1] & 0xFC) << 3)
            |
            (pixels[:, :, 2] >> 3)
        )

        buffer = rgb565.astype(">u2").tobytes()

        x_end = self.WIDTH - 1
        y_end = self.HEIGHT - 1

        self.command(0x2A)

        self.data([
            0, 0,
            (x_end >> 8) & 0xFF,
            x_end & 0xFF
        ])

        self.command(0x2B)

        self.data([
            0, 0,
            (y_end >> 8) & 0xFF,
            y_end & 0xFF
        ])

        self.command(0x2C)

        self.data(buffer)

    # Couleur avec opacite

    def opacity(self, color, alpha):

        foreground = tuple(
            int(color[i:i + 2], 16)
            for i in (1, 3, 5)
        )

        background = tuple(
            int(self.BACKGROUND[i:i + 2], 16)
            for i in (1, 3, 5)
        )

        return tuple(
            int(f * alpha + b * (1 - alpha))
            for f, b in zip(foreground, background)
        )

    # Courbe de Bezier quadratique SVG

    def curve(self, draw, start, control, end,
              color, width=7):

        points = []

        for i in range(41):

            t = i / 40

            x = (
                (1 - t) ** 2 * start[0]
                + 2 * (1 - t) * t * control[0]
                + t ** 2 * end[0]
            )

            y = (
                (1 - t) ** 2 * start[1]
                + 2 * (1 - t) * t * control[1]
                + t ** 2 * end[1]
            )

            points.append((x, y))

        draw.line(
            points,
            fill=color,
            width=width,
            joint="curve"
        )

        radius = width / 2

        for x, y in (start, end):

            draw.ellipse(
                (
                    x - radius,
                    y - radius,
                    x + radius,
                    y + radius
                ),
                fill=color
            )

    # Animation cyclique

    def pulse(self, elapsed, duration):

        return (
            1 - math.cos(
                2 * math.pi * elapsed / duration
            )
        ) / 2

    # Animation des yeux : 5 secondes

    def blink_scale(self, elapsed):

        phase = (elapsed % 5) / 5

        if 0.45 <= phase <= 0.47:

            return 1 - (
                (phase - 0.45) / 0.02
            ) * 0.92

        if 0.47 < phase <= 0.49:

            return 0.08 + (
                (phase - 0.47) / 0.02
            ) * 0.92

        return 1

    # Yeux ouverts

    def draw_open_eyes(self, draw, color, elapsed):

        scale = self.blink_scale(elapsed)

        height = max(5, 70 * scale)

        y = 65 - height / 2

        for x in (65, 197):

            draw.rounded_rectangle(
                (x, y, x + 58, y + height),
                radius=min(23, height / 2),
                fill=color
            )

    # Yeux fermes

    def draw_closed_eyes(self, draw):

        self.curve(
            draw,
            (65, 70),
            (94, 95),
            (123, 70),
            self.BLUE
        )

        self.curve(
            draw,
            (197, 70),
            (226, 95),
            (255, 70),
            self.BLUE
        )

    # Yeux desactives

    def draw_disabled_eyes(self, draw):

        for x in (75, 205):

            draw.line(
                (x, 40, x + 40, 85),
                fill=self.GRAY,
                width=7
            )

            draw.line(
                (x + 40, 40, x, 85),
                fill=self.GRAY,
                width=7
            )

    # Dessiner le visage

    def draw_face(self, state):

        if state != self.current_state:

            self.current_state = state
            self.state_start = monotonic()

        elapsed = monotonic() - self.state_start

        image = Image.new(
            "RGB",
            (self.SVG_WIDTH, self.SVG_HEIGHT),
            self.BACKGROUND
        )

        draw = ImageDraw.Draw(image)

        # =========================
        # YEUX
        # =========================

        if state == "sleep":

            self.draw_closed_eyes(draw)

        elif state == "disabled":

            self.draw_disabled_eyes(draw)

        else:

            color = (
                self.GREEN
                if state == "success"
                else self.BLUE
            )

            self.draw_open_eyes(
                draw,
                color,
                elapsed
            )

        # =========================
        # SLEEP
        # =========================

        if state == "sleep":

            draw.ellipse(
                (152, 130, 168, 140),
                fill=self.BLUE
            )

            phase = self.pulse(elapsed, 2.5)

            alpha = 0.5 + 0.5 * phase

            y = 12 - 8 * phase

            draw.text(
                (265, y),
                "zZ",
                font=self.sleep_font,
                fill=self.opacity(
                    self.LIGHT_BLUE,
                    alpha
                )
            )

        # =========================
        # WAITING / AWAKE / SUCCESS
        # =========================

        elif state in (
            "waiting",
            "awake",
            "success"
        ):

            color = (
                self.GREEN
                if state == "success"
                else self.BLUE
            )

            self.curve(
                draw,
                (130, 125),
                (160, 155),
                (190, 125),
                color
            )

        # =========================
        # LISTENING
        # =========================

        elif state == "listening":

            phase = self.pulse(elapsed, 0.7)

            alpha = 1 - 0.5 * phase

            width = round(4 + 3 * phase)

            color = self.opacity(
                self.BLUE,
                alpha
            )

            draw.ellipse(
                (151, 126, 169, 144),
                outline=color,
                width=width
            )

            self.curve(
                draw,
                (35, 45),
                (15, 70),
                (35, 95),
                color,
                width
            )

            self.curve(
                draw,
                (285, 45),
                (305, 70),
                (285, 95),
                color,
                width
            )

        # =========================
        # THINKING
        # =========================

        elif state == "thinking":

            phase = self.pulse(elapsed, 0.9)

            color = self.opacity(
                self.BLUE,
                1 - 0.7 * phase
            )

            for x in (140, 160, 180):

                draw.ellipse(
                    (x - 5, 130, x + 5, 140),
                    fill=color
                )

        # =========================
        # TALKING
        # =========================

        elif state == "talking":

            phase = self.pulse(elapsed, 0.3)

            scale = 0.25 + 1.05 * phase

            height = 18 * scale

            draw.ellipse(
                (
                    137,
                    135 - height,
                    183,
                    135 + height
                ),
                fill=self.BLUE
            )

        # =========================
        # ERROR
        # =========================

        elif state == "error":

            self.curve(
                draw,
                (135, 145),
                (160, 120),
                (185, 145),
                self.RED
            )

        # =========================
        # DISABLED
        # =========================

        elif state == "disabled":

            draw.line(
                (140, 135, 180, 135),
                fill=self.GRAY,
                width=7
            )

        # =========================
        # ADAPTATION AU LCD
        # =========================

        scale = min(
            self.WIDTH / self.SVG_WIDTH,
            self.HEIGHT / self.SVG_HEIGHT
        )

        width = round(self.SVG_WIDTH * scale)
        height = round(self.SVG_HEIGHT * scale)

        image = image.resize(
            (width, height),
            Image.Resampling.LANCZOS
        )

        screen = Image.new(
            "RGB",
            (self.WIDTH, self.HEIGHT),
            self.BACKGROUND
        )

        screen.paste(
            image,
            (
                (self.WIDTH - width) // 2,
                (self.HEIGHT - height) // 2
            )
        )

        return screen

    # Boucle d'animation

    def animate(self):

        while not self.stop_event.is_set():

            try:

                state = self.state_manager.get_state()

                image = self.draw_face(state)

                self.show_image(image)

            except Exception as error:

                print("LCD error:", error)

                break

            self.stop_event.wait(0.02)

    # Demarrer le thread LCD

    def start(self):

        if self.thread is not None:
            return

        self.thread = Thread(
            target=self.animate,
            daemon=True
        )

        self.thread.start()

    # Liberer les ressources

    def close(self):

        self.stop_event.set()

        if self.thread is not None:

            self.thread.join()

        self.bl.off()

        self.spi.close()

        self.dc.close()
        self.rst.close()
        self.bl.close()

        print("ALUMO display closed.")
