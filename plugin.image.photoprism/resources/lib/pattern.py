# -*- coding: utf-8 -*-
"""The sharpness test picture (Troubleshooting > Show sharpness test picture): pure Python, no Pillow.

A 3840x2160 greyscale PNG that tells, by eye, whether the link from Kodi to the TV panel is 4K:
  - top row: lines and a checkerboard of 1 pixel. Sharp and distinct only if Kodi draws its interface at 3840x2160
    and the TV shows it pixel for pixel; on a 1080p interface Kodi halves the picture and they turn flat grey/moire.
  - bottom row: the same with 2 pixels. Visible on a 1080p interface too, so they are the reference.
  - a white 1-pixel frame on the outermost pixels, grey frames at 1% and 3%: what the TV crops (overscan).
Kodi's ShowPicture() shows a single picture without pan/zoom and scales it to the screen exactly (Kodi 21
CGUIWindowSlideShow: GUI_MSG_SHOW_PICTURE -> not a slideshow -> EFFECT_NO_TIMEOUT), so 3840x2160 maps 1:1.
"""
import struct
import zlib

W, H = 3840, 2160
VERSION = 1  # bump when the drawing changes: the cached file name includes it
WHITE, GREY, BLACK = 255, 128, 0

# 5x7 bitmap font: each glyph is 7 rows of 5 bits
FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110", "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111", "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110", "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001", "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001", "N": "10001 10001 11001 10101 10011 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110", "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101", "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110", "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110", "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 10101 01010", "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100", "Z": "11111 00001 00010 00100 01000 10000 11111",
    "0": "01110 10001 10011 10101 11001 10001 01110", "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00010 00100 01000 11111", "3": "11111 00010 00100 00010 00001 10001 01110",
    "4": "00010 00110 01010 10010 11111 00010 00010", "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "00110 01000 10000 11110 10001 10001 01110", "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110", "9": "01110 10001 10001 01111 00001 00010 01100",
    " ": "00000 00000 00000 00000 00000 00000 00000", "=": "00000 00000 11111 00000 11111 00000 00000",
    "%": "11000 11001 00010 00100 01000 10011 00011", "-": "00000 00000 00000 11111 00000 00000 00000",
    ".": "00000 00000 00000 00000 00000 01100 01100", ":": "00000 01100 01100 00000 01100 01100 00000",
    "/": "00001 00001 00010 00100 01000 10000 10000", "+": "00000 00100 00100 11111 00100 00100 00000",
}

# zones: (x, y, w, h, kind, period); kinds: v = vertical lines, h = horizontal lines, c = checkerboard
ZONE_W, ZONE_H = 1000, 620
COLS = (280, 1420, 2560)
ROWS = (420, 1280)
ZONES = [(x, ROWS[r], ZONE_W, ZONE_H, kind, r + 1) for r in range(2) for x, kind in zip(COLS, "vhc")]


class Canvas(object):
    def __init__(self, w=W, h=H, value=BLACK):
        self.w, self.h = w, h
        self.buf = bytearray([value]) * (w * h)

    def rect(self, x, y, w, h, value):
        x0, x1 = max(0, x), min(self.w, x + w)
        if x1 <= x0:
            return
        row = bytes([value]) * (x1 - x0)
        for yy in range(max(0, y), min(self.h, y + h)):
            o = yy * self.w
            self.buf[o + x0:o + x1] = row

    def frame(self, inset, value):
        self.rect(inset, inset, self.w - 2 * inset, 1, value)
        self.rect(inset, self.h - 1 - inset, self.w - 2 * inset, 1, value)
        self.rect(inset, inset, 1, self.h - 2 * inset, value)
        self.rect(self.w - 1 - inset, inset, 1, self.h - 2 * inset, value)

    def stripes(self, x, y, w, h, kind, p):
        """Lines/checkerboard of period 2p (p pixels on, p off), starting with white at (x, y)."""
        a = ((bytes([WHITE]) * p + bytes([BLACK]) * p) * (w // (2 * p) + 1))[:w]
        b = ((bytes([BLACK]) * p + bytes([WHITE]) * p) * (w // (2 * p) + 1))[:w]
        white, black = bytes([WHITE]) * w, bytes([BLACK]) * w
        for i in range(h):
            phase = (i // p) % 2
            if kind == "v":
                row = a
            elif kind == "h":
                row = black if phase else white
            else:
                row = b if phase else a
            o = (y + i) * self.w + x
            self.buf[o:o + w] = row

    def text(self, x, y, s, scale, value=WHITE):
        for ch in s.upper():
            rows = FONT.get(ch, FONT[" "]).split()
            for r, bits in enumerate(rows):
                for c, bit in enumerate(bits):
                    if bit == "1":
                        self.rect(x + c * scale, y + r * scale, scale, scale, value)
            x += 6 * scale

    def png(self, level=6):
        raw = b"".join(b"\x00" + bytes(self.buf[y * self.w:(y + 1) * self.w]) for y in range(self.h))

        def chunk(kind, data):
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 0, 0, 0, 0)) +
                chunk(b"IDAT", zlib.compress(raw, level)) + chunk(b"IEND", b""))


def text_width(s, scale):
    return len(s) * 6 * scale - scale


def draw():
    """The test picture as a Canvas (3840x2160, 8-bit grey)."""
    c = Canvas()
    c.frame(0, WHITE)                              # outermost pixels: must all be visible
    c.frame(round(W * 0.01) - 1, GREY)             # about 1 % of the width (same inset on all sides)
    c.frame(round(W * 0.03) - 1, GREY)             # 3 %
    c.text(round(W * 0.01) + 8, round(W * 0.01) + 8, "1%", 4, GREY)
    c.text(round(W * 0.03) + 8, round(W * 0.03) + 8, "3%", 4, GREY)
    title = "KODIPRISM SHARPNESS TEST 3840X2160"
    c.text((W - text_width(title, 10)) // 2, 180, title, 10)
    for x, y, w, h, kind, p in ZONES:
        c.stripes(x, y, w, h, kind, p)
        label = "%d PX %s" % (p, {"v": "VERTICAL", "h": "HORIZONTAL", "c": "CHECKER"}[kind])
        c.text(x, y - 80, label, 8)
    note = "TOP ROW SHARP = 4K    TOP ROW GREY + BOTTOM ROW SHARP = 1080P"
    c.text((W - text_width(note, 6)) // 2, 1990, note, 6)
    return c


def build():
    """PNG bytes of the test picture."""
    return draw().png()


def file_name():
    return "sharpness_%dx%d_v%d.png" % (W, H, VERSION)
