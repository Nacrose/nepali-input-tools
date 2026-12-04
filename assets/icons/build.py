"""Draw the Nepali Phonetic icon and export platform resources."""
from argparse import ArgumentParser
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SIZE = 1024
HERE = Path(__file__).resolve().parent


def icon(font_path):
    scale = 2
    size = SIZE * scale
    rounding = 230 * scale
    body = (80 * scale, 66 * scale, 944 * scale, 930 * scale)

    shadow_mask = Image.new("L", (size, size))
    shadow_box = (body[0], body[1] + 21 * scale, body[2], body[3] + 21 * scale)
    ImageDraw.Draw(shadow_mask).rounded_rectangle(shadow_box, rounding, fill=110)
    shadow_mask = shadow_mask.filter(ImageFilter.GaussianBlur(21 * scale))
    icon = Image.new("RGBA", (size, size), (46, 8, 22, 0))
    icon.putalpha(shadow_mask)

    mask = Image.new("L", (size, size))
    ImageDraw.Draw(mask).rounded_rectangle(body, rounding, fill=255)
    gradient = Image.new("RGBA", (size, size))
    draw = ImageDraw.Draw(gradient)
    top = (191, 32, 67)
    bottom = (117, 14, 50)
    for y in range(body[1], body[3] + 1):
        fraction = (y - body[1]) / (body[3] - body[1])
        color = tuple(round(a + (b - a) * fraction) for a, b in zip(top, bottom))
        draw.line((0, y, size, y), fill=color)
    gradient.putalpha(mask)
    icon.alpha_composite(gradient)

    glyph = Image.new("L", (size, size))
    font = ImageFont.truetype(font_path, 600 * scale, layout_engine=ImageFont.Layout.RAQM)
    ImageDraw.Draw(glyph).text((170 * scale, 120 * scale), "ने", fill=255, font=font, language="ne")
    glyph = glyph.crop(glyph.getbbox())
    glyph.thumbnail((564 * scale, 561 * scale), Image.Resampling.LANCZOS)
    ink = Image.new("RGBA", glyph.size, (255, 246, 225, 255))
    ink.putalpha(glyph)
    center_y = 501 * scale
    icon.alpha_composite(ink, ((size - ink.width) // 2, center_y - ink.height // 2))
    return icon.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("font", help="path to a locally installed Kalimati font")
    args = parser.parse_args()
    art = icon(args.font)
    for size in (48, 128, 256, 512):
        art.resize((size, size), Image.Resampling.LANCZOS).save(HERE / f"nepali-phonetic-{size}.png")
    art.save(HERE / "nepali-phonetic.icns", format="ICNS")
    art.resize((256, 256), Image.Resampling.LANCZOS).save(
        HERE / "nepali-phonetic.ico",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )


if __name__ == "__main__":
    main()
