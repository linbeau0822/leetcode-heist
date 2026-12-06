"""Builds the game's pixel web fonts from GNU Unifont (8x16 bitmap glyphs).

Glyphs are rasterized at their native 16px size and rebuilt as square-pixel outlines, so the
font stays perfectly crisp at 16px, 32px, 48px... A bold face is made with the classic
"smear one pixel right" trick. Output: web/fonts/heist-pixel.woff and heist-pixel-bold.woff.

    python3 tools/build_fonts.py [path/to/unifont.otf]
"""
import os
import shutil
import sys

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from PIL import Image, ImageDraw, ImageFont

SRC = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/fonts/opentype/unifont/unifont.otf"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "fonts")
PX = 64                      # font units per pixel; 16px em -> 1024 units
ASC, DESC = 14, 2            # Unifont: 14px above baseline, 2 below
EXTRA = "◀●↷↶✓✗★☆↻→←↑↓·…—–•▶■×▲▼♥°±≤≥≠‘’“”é"
CHARS = [chr(c) for c in range(0x20, 0x7F)] + list(EXTRA)


def raster(font, ch):
    w = int(round(font.getlength(ch))) or 8
    im = Image.new("L", (w + 2, 16), 0)
    ImageDraw.Draw(im).text((0, ASC), ch, font=font, fill=255, anchor="ls")
    rows = [[im.getpixel((x, y)) > 127 for x in range(w + 2)] for y in range(16)]
    return w, rows


def embolden(rows):
    return [[px or (x > 0 and row[x - 1]) for x, px in enumerate(row)] for row in rows]


def glyph_from(rows):
    pen = TTGlyphPen(None)
    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            if not row[x]:
                x += 1
                continue
            x0 = x
            while x < len(row) and row[x]:
                x += 1
            top, bot = (ASC - y) * PX, (ASC - y - 1) * PX
            pen.moveTo((x0 * PX, bot)); pen.lineTo((x0 * PX, top)); pen.lineTo((x * PX, top)); pen.lineTo((x * PX, bot))
            pen.closePath()
    return pen.glyph()


def build(bold):
    font = ImageFont.truetype(SRC, 16)
    names, cmap, glyphs, metrics = [".notdef"], {}, {}, {".notdef": (8 * PX, 0)}
    glyphs[".notdef"] = glyph_from([[0 < x < 7 and (y in (2, 13) or x in (1, 6)) and 1 < y < 14 for x in range(8)] for y in range(16)])
    for ch in CHARS:
        w, rows = raster(font, ch)
        if bold:
            rows = embolden(rows)
        name = "uni%04X" % ord(ch)
        names.append(name)
        cmap[ord(ch)] = name
        glyphs[name] = glyph_from(rows)
        metrics[name] = (w * PX, 0)
    family = "Heist Pixel"
    style = "Bold" if bold else "Regular"
    fb = FontBuilder(16 * PX, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASC * PX, descent=-DESC * PX)
    fb.setupNameTable({"familyName": family, "styleName": style,
                       "copyright": "Glyphs from GNU Unifont (GPL-2.0-or-later with font embedding exception)"})
    fb.setupOS2(sTypoAscender=ASC * PX, sTypoDescender=-DESC * PX, sTypoLineGap=0, usWinAscent=ASC * PX,
                usWinDescent=DESC * PX, usWeightClass=700 if bold else 400, fsSelection=0x20 if bold else 0x40)
    fb.setupPost()
    if bold:
        fb.updateHead(macStyle=1)
    fb.font.flavor = "woff"
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "heist-pixel%s.woff" % ("-bold" if bold else ""))
    fb.save(path)
    print("wrote", path, os.path.getsize(path), "bytes")


if __name__ == "__main__":
    build(False)
    build(True)
    lic = "/usr/share/doc/fonts-unifont/copyright"
    if os.path.exists(lic):
        shutil.copy(lic, os.path.join(OUT, "UNIFONT-COPYRIGHT.txt"))
