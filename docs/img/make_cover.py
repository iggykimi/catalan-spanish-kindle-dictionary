"""Draw the cover of the Kindle book. Needs Pillow; the result is committed.

Run from anywhere:  python docs/img/make_cover.py
"""

import pathlib

from PIL import Image, ImageDraw, ImageFont

OUT = pathlib.Path(__file__).resolve().parents[2] / "pipeline" / "data" / "cover.jpg"
WIDTH, HEIGHT = 1200, 1920
PAPER, INK, GREY, ACCENT = "#fbfaf6", "#1f2328", "#59636e", "#1f8a70"


def main() -> None:
    cover = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
    draw = ImageDraw.Draw(cover)

    def line(y: int, text: str, size: int, colour: str, font: str = "georgia.ttf") -> None:
        draw.text((110, y), text, colour, ImageFont.truetype(font, size), anchor="ls")

    draw.rectangle((0, 0, WIDTH, 40), ACCENT)
    line(420, "Diccionari", 170, INK, "georgiab.ttf")
    line(600, "català", 170, INK)
    line(780, "castellà", 170, INK)
    draw.line((110, 900, 410, 900), ACCENT, 8)
    line(1090, "vaig", 78, ACCENT, "georgiab.ttf")
    line(1190, "(+ infinitivo) forma el pasado", 58, INK)
    line(1290, "forma de anar: ir, andar", 58, GREY, "georgiai.ttf")
    line(1760, "FreeDict · Softcatalà · Apertium", 46, GREY)
    line(1830, "GPL-3.0", 46, GREY)
    cover.save(OUT, quality=85, optimize=True)


if __name__ == "__main__":
    main()
