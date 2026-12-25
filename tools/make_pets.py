#!/usr/bin/env python3
"""Draw the desktop pets.

Every sprite is painted here on a small pixel grid, so a change of colour or
shape is a change of one line, and the pets always share the same set of
moves. Writes one sheet per pet (a row per animation, a column per frame) and
pets.json, which the pet reads to find them.

    python3 tools/make_pets.py        needs python-pillow; only for developers
"""
from __future__ import annotations

import json
import math
from functools import partial
from pathlib import Path

from PIL import Image, ImageChops

OUT = Path(__file__).resolve().parent.parent / "mazewallpaper" / "data" / "pets"
CELL_W, CELL_H = 44, 44          # one frame; feet on the bottom row, centred
DENSE = 2                        # pixels of a sheet to one of the drawing, for sizes in between
OUTLINE = (28, 30, 39, 255)      # keeps the pets readable on light wallpapers

W, K = "#f4f4f6", "#101116"
COP, COPD = "#e08a4a", "#a85a2a"


def rgba(c: str) -> tuple[int, int, int, int]:
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) + (255,)


class Grid:
    """A pixel canvas. `r` fills a rectangle, `m` a mirrored pair of them."""

    def __init__(self, w: int, h: int, top: int = 0):
        self.w, self.h, self.top = w, h + top, top
        self.im = Image.new("RGBA", (w, h + top))

    def r(self, x, y, w, h, c):
        col = (0, 0, 0, 0) if c is None else rgba(c)
        y += self.top
        for j in range(max(0, y), min(self.h, y + h)):
            for i in range(max(0, x), min(self.w, x + w)):
                self.im.putpixel((i, j), col)

    def m(self, x, y, w, h, c):
        self.r(x, y, w, h, c)
        self.r(self.w - x - w, y, w, h, c)

    def rows(self, spec, y, c):
        for j, (x, w) in enumerate(spec):
            self.r(x, y + j, w, 1, c)


def outlined(im: Image.Image, colour=OUTLINE) -> Image.Image:
    src = Image.new("RGBA", (im.width + 2, im.height + 2))
    src.paste(im, (1, 1))
    solid = src.getchannel("A").point(lambda v: 255 if v else 0)
    near = solid
    for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        moved = Image.new("L", src.size)
        moved.paste(solid, (i, j))
        near = ImageChops.lighter(near, moved)
    out = src.copy()
    out.paste(colour, mask=ImageChops.subtract(near, solid))
    return out


def cell(im: Image.Image, squash: float = 1.0, outline=OUTLINE, size: float = 1.0) -> Image.Image:
    """Put a sprite in its cell: centred, standing on the bottom row."""
    im = im.resize((round(im.width * DENSE * size), round(im.height * DENSE * size)), Image.NEAREST)
    for _ in range(DENSE):
        im = outlined(im, outline)
    if squash != 1.0:
        im = im.resize((round(im.width * (2 - squash)), round(im.height * squash)), Image.NEAREST)
    out = Image.new("RGBA", (CELL_W * DENSE, CELL_H * DENSE))
    out.paste(im, ((out.width - im.width) // 2, out.height - im.height))
    return out


def eye(g: Grid, x: int, y: int, w: int, h: int, kind: str, look: int, ink: str, shine: str = W):
    """One eye in a w×h box. Both eyes of a pet go through here, so every
    expression exists for every pet."""
    if kind == "closed":
        g.r(x, y + h // 2, 1, 1, ink)
        g.r(x + 1, y + h // 2 + 1, w - 2, 1, ink)
        g.r(x + w - 1, y + h // 2, 1, 1, ink)
    elif kind == "happy":
        g.r(x + 1, y + h // 2 - 1, w - 2, 1, ink)
        g.r(x, y + h // 2, 1, 1, ink)
        g.r(x + w - 1, y + h // 2, 1, 1, ink)
    elif kind == "dizzy":
        n = min(w, h)
        for i in range(n):
            g.r(x + i, y + i, 1, 1, ink)
            g.r(x + n - 1 - i, y + i, 1, 1, ink)
    else:
        if kind == "wide":
            y, h = y - 1, h + 1
        g.r(x, y, w, h, ink)
        s = max(1, w // 2)
        g.r(x + (0 if look <= 0 else w - s), y + (1 if kind == "down" else 0), s, min(2, h - 1), shine)
        if kind == "angry":
            g.r(x, y, w, 1, None)


LEGS = ((0, 0), (1, 0), (0, 0), (0, 1))


def draw_mino(eyes="open", look=0, legs=(0, 0), dy=0, dx=0, arms="down", mouth="smile",
              phones=False, pose="stand", back=False, tail=0):
    B, S, L, T = "#7a8199", "#5a6078", "#98a0b8", "#3c4157"
    Z, ZS, P = "#f0dcc8", "#d4b9a2", "#ee9a96"
    H, HN, HS = "#2b2e3b", "#f7efe0", "#d8c9ae"
    g = Grid(34, 31, 6)

    def head(x, y):
        def r(a, b, w, h, c): g.r(x + a, y + b, w, h, c)
        def m(a, b, w, h, c): r(a, b, w, h, c); r(24 - a - w, b, w, h, c)
        m(3, 0, 2, 2, HN); m(4, 2, 2, 2, HN); m(5, 4, 2, 1, HS)
        m(0, 7, 4, 3, S)
        if not back:
            m(1, 8, 3, 2, P)
        for j, (a, w) in enumerate(((6, 12), (4, 16), (3, 18))):
            r(a, 3 + j, w, 1, B)
        r(3, 6, 18, 8, B); r(4, 14, 16, 1, B); r(6, 15, 12, 1, S); r(6, 3, 12, 1, L)
        r(9, 2, 5, 1, T); r(8, 3, 8, 1, T); r(9, 4, 7, 1, T); r(10, 5, 4, 1, T); r(11, 6, 2, 1, T); r(13, 1, 2, 1, T)
        if back:
            r(9, 5, 6, 7, T); r(10, 12, 4, 2, T)
        else:
            m(3, 12, 2, 1, P)
            r(8, 11, 8, 4, Z); r(9, 10, 6, 1, Z); r(9, 15, 6, 1, ZS)
            for ex in (5, 15):
                eye(g, x + ex, y + 7, 4, 4, eyes, look, K)
            r(9, 11, 1, 1, "#7a5148"); r(14, 11, 1, 1, "#7a5148")
            if mouth == "open":
                r(10, 13, 4, 2, K); r(11, 14, 2, 1, P)
            elif mouth == "chew":
                r(10, 13, 4, 1, K)
            else:
                r(10, 13, 1, 1, K); r(11, 14, 2, 1, K); r(13, 13, 1, 1, K)
        if phones:
            r(5, 2, 14, 1, COP); m(3, 3, 2, 4, COP); m(1, 6, 3, 6, COP); m(1, 7, 1, 4, COPD)

    if pose == "lie":
        for j, (a, w) in enumerate(((8, 16), (6, 20), (5, 22), (4, 24), (4, 24), (4, 24), (4, 24), (5, 22))):
            g.r(a, 23 + j, w, 1, S if j > 5 else B)
        g.r(8, 28, 5, 3, S); g.r(8, 30, 5, 1, H); g.r(27, 26, 3, 2, S); g.r(29, 27, 3, 2, T); g.r(7, 27, 20, 2, COP)
        head(3 + dx, 11 + dy)
        return g.im
    y, ly = dy, 0
    if pose == "sit":
        y = dy + 3
        for x in (8, 17):
            g.r(x, 28, 6, 3, S); g.r(x, 29, 6, 2, H)
    else:
        for x, u in ((10, legs[0]), (16, legs[1])):
            g.r(x, 26 - u + ly, 4, 3, S); g.r(x, 29 - u + ly, 4, 2, H)
    g.r(20, 24 + y, 3, 1, S); g.r(23, 21 + y - tail, 1, 3, S); g.r(23, 19 + y - tail, 3, 2, T)
    g.r(10, 20 + y, 10, 7, B); g.r(10, 26 + y, 10, 1, S)
    if not back:
        g.r(12, 22 + y, 6, 5, Z)
    if arms == "up":
        g.r(6, 15 + y, 3, 7, S); g.r(21, 15 + y, 3, 7, S); g.r(6, 14 + y, 3, 1, H); g.r(21, 14 + y, 3, 1, H)
    elif arms == "out":
        g.r(5, 20 + y, 5, 3, S); g.r(20, 20 + y, 5, 3, S); g.r(4, 20 + y, 1, 3, H); g.r(25, 20 + y, 1, 3, H)
    else:
        g.r(7, 21 + y, 3, 4, S); g.r(20, 21 + y, 3, 4, S); g.r(7, 25 + y, 3, 1, H); g.r(20, 25 + y, 3, 1, H)
    g.r(9, 20 + y, 12, 1, COP)
    if not back:
        g.r(13, 20 + y, 4, 4, W); g.r(14, 21 + y, 2, 2, K)
    head(3 + dx, 4 + y)
    return g.im


def draw_minotaur(eyes="open", look=0, legs=(0, 0), dy=0, dx=0, arms="down", mouth="smile",
                  phones=False, pose="stand", back=False, tail=0, angry=False):
    F, FD, M, ML = "#8a5a44", "#64402f", "#33262a", "#4c383b"
    HN, HS, KILT = "#f3ead8", "#c9b898", "#3f5f8f"
    g = Grid(34, 31, 6)
    y = dy
    if pose == "lie":
        y += 8
        g.rows([(8, 18), (5, 24), (3, 28), (2, 30), (2, 30), (2, 30), (2, 30), (3, 28), (3, 28)], 22, F)
        g.r(3, 28, 28, 3, FD); g.r(2, 27, 6, 3, M); g.r(26, 27, 6, 3, M)
    else:
        if pose == "sit":
            y += 3
            for x in (8, 20):
                g.r(x, 27, 6, 4, M); g.r(x, 29, 6, 2, K)
        else:
            for x, u in ((11, legs[0]), (18, legs[1])):
                g.r(x, 26 - u, 5, 4, M); g.r(x, 29 - u, 5, 2, K)
        g.r(10, 18 + y, 14, 8, F); g.r(10, 24 + y, 14, 3, KILT); g.r(10, 24 + y, 14, 1, COP)
        if not back:
            g.r(15, 24 + y, 4, 4, W); g.r(16, 25 + y, 2, 2, K)
        if arms == "up":
            g.m(3, 11 + y, 4, 9, F); g.m(3, 10 + y, 4, 2, FD); g.m(6, 18 + y, 5, 3, F)
        elif arms == "out":
            g.m(2, 18 + y, 9, 4, F); g.m(1, 18 + y, 2, 4, FD)
        else:
            g.m(6, 18 + y, 5, 6, F); g.m(6, 22 + y, 4, 2, FD)
    X = dx
    mane = [(11, 12), (9, 16), (7, 20), (6, 22), (6, 22), (5, 24), (5, 24), (5, 24), (5, 24), (6, 22), (6, 22),
            (7, 20), (7, 20), (8, 18), (9, 16), (11, 12), (13, 8)]
    g.rows([(x + X, w) for x, w in mane], 4 + y, M)
    for x, a in ((6, 9), (9, 6), (24, 7), (27, 11), (7, 14), (25, 15), (12, 19), (20, 18)):
        g.r(x + X, a + y, 1, 3, ML)

    def m(x, a, w, h, c):
        g.r(x + X, a, w, h, c); g.r(34 - x - w + X, a, w, h, c)
    m(6, 5 + y, 4, 3, HS); m(3, 5 + y, 4, 3, HN); m(1, 3 + y, 3, 4, HN); m(1, 0 + y, 2, 4, HN)
    if not back:
        g.rows([(x + X, w) for x, w in [(11, 12), (10, 14), (10, 14), (10, 14), (10, 14), (10, 14), (11, 12), (12, 10), (12, 10)]], 8 + y, F)
        g.r(12 + X, 14 + y, 10, 4, FD); m(14, 15 + y, 1, 1, K)
        if mouth == "open":
            g.r(14 + X, 16 + y, 6, 2, K); g.r(16 + X, 17 + y, 2, 1, "#c9606a")
        else:
            g.r(14 + X, 17 + y, 6, 1, K)
        m(13, 16 + y, 1, 1, W)
        g.r(14 + X, 5 + y, 6, 4, M); g.r(15 + X, 9 + y, 3, 1, M)
        for ex in (11, 20):
            eye(g, ex + X, 10 + y, 3, 4, eyes, look, "#e8281c" if angry else K, "#ffd9a8" if angry else W)
        if eyes in ("open", "angry"):
            m(11, 9 + y, 4, 1, M)
    else:
        g.r(13 + X, 20 + y, 8, 2, M)
    return g.im


# The penguin is painted in blocks of 2×2, a few large pixels to a feature.
PENGUIN = {"K": "#232838", "H": "#4a5470", "G": "#1c202d", "T": "#3a435a", "W": "#f7f7f5", "S": "#cfdcec",
           "O": "#f39a34", "D": "#c9782a", "P": "#f7a3b0", "E": "#12141c", "R": "#b5483f", "C": COP, "c": COPD}
PENGUIN_HEAD = """
.......KKK.......
.....KKKKKKK.....
....KHHKKKKKK....
...KHKKKKKKKKK...
...KKWWKKKWWKK...
..KKWWWWWWWWWKK..
..KWWWWWWWWWWWK..
..KWWWWWWWWWWWK..
..KWWWWWOWWWWWK..
..KPPWWOOOWWPPK..
..KWWWWWWWWWWWK..
"""
PENGUIN_BODY = """
..KWWWWWWWWWWSK..
..KWWWWWWWWWWSK..
..KWWWWWWWWWSSK..
..KKWWWWWWSSSKK..
...KKKKKKKKKKK...
"""
PENGUIN_SLIDE = """
............KKKKK....
...........KHKKKKK...
....KKKKKKKKKWWWKKK..
..KKKKKKKKKKWWEWWWK..
.KKKTGGGGKKKWWEWWOOO.
OKKKKTGGGGKKPPWWWDD..
OOKKKKKTKKWWWWWWWK...
.OOKSWWWWWWWWWWWK....
...KKSSSSSSSSSKK.....
"""


def blocks(rows: str) -> list[list[str]]:
    return [list(ln) for ln in rows.strip("\n").split("\n")]


def paint_blocks(rows: list[list[str]], colours: dict[str, str]) -> Image.Image:
    im = Image.new("RGBA", (len(rows[0]), len(rows)))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                im.putpixel((x, y), rgba(colours[ch]))
    return im.resize((im.width * 2, im.height * 2), Image.NEAREST)


def draw_penguin(eyes="open", look=0, legs=(0, 0), dy=0, dx=0, arms="down", mouth="smile",
                 phones=False, pose="stand", back=False, tail=0):
    g = Grid(42, 42)
    if pose == "belly":
        side = paint_blocks(blocks(PENGUIN_SLIDE), PENGUIN)
        g.im.alpha_composite(side, (0, 42 - side.height))
        return g.im
    a, body, c = blocks(PENGUIN_HEAD), blocks(PENGUIN_BODY), PENGUIN

    def p(ch, *at):
        for x, y in at:
            a[y][x] = ch
    if back:
        for part in (a, body):
            for row in part:
                row[:] = ["K" if ch not in ".KH" else ch for ch in row]
        for y in (0, 1, 2):                     # the edges of its folded coat
            body[y][5] = body[y][11] = "T"
        p("T", (5, 10), (11, 10), (6, 9), (10, 9))
    else:
        for x, m, out in ((4, 5, -1), (11, 12, 1)):     # the eye, the middle of its arch, its outer side
            if eyes == "closed":
                p("E", (m, 8), (m + out, 8))
            elif eyes == "happy":
                p("E", (m - 1, 7), (m, 6), (m + 1, 7))
            elif eyes == "dizzy":
                p("E", (m - 1, 6), (m + 1, 6), (m, 7), (m - 1, 8), (m + 1, 8))
            else:
                top = {"wide": 5, "down": 7, "angry": 7}.get(eyes, 6)
                p("E", *[(x + i, y) for i in (0, 1) for y in range(top, 9)])
                p("H", (x + (1 if look > 0 or out < 0 else 0), top if eyes != "down" else 8))
        if mouth == "open":
            p("R", (8, 10))
        elif mouth == "chew":
            p("D", (8, 10))
    if phones:
        p("C", *[(x, 1) for x in range(5, 12)], (4, 2), (12, 2), (3, 3), (13, 3), (2, 4), (3, 4), (13, 4), (14, 4))
        for y in range(5, 9):
            p("C", (1, y), (2, y), (14, y), (15, y))
        p("c", (1, 6), (1, 7), (15, 6), (15, 7))
    elif pose != "lie":
        dx += look                              # it looks with its whole head

    def b(x, y, w, h, ch):                      # in blocks, both sides alike
        for i in (x, 17 - x - w):
            g.r(4 + 2 * i, y, 2 * w, 2 * h, c[ch])
    head = paint_blocks(a, c)
    if pose == "lie":                           # flat on its front, chin on the floor
        for j, x in enumerate((1, 0, -1, -1, -1)):
            b(x, 32 + 2 * j, 9 - x, 1, "K")
        b(-2, 38, 3, 2, "G")
        g.im.alpha_composite(head, (4 + dx, 20 + min(dy, 1)))
        return g.im
    sit, up = pose == "sit", min(dy, 0)
    top = 30 + dy                               # of the body
    if not sit:
        for x, u in ((3, legs[0]), (10, legs[1])):
            g.r(4 + 2 * x, 40 + up - 2 * u, 8, 2, c["O"])
    g.im.alpha_composite(paint_blocks(body, c), (4, top))
    if sit and up:                              # it stretches, its seat stays down
        g.im.alpha_composite(paint_blocks(body, c), (4, 30))
    lift = 2 * min(tail, 1)
    if arms == "up":
        b(1, top - 4, 1, 2, "K"); b(0, top - 8, 1, 3, "K")
    elif arms == "out":
        b(1, top - 2, 1, 2, "K"); b(-1, top - lift, 2, 1, "K"); b(0, top - 2, 1, 2, "K")
    else:
        b(1, top - 2, 1, 3, "K"); b(0, top - lift, 1, 2, "K")
    if sit:                                     # the soles of its feet, towards you
        b(3, 38, 4, 1, "O"); b(3, 40, 4, 1, "D")
    g.im.alpha_composite(head, (4 + dx, top - 22))
    return g.im


# The robot is painted in the same large blocks. Its face is a screen, so its
# expressions are lights; `tail` makes the lamp on its aerial blink.
ROBOT = {"G": "#e9ecf3", "S": "#b9c0d0", "D": "#8992a8", "d": "#6d7690", "K": "#14161e", "O": "#ee7a3c", "o": "#ffc46b",
         "g": "#6fe39a", "P": "#e27d8c", "C": COP, "c": COPD}
ROBOT_HEAD = """
........O........
........D........
....GGGGGGGGG....
..GGGGGGGGGGGGG..
..GKKKKKKKKKKKG..
.DGKKKKKKKKKKKGD.
.DGKKKKKKKKKKKGD.
.DGKPKKKKKKKPKGD.
..GKKKKKKKKKKKG..
..GGGGGGGGGGGGG..
"""
ROBOT_BODY = """
....SSSSSSSSS....
....GGGGGGGGG....
....GGGGOGGGG....
....GGGGGGGGG....
"""


def draw_robot(eyes="open", look=0, legs=(0, 0), dy=0, dx=0, arms="down", mouth="smile",
               phones=False, pose="stand", back=False, tail=0):
    a, body, c = blocks(ROBOT_HEAD), blocks(ROBOT_BODY), ROBOT

    def p(ch, *at):
        for x, y in at:
            a[y][x] = ch
    if tail % 2:
        p("o", (8, 0))
    if back:
        for y in range(4, 9):
            for x in range(3, 14):
                a[y][x] = "S" if y in (5, 7) and 5 <= x <= 11 else "G"     # air slots
        body[2][8] = "S"
    else:
        for x, m in ((5, 5), (10, 11)):         # the eye, and the middle of its arch
            if eyes == "closed":
                p("g", (x, 7), (x + 1, 7))
            elif eyes == "happy":
                p("g", (m - 1, 6), (m, 5), (m + 1, 6))
            elif eyes == "dizzy":
                p("g", (m - 1, 5), (m + 1, 5), (m, 6), (m - 1, 7), (m + 1, 7))
            else:
                top = {"wide": 4, "down": 6, "angry": 6}.get(eyes, 5)
                x += 1 if look > 0 else 0
                p("g", *[(x + i, y) for i in (0, 1) for y in range(top, 8)])
        if mouth == "open" and eyes != "happy":
            p("g", (8, 8))
        elif mouth == "chew":
            p("g", (7, 8), (8, 8), (9, 8))
    if phones:
        p("C", *[(x, 2) for x in range(4, 13)], (3, 3), (13, 3), (2, 3), (14, 3), (2, 4), (14, 4))
        for y in range(5, 8):
            p("C", (1, y), (2, y), (14, y), (15, y))
        p("c", (1, 6), (15, 6))
    g = Grid(42, 42)

    def b(x, y, w, h, ch):                      # in blocks, both sides alike
        for i in (x, 17 - x - w):
            g.r(4 + 2 * i, y, 2 * w, 2 * h, c[ch])
    if pose == "lie":                           # switched off: head on its folded legs
        b(3, 38, 5, 2, "d")
        g.im.alpha_composite(paint_blocks(body, c), (4, 32))
        g.im.alpha_composite(paint_blocks(a, c), (4 + dx, 20 + min(dy, 1)))
        return g.im
    sit, up = pose == "sit", min(dy, 0)
    top = 32 + dy                               # of the body
    if sit:
        if up:
            g.im.alpha_composite(paint_blocks(body, c), (4, 32))
    else:
        for x, u in ((4, legs[0]), (11, legs[1])):
            g.r(4 + 2 * x, 40 + up - 2 * u, 4, 2, c["D"])
    g.im.alpha_composite(paint_blocks(body, c), (4, top))
    if arms == "up":
        b(1, top, 3, 1, "D"); b(0, top - 4, 1, 3, "D"); b(-1, top - 8, 1, 3, "D")
    elif arms == "out":
        b(3, top + 2, 1, 1, "D"); b(1, top + 2 - 2 * (tail % 2), 2, 1, "D")
    else:
        b(3, top + 2, 1, 2, "D")
    if sit:
        b(4, 38, 3, 2, "D"); b(4, 40, 3, 1, "d")
    g.im.alpha_composite(paint_blocks(a, c), (4 + dx, top - 20))
    return g.im


# Shade and Echo wear cloaks. Both are painted pixel by pixel: a head, and the
# cloak it sits on, so that the head can move by itself.
SHADE = {"A": "#22212e", "B": "#14131d", "K": "#07070b", "e": "#13606f", "E": "#60ebf4", "C": COP, "c": COPD}
ECHO = {"W": "#e8e4d8", "H": "#fcf9f4", "G": "#b3ac9d", "A": "#2d2c35", "B": "#1a1920", "K": "#07070a",
        "o": "#5e3a0e", "O": "#d79a32", "Y": "#fdd67f", "C": COP, "c": COPD}
SHADE_ANGRY = SHADE | {"e": "#8c1826", "E": "#ff4353"}
ECHO_ANGRY = ECHO | {"o": "#9c1f12", "O": "#ff4a2a", "Y": "#ffd9a8"}
ECHO_LIT = ECHO | {"o": "#c2701a", "O": "#ffc04a", "Y": "#fffbe6"}
SHADE_HOOD = """
.........AAAAAAA..........
.......AAAAAAAAAAA........
.....AAAAAAAAAAAAAA.......
....AAAAAAAAAAAAAAAA......
...AABAAAAAAAAKKKKAAA.....
..AABAAAAAAABKKKKKKBAA....
..BBKAAAAAAKKKKKKKKKBA....
..BKBAAAAAKKKKKKKKKKKA....
...KAAAAAKKKKKKKKKKKKBA...
...BAAAAKKKKKKKKKKKKKKA...
...BAAAAKKKKKKKKKKKKKKA...
..BAAAAKKKKKKKKKKKKKKKKA..
..BAAAAKKKKKKKKKKKKKKKKA..
..BBAAAKKKKKKKKKKKKKKKKA..
..BBBBABKKKKKKKKKKKKKKAB..
...BBBBABKKKKKKKKKKKKAB...
....BBBBAAKKKKKKKKKKAB....
.....KKBBBAABKKKKKBAK.....
"""
SHADE_CLOAK = """
.....BBBBBBBAAKKBABK......
....BBBAABBBBBBKBBBBB.....
....BBAAAAAABBAKBBAAB.....
...BBAAAAAAABAAKABAAAA....
...BAAAABAAAAAKKAAAABA....
..BBAAAABAAAAAKKAAAABA....
.BBAAAABBAAAAAKKKAAABAA...
.BBAAAABAAAAAKKKKAAAABA...
.BBBBABBAAAAAKKKKAAAABB...
...BBBBBAAAAAKKKKBAAAB....
......KBAAAAK..KKKAAB.....
"""
ECHO_SKULL = """
.......W...............W...
......GW...............WG..
......GWW.............WWG..
......GWW..WWWWWWWW...WWG..
......GWWGWWWWWWWWHHWGWWG..
.......GWGWWWWWWWWWHHWGWG..
.......GGGWWWWWWWWWWWWWG...
.......GGWWWWWWWWWWWWWWW...
......GGGWWWWWWWWWWWWWWW...
......GGWWWKKKGWWWWGKKGW...
......GGGWKKKKKWWWWKKKKW...
......GGGWKKKKKWWWWKKKKW...
......GGGWKKKKKWWWWKKKKW...
......GGWWGKKKGWWKWGKKGWG..
.......GGWWWWWWWKKKWWWWWG..
........GGWWWWWWKWKWWWWG...
.........GGGWWWWWWWWWW.....
...........GWKWWKWWKW......
............GKWWKWWK.......
"""
ECHO_CAPE = """
......BKKKKKKKKKKKKKKKKK...
.....BBKKKKKKKKKKKKKKKKB...
.....BAAKKKKKKKKKKKKKKAA...
.....BAAAABKKKKKKKKKBAAA...
......BAAAAABBKKKBBAAAB....
......BBBAAAAABOBAAAABB....
.....BBABBBAAAABAAABBAAB...
.....BAAAABBBBBABBBAAAAB...
....BBAAABAAAAAKAAAABAAAB..
....BAAAABAAAAAKAAAABAAAB..
...BBAAABAAAAABKAAAAABAAA..
...BAAAABAAAAAKKBAAAABAAAB.
..BBAAABAAAAABKKKAAAABAAAA.
..BAABAABAAAAKKKKAAABAAKAA.
..BB.BABKAAAKKKKKKAAABKA.A.
"""


def stamp(rows: list[list[str]], colours: dict[str, str]) -> Image.Image:
    im = Image.new("RGBA", (len(rows[0]), len(rows)))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                im.putpixel((x, y), rgba(colours[ch]))
    return im


def echo_eyes(put, kind: str, look: int) -> None:
    look = 1 if look > 0 else 0
    for m, s in ((13, 1), (20, -1)):                # s: towards the middle
        if kind in ("closed", "happy"):
            put("o", (m - 1, 12), (m, 12), (m + 1, 12))
        elif kind == "dizzy":
            put("O", (m - 1, 10), (m + 1, 10), (m, 11), (m - 1, 12), (m + 1, 12))
        elif kind == "angry":                       # slanting down to the middle
            m += look
            put("o", (m - s, 12), (m, 13), (m + s, 11))
            put("O", (m - s, 10), (m - s, 11), (m, 12), (m + s, 12), (m + s, 13))
            put("Y", (m, 11))
        else:
            m += look
            top, end = {"wide": (10, 13), "down": (12, 13)}.get(kind, (11, 12))
            put("o", (m, top - 1), (m, end + 1), *[(m + i, y) for i in (-1, 1) for y in range(top, end + 1)])
            put("O", *[(m, y) for y in range(top + 1, end + 1)])
            put("Y", (m, top))


def shade_eyes(put, kind: str, look: int) -> None:
    """Two lights in the dark. `put` paints only where it is dark."""
    look = 1 if look > 0 else 0
    if kind in ("closed", "happy", "dizzy"):
        for m in (11, 19):
            if kind == "closed":
                put("e", (m - 1, 12), (m, 12), (m + 1, 12))
            elif kind == "happy":
                put("E", (m - 1, 12), (m, 11), (m + 1, 12))
            else:
                put("E", (m - 1, 10), (m + 1, 10), (m, 11), (m - 1, 12), (m + 1, 12))
        return
    if kind == "angry":                             # slanting down to the middle
        for m, s in ((11 + look, 1), (19 + look, -1)):
            put("e", (m - s, 12), (m, 13), (m + s, 11))
            put("E", (m - s, 10), (m - s, 11), (m, 11), (m, 12), (m + s, 12), (m + s, 13))
        return
    top, end = {"wide": (10, 13), "down": (12, 13), "veiled": (12, 12)}.get(kind, (11, 12))
    for x, dim in ((11 + look, 10 + look), (18 + look, 20 + look)):
        put("e", (dim, top), (dim, end), *[(x + i, y) for i in (0, 1) for y in (top - 1, end + 1) if kind != "veiled" or y > end])
        put("E", *[(x + i, y) for i in (0, 1) for y in range(top, end + 1)])


def draw_cloaked(echo: bool, eyes="open", look=0, legs=(0, 0), dy=0, dx=0, arms="down", mouth="smile",
                 phones=False, pose="stand", back=False, tail=0, veiled=False, lit=False,
                 angry=False):
    c = (ECHO_ANGRY if echo else SHADE_ANGRY) if angry else ECHO_LIT if lit else ECHO if echo else SHADE
    a, body = (blocks(ECHO_SKULL), blocks(ECHO_CAPE)) if echo else (blocks(SHADE_HOOD), blocks(SHADE_CLOAK))
    left, neck = (7, 25) if echo else (8, 28)       # where they are on the canvas
    g = Grid(42, 42)

    def p(ch, *at):
        for x, y in at:
            if a[y][x] == "K":
                a[y][x] = ch
    if back:
        if echo:                                    # no face, no teeth
            for y in range(6, 15):
                a[y][9:23] = "W" * 14
            a[15:] = [list("." * 9 + "GGWWWWWWWWWW" + "." * 6), *blocks("\n".join(["." * 27] * 3))]
            for row in body[3:]:
                row[:] = ["A" if ch in "KO" else ch for ch in row]
        else:
            for row in a + body:
                row[:] = ["A" if ch == "K" else ch for ch in row]
            for x, y in ((13, 4), (13, 5), (14, 6), (14, 7), (14, 8), (14, 9), (13, 10), (13, 11), (12, 12)):
                a[y][x] = "B"                       # the fold down the back of its hood
    else:
        if veiled:                                  # hood pulled down to its eyes
            for y in range(4, 12):
                a[y] = ["A" if ch == "K" else ch for ch in a[y]]
            a[11] = [ch if not 7 <= x <= 22 else "B" for x, ch in enumerate(a[11])]
            eyes = "veiled" if eyes in ("open", "wide", "down", "angry") else eyes
        (echo_eyes if echo else shade_eyes)(p, eyes, look)
        if echo and mouth == "open":                # the jaw drops
            a.insert(16, ["K" if 11 <= x <= 20 else "." for x in range(27)])
    head, cloak = stamp(a, c), stamp(body, c)

    def on(im, x, y):                               # what would stick out is cut off
        layer = Image.new("RGBA", g.im.size)
        layer.paste(im, (x, y))
        g.im.alpha_composite(layer)

    if pose == "lie":
        flat = cloak.crop(cloak.getbbox()).resize((30, 9), Image.NEAREST)
        on(flat, 6, 33)
        on(head, left + dx, 42 - head.height - 1 + min(dy, 0))
        return g.im
    y = dy + {"sit": 3, "guard": 2}.get(pose, 0)
    sit, up = pose == "sit", min(dy, 0)
    if not sit:
        spread = 2 if pose == "guard" else 0
        for x, u in (((16 if echo else 15) - spread, legs[0]), ((25 if echo else 24) + spread, legs[1])):
            g.r(x, 38 + up - u, 3, 3, c["B"]), g.r(x + 1, 41 + up - u, 2, 1, c["A"]), g.r(x, 41 + up - u, 1, 1, c["B"])
    if sit and up:                                  # it stretches, its seat stays down
        on(cloak, left, neck + 3)
    if tail % 2:                                    # the hem sways
        hem = cloak.crop((0, cloak.height - 4, cloak.width, cloak.height))
        cloak.paste(hem, (-1, cloak.height - 4))
    wide = {"puff": 6 + 2 * (tail % 2), "guard": 5}.get(pose, 0)
    if wide:
        cloak = cloak.resize((cloak.width + wide, cloak.height), Image.NEAREST)
    if arms == "up":
        for x, s in ((13, -1), (29, 1)):
            for i in range(7):
                g.r(x - 2 + s * (i // 2 + 1), 33 + y - i, 4, 2, c["A" if i < 6 else "B"])
    elif arms == "out":
        for x, tip in ((8, 7), (29, 34)):
            g.r(x, 31 + y - tail % 2, 5, 4, c["A"]), g.r(tip, 32 + y - tail % 2, 1, 2, c["B"])
            g.r(x, 35 + y - tail % 2, 5, 1, c["B"])
    if pose == "tilt":
        lean = Image.new("RGBA", (head.width, head.height + 6))
        for x in range(head.width):
            lean.paste(head.crop((x, 0, x + 1, head.height)), (x, 3 + round((x - 13) * 0.24)))
        on(cloak, left, neck + y)
        on(lean, left + 1, 7 + y)
    elif pose == "guard":                           # behind its raised cloak
        on(cloak, left - wide // 2, neck + y)
        on(head, left + dx, 10 + y + 2)
        fold = cloak.crop((0, 6, cloak.width, cloak.height))
        on(fold, left - wide // 2, neck + y + (1 if echo else 3))
        x, top = left + 2, neck + y + (3 if echo else 1)
        g.r(x + 2, top - 1, 20, 1, c["B"]), g.r(x, top, 24, 1, c["A"]), g.r(x - 1, top + 1, 26, 1, c["A"])
        g.r(x - 2, top + 2, 28, 3, c["A"])
        for i in range(9):                          # its folds fall from the hand that holds it
            g.r(x + 13 - i // 2, top + i, 1, 1, c["B"]), g.r(x + 16 + i // 3, top + i, 1, 1, c["B"])
    else:
        on(cloak, left - wide // 2, neck + y)
        on(head, left + dx, 10 + y)
    if sit:
        for x in (left + 7, left + 15):
            g.r(x, 39, 4, 2, c["A"]), g.r(x, 41, 4, 1, c["B"])
    return g.im


draw_shade = partial(draw_cloaked, False)
draw_echo = partial(draw_cloaked, True)
draw_shade_veiled = partial(draw_cloaked, False, veiled=True)
draw_echo_lit = partial(draw_cloaked, True, lit=True)
draw_shade_angry = partial(draw_cloaked, False, angry=True)
draw_echo_angry = partial(draw_cloaked, True, angry=True)


def glitched(im: Image.Image, step: int) -> Image.Image:
    """A picture falling apart in strips; at step 3 only traces are left."""
    out = Image.new("RGBA", im.size)
    for i, y in enumerate(range(0, im.height, 3)):
        if (i * 5 + step) % 7 < (0, 1, 4)[step - 1]:
            continue
        strip = im.crop((0, y, im.width, y + 3))
        if (i * 3 + step) % 4 == 0:
            strip.paste(rgba("#60ebf4" if i % 2 else "#2b6f7c"), (0, 0, im.width, 1 + step % 2), strip.crop((0, 0, im.width, 1 + step % 2)))
        out.paste(strip, (((i * 7) % 5 - 2) * step, y))
    return out


def asleep(draw, breath: int) -> Image.Image:
    """Tucked up in bed: head on a big pillow, and a blanket up to the chin that rises and falls."""
    u = 2 if getattr(draw, "size", 1.0) < 1 else 1      # those drawn in blocks have bedding in blocks
    im = draw(eyes="closed")
    im = im.crop(im.getbbox())
    im = im.crop((0, 0, im.width, draw.chin))
    k = 1.0 if u == 1 else 1.34                         # as thick for everyone, whatever they are drawn in

    def n(v):
        return round(v * k / u) * u
    wide, tall, soft = (im.width + 7) // 2 * 2, n(8), n(13)    # made to measure
    g = Grid(wide, 60)
    # The pillow, behind the head.
    y = 60 - tall - soft + n(4)
    x, w = u, wide - 2 * u
    g.r(x, y + u, w, soft, "#8794b3")
    g.r(x + u, y, w - 2 * u, soft, "#8794b3")
    g.r(x + u, y, w - 2 * u, u, "#aab5cf")
    g.r(x, y + u, u, u, "#aab5cf"), g.r(x + w - u, y + u, u, u, "#aab5cf")
    sink = n(2)                                         # how far the chin is under the blanket
    g.im.alpha_composite(im, ((wide - im.width) // 2 // u * u, 60 - tall - im.height + sink))
    top = 60 - tall - breath * u
    g.r(0, top + 2 * u, wide, 60 - top - 2 * u, "#3f5f8f")
    g.r(u, top + u, wide - 2 * u, u, "#3f5f8f")
    g.r(2 * u, top, wide - 4 * u, u, "#eef1f7")          # its turned-down hem
    g.r(u, top + u, wide - 2 * u, u, "#eef1f7")
    g.r(u, top + 2 * u, wide - 2 * u, u, "#c3cbdc")
    for i in range(3, wide // u - 3, 6):                # a quiet pattern
        g.r(i * u, top + 4 * u, u, u, "#5a7db0")
        if (i + 3) * u < wide - 2 * u:
            g.r((i + 3) * u, top + 6 * u, u, u, "#5a7db0")
    g.r(0, 60 - u, wide, u, "#2f4870")
    return g.im.crop(g.im.getbbox())


def animations(draw) -> dict[str, tuple[list[Image.Image], int]]:
    """name -> (frames, milliseconds per frame). The same for every pet."""
    def f(squash=1.0, **k):
        return cell(draw(**k), squash, getattr(draw, "outline", OUTLINE), getattr(draw, "size", 1.0))

    def bed(breath):
        return cell(asleep(draw, breath), 1.0, getattr(draw, "outline", OUTLINE), getattr(draw, "size", 1.0))
    walk = [f(legs=LEGS[i], dy=i % 2, look=1, tail=i % 2) for i in range(4)]
    sway = (-1, 0, 1, 0)
    # Only the pets whose trick it is need these to look like anything.
    broken = [cell(glitched(draw(), i), 1.0, getattr(draw, "outline", OUTLINE), getattr(draw, "size", 1.0)) for i in (1, 2, 3)]
    moves = {
        "idle":     ([f(), f(eyes="closed"), f(look=1), f(look=1, tail=1)], 1000),
        "walk":     (walk, 130),
        "run":      ([f(legs=LEGS[i], dy=i % 2, look=1, tail=2 * (i % 2), arms="out", mouth="open") for i in range(4)], 75),
        "charge":   ([f(legs=LEGS[i], dy=2 + i % 2, look=1, eyes="angry") for i in range(4)], 65),
        "sit":      ([f(pose="sit"), f(pose="sit", tail=1), f(pose="sit", eyes="closed"), f(pose="sit", look=1)], 600),
        "sleep":    ([bed(1), bed(0)], 1100),
        "happy":    ([f(eyes="happy", mouth="open", arms="up", dy=-(0, 1, 2, 1)[i]) for i in range(4)], 110),
        "love":     ([f(eyes="happy", tail=i % 2, dx=(0, 1)[i % 2]) for i in range(2)], 260),
        "dance":    ([f(eyes="happy" if i < 8 else "closed", phones=True, dx=sway[(i // 2) % 4], dy=(i // 2) % 2,
                        arms="up" if i % 8 in (0, 1) else "down", mouth="open" if i < 8 else "smile",
                        legs=LEGS[(i // 2) % 4]) for i in range(16)], 120),
        "held":     ([f(eyes="wide", arms="up", legs=(0, 0), tail=0), f(eyes="wide", arms="up", legs=(1, 0), tail=1),
                      f(eyes="wide", arms="up"), f(eyes="wide", arms="up", legs=(0, 1), tail=1)], 160),
        "fall":     ([f(eyes="wide", mouth="open", arms="up", legs=(1, 1)), f(eyes="wide", mouth="open", arms="out", legs=(1, 1))], 110),
        "jump":     ([f(eyes="open", mouth="open", arms="up", legs=(1, 1), look=1)], 200),
        "land":     ([f(0.78, eyes="closed"), f(0.9)], 90),
        "dizzy":    ([f(eyes="dizzy", dx=sway[i], tail=i % 2) for i in range(4)], 170),
        "eat":      ([f(mouth="open", eyes="open"), f(mouth="chew", eyes="closed"), f(mouth="chew", eyes="closed", dy=1),
                      f(mouth="chew", eyes="closed")], 150),
        "spin":     ([f(), f(look=1), f(back=True), f(look=1, tail=1)], 110),
        "stretch":  ([f(eyes="closed", mouth="open", arms="up"), f(1.06, eyes="closed", mouth="open", arms="up")], 380),
        "surprise": ([f(eyes="wide", mouth="open", arms="out")], 300),
        "climb":    ([f(back=True, arms="up", legs=LEGS[i], dy=i % 2, dx=sway[i]) for i in range(4)], 130),
        "dangle":   ([f(legs=LEGS[i % 4], eyes="closed" if i == 5 else "open", look=(i // 4), tail=i % 2,
                        dx=(0, 0, 1, 1)[i % 4]) for i in range(8)], 230),
        "fish":     ([f(legs=LEGS[i], eyes="down", arms="out", look=1, tail=i % 2) for i in range(4)], 260),
        "cling":    ([f(pose="lie", eyes="wide", mouth="open", dx=(0, 1)[i]) for i in range(2)], 80),
        "slide":    ([f(pose="belly")], 200),
        "knock":    ([f(back=True), f(back=True, arms="up", dy=-1), f(back=True), f(back=True, arms="up", dy=-1),
                      f(back=True), f(back=True)], 120),
        "back":     ([f(back=True), f(back=True, tail=1)], 500),
        "hold":     ([f(pose="sit", eyes="down", arms="out"), f(pose="sit", eyes="down", arms="out", tail=1),
                      f(pose="sit", eyes="down", arms="out", look=1), f(pose="sit", eyes="closed", arms="out")], 700),
        "type":     ([f(pose="sit", eyes="down", arms="out" if i % 2 else "down", look=i // 4, dy=0) for i in range(6)], 120),
        "lap":      ([f(pose="sit", eyes="down", arms="out" if i % 2 else "down", look=i // 4) for i in range(6)], 120),
        "ponder":   ([f(pose="sit", look=1), f(pose="sit", look=1, dy=-4, tail=1), f(pose="sit", eyes="closed"),
                      f(pose="sit", look=0)], 520),
        "joy":      ([f(pose="sit", eyes="happy", mouth="open", arms="up", tail=i) for i in range(2)], 260),
        "strum":    ([f(pose="sit", eyes="happy" if i < 4 else "closed", arms="out" if i % 2 else "down",
                        mouth="open" if i % 4 == 2 else "smile", dx=sway[i % 4], tail=i % 2) for i in range(8)], 170),
        "build":    ([f(eyes="down", look=1, arms="down"), f(look=1, arms="out", dy=1), f(look=1, arms="out")], 330),
        "show":     ([f(eyes="happy", arms="up", mouth="open", tail=i) for i in range(2)], 240),
        "sentry":   ([f(pose="sit"), f(pose="sit", look=1), f(pose="sit", eyes="down", look=1), f(pose="sit", eyes="closed")], 1000),
        "guard":    ([f(pose="guard", eyes="wide", look=1), f(pose="guard", eyes="wide", look=1, dx=1)], 260),
        "tilt":     ([f(pose="tilt"), f(pose="tilt"), f(pose="tilt", eyes="closed"), f(pose="tilt")], 260),
        "puff":     ([f(pose="puff", eyes="happy", tail=i) for i in range(2)], 130),
        "glitch":   (broken, 75),
        "unglitch": (broken[::-1], 75),
        "glare":    ([f(eyes="angry", look=1), f(eyes="angry", look=1, tail=1)], 420),
        "wrath":    ([f(eyes="angry", arms="up", mouth="open", pose="puff", dx=(0, 1)[i], tail=i) for i in range(2)], 90),
    }
    if getattr(draw, "stern", False):           # no headphones, no jumping for joy: a nod has to do
        nod = [f(), f(dy=1, eyes="closed"), f(dy=1, eyes="closed"), f()]
        moves |= {
            "happy": (nod, 260),
            "sleep": ([f(pose="sit", eyes="closed"), f(pose="sit", eyes="closed", dy=1)], 1300),     # upright, never in a bed
            "love":  ([f(eyes="closed"), f(eyes="closed", tail=1)], 600),
            "joy":   ([f(pose="sit"), f(pose="sit", eyes="closed")], 260),
            "show":  ([f(arms="up", tail=i) for i in range(2)], 240),
            "run":   ([f(legs=LEGS[i], dy=i % 2, look=1, tail=i % 2) for i in range(4)], 85),
            "dance": (nod, 260), "strum": (nod, 260),      # they do neither
        }
    return moves


# ── small things that go with the pets ───────────────────────────────────────

def art(rows: str, colours: dict[str, str], outline: bool = True) -> Image.Image:
    lines = [ln for ln in rows.strip("\n").split("\n")]
    w = max(map(len, lines))
    im = Image.new("RGBA", (w, len(lines)))
    for y, ln in enumerate(lines):
        for x, ch in enumerate(ln):
            if ch in colours:
                im.putpixel((x, y), rgba(colours[ch]))
    return outlined(im) if outline else im


def yarn(frame: int) -> Image.Image:
    im = Image.new("RGBA", (12, 12))
    a = math.radians(frame * 45)
    for j in range(12):
        for i in range(12):
            x, y = i - 5.5, j - 5.5
            if math.hypot(x, y) > 5.9:
                continue
            u, v = x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a)
            im.putpixel((i, j), rgba(COPD if int(math.floor(u if v > 0 else v)) % 3 == 0 else COP))
    return outlined(im)


def props() -> dict[str, Image.Image]:
    berry = {"r": "#d8485a", "d": "#a12f44", "g": "#6fae5a", "w": "#ffd0d0"}
    out = {f"ball{i}": yarn(i) for i in range(8)}
    out["berry"] = art("...g....\n..ggg...\n.rrgrr..\nrwrrrrr.\nrrrrrrr.\nrrrrrdr.\n.rrrdr..\n..rrr...", berry)
    out["berry2"] = art("........\n........\n.rr.....\nrwrr....\nrrrrr...\nrrrrrdr.\n.rrrdr..\n..rrr...", berry)
    out["heart"] = art(".rr.rr.\nrwrrrrr\nrrrrrrr\n.rrrrr.\n..rrr..\n...r...", {"r": "#ee6a72", "w": "#ffd0d0"})
    out["note"] = art("..www\n..w.w\n..w..\n.ww..\nwww..\n.w...", {"w": W})
    out["zzz"] = art("wwww\n..w.\n.w..\nwwww", {"w": "#c9cad3"})
    out["anger"] = art("..r.r..\n..r.r..\nrrr.rrr\n.......\nrrr.rrr\n..r.r..\n..r.r..", {"r": "#ff4a3d"})
    out["star"] = art("..y..\n.yyy.\nyyyyy\n.yyy.\n..y..", {"y": "#ffd76a"})
    out["bang"] = art("ww\nww\nww\n..\nww", {"w": W})
    out["dust"] = art(".ww.\nwwww\n.ww.", {"w": "#9a9ca8"}, outline=False)
    out["cookie"] = art("..bbbb..\n.bbbdbb.\nbbdbbbbb\nbbbbbdbb\nbdbbbbbb\nbbbbdbbb\n.bdbbbb.\n..bbbb..", {"b": "#d9a066", "d": "#5a3620"})
    out["cookie2"] = art("........\n.bb.....\nbbdb....\nbbbbb...\nbdbbbb..\nbbbbdbbb\n.bdbbbb.\n..bbbb..", {"b": "#d9a066", "d": "#5a3620"})
    amber = {"y": "#ffd98a", "o": "#eda63a", "d": "#a9661c"}
    out["amber"] = art("...yy...\n..yyoo..\n.yyoooo.\n.yooood.\n.yooood.\n.ooooodd\n..oood..\n...dd...", amber)
    out["amber2"] = art("........\n........\n.y......\n.yo..o..\n.yoooo..\n.oooood.\n..oood..\n...dd...", amber)
    # Echo's sparks: letters nobody has read for a long time.
    for i, rows in enumerate(("y.y\nyyy\n.y.\n.y.\nyyy", "yyy\ny..\ny.y\n..y\nyyy", ".y.\nyyy\n.y.\ny.y\ny.y")):
        out[f"rune{i}"] = art(rows, {"y": "#ffc86a"})
        out[f"ember{i}"] = art(rows, {"y": "#ff5a36"})
    # What stays behind for a moment where Shade was: every other pixel of it.
    still = draw_shade(look=1)
    still = still.crop(still.getbbox())
    out["shadow"] = Image.new("RGBA", still.size)
    for y in range(still.height):
        for x in range(still.width):
            if (x + y) % 2 == 0 and still.getpixel((x, y))[3]:
                out["shadow"].putpixel((x, y), rgba("#4a4766"))
    out.update(toys())
    return out


LOGO = ["#############",
        "#.....#.....#",
        "#.###.#.###.#",
        "#.#...#...#.#",
        "#.#.#####.#.#",
        "#.#.#...#...#",
        "#.###...#.###",
        "#...#...#.#.#",
        "###.#####.#.#",
        "#.#.......#.#",
        "#.###.#.###.#",
        "#.....#.....#",
        "#############"]


def toys() -> dict[str, Image.Image]:
    """What the pet plays and works with; see pet/hobbies.py."""
    wood, woodd, red, blue, ok = "#b98552", "#86592f", "#d8485a", "#4f86c6", "#5fd38a"
    dark, panel, grey, steel, steeld = "#0b0b0b", "#1a1c24", "#8d91a3", "#9a9eb0", "#5a5f73"
    out: dict[str, Image.Image] = {}

    def paint(name: str, w: int, h: int, *rects, outline: bool = True) -> None:
        g = Grid(w, h)
        for r in rects:
            g.r(*r)
        out[name] = outlined(g.im) if outline else g.im

    def logo(x, y, c=W):
        """The Maze Linux logo (maze-branding), one pixel per wall."""
        return [(x + i, y + j, 1, 1, c) for j, row in enumerate(LOGO)
                for i, ch in enumerate(row) if ch == "#"]
    page, ink = "#f3ead8", "#c9b898"
    paint("book0", 16, 10, (0, 1, 16, 9, "#3f5f8f"), (7, 1, 2, 9, "#2f4870"), (3, 4, 3, 1, COP), (10, 4, 3, 1, COP), (3, 6, 3, 1, COP), (10, 6, 3, 1, COP))
    paint("book1", 16, 12, (0, 3, 16, 9, "#3f5f8f"), (1, 2, 6, 9, page), (9, 2, 6, 9, page), (7, 3, 2, 9, "#2f4870"),
          (8, 0, 4, 8, page), (9, 2, 2, 1, ink))
    paint("laptop", 23, 17, (1, 0, 21, 15, "#23252f"), *logo(5, 1), (0, 15, 23, 2, steel))
    paint("cup", 9, 7, (0, 0, 6, 7, blue), (0, 0, 6, 1, "#3a2418"), (5, 1, 1, 6, "#376297"), (6, 2, 2, 1, blue), (8, 3, 1, 1, blue), (6, 4, 2, 1, blue))
    paint("oil", 10, 9, (0, 3, 7, 6, "#c9553f"), (1, 2, 5, 1, "#8d3a2c"), (3, 0, 1, 2, steel), (0, 6, 7, 1, "#8d3a2c"), (7, 5, 1, 1, steel), (8, 3, 1, 2, steel), (9, 1, 1, 2, steel))
    for i in range(5):                          # the logo as a hologram, line by line
        n = (3, 6, 9, 13, 13)[i]
        paint(f"holo{i}", 19, 20, *[(x + 3, y, w, h, "#8ff0b8" if i < 4 else "#d5ffe5") for x, y, w, h, _ in logo(0, 0) if y >= 13 - n],
              *([(1, 13 - n, 17, 1, "#d5ffe5")] if i < 3 else []), (6, 15, 7, 1, "#4a9c6e"), (7, 17, 5, 1, "#4a9c6e"), (8, 19, 3, 1, "#4a9c6e"), outline=False)
    paint("pouffe", 26, 9, (1, 0, 24, 9, "#4c5268"), (0, 1, 26, 7, "#4c5268"), (1, 0, 24, 2, "#6a7190"), (0, 6, 26, 1, "#3a3f52"), (12, 2, 2, 7, "#434960"))
    paint("guitar", 23, 11, (0, 2, 7, 8, wood), (1, 1, 5, 10, wood), (6, 3, 6, 6, wood), (7, 2, 4, 8, wood), (6, 4, 3, 3, "#2b2e3b"),
          (2, 4, 1, 3, woodd), (12, 5, 8, 2, woodd), (20, 4, 3, 4, "#2b2e3b"), (3, 5, 17, 1, page))

    # A terminal, a line further in each picture; termx went wrong, termok is done.
    frame = [(0, 0, 28, 18, steeld), (1, 1, 26, 16, dark), (1, 1, 26, 2, panel), (2, 1, 1, 1, red), (4, 1, 1, 1, "#ffd76a"),
             (6, 1, 1, 1, ok), (12, 18, 4, 2, steeld), (8, 20, 12, 1, steel)]
    lines = [[(3, 4, 1, 1, COP), (5, 4, 9, 1, W)], [(3, 6, 2, 1, ok), (6, 6, 12, 1, grey)], [(3, 8, 2, 1, ok), (6, 8, 7, 1, grey), (14, 8, 5, 1, blue)],
             [(3, 10, 2, 1, ok), (6, 10, 16, 1, grey)], [(3, 12, 2, 1, ok), (6, 12, 9, 1, grey), (16, 12, 4, 1, blue)]]
    for i in range(6):
        paint(f"term{i}", 28, 21, *frame, *[r for ln in lines[:i] for r in ln], (3, 4 + 2 * i, 1, 1, COP), (5, 4 + 2 * i, 2, 1, W))
    paint("termx", 28, 21, *frame, *[r for ln in lines[:2] for r in ln], (3, 8, 2, 1, red), (6, 8, 17, 1, red), (3, 10, 2, 1, red), (6, 10, 10, 1, red),
          (21, 12, 1, 1, red), (23, 12, 1, 1, red), (22, 13, 1, 1, red), (21, 14, 1, 1, red), (23, 14, 1, 1, red))
    paint("termok", 28, 21, *frame, (9, 9, 2, 3, ok), (11, 11, 2, 3, ok), (13, 9, 2, 3, ok), (15, 7, 2, 3, ok), (17, 5, 2, 3, ok))
    paint("keyboard", 16, 4, (0, 0, 16, 4, steel), *[(x, 1, 1, 1, W) for x in range(2, 15, 2)], (4, 2, 8, 1, W))

    yel = "#ffd76a"
    ram = [(0, 1, 15, 5, "#2f8f5b"), (1, 6, 6, 1, yel), (8, 6, 6, 1, yel), *[(x, 2, 2, 3, dark) for x in (1, 4, 9, 12)]]
    paint("ram", 15, 7, *ram)
    paint("ram2", 15, 7, *ram, (8, 0, 7, 7, None), (8, 2, 1, 1, "#2f8f5b"), (8, 4, 1, 1, "#2f8f5b"))
    pile = [(1, 0, 3, 1, steel), (0, 1, 5, 9, "#2b2e3b"), (0, 1, 5, 3, COP), (1, 5, 1, 4, "#4a5168")]
    paint("cell", 5, 10, *pile)
    paint("cell2", 5, 10, *pile, (0, 0, 5, 5, None), (1, 4, 1, 1, "#2b2e3b"), (3, 4, 1, 1, "#2b2e3b"))
    fish = [(1, 2, 8, 3, "#7fb2dc"), (2, 1, 6, 5, "#7fb2dc"), (2, 4, 6, 1, "#d6e8f6"), (3, 5, 4, 1, "#d6e8f6"), (9, 2, 1, 3, "#5b8fc0"), (10, 1, 2, 5, "#5b8fc0"), (4, 0, 3, 1, "#5b8fc0"), (2, 2, 1, 1, dark)]
    paint("fish", 12, 7, *fish)
    paint("fish2", 12, 7, *fish, (0, 0, 6, 7, None), (5, 2, 1, 1, "#7fb2dc"), (5, 4, 1, 1, "#d6e8f6"))
    paint("duck", 12, 11, (5, 0, 5, 5, yel), (10, 2, 2, 2, COP), (8, 1, 1, 2, K), (1, 5, 10, 5, yel), (0, 4, 2, 3, yel), (2, 10, 7, 1, "#d9a93f"), (4, 6, 4, 2, "#e9bb4c"))
    paint("bulb", 7, 10, (1, 0, 5, 6, yel), (0, 1, 7, 4, yel), (2, 1, 2, 2, W), (2, 6, 3, 1, yel), (2, 7, 3, 2, steel), (3, 9, 1, 1, steeld))
    paint("what", 6, 9, (1, 0, 4, 1, W), (0, 1, 2, 2, W), (4, 1, 2, 3, W), (3, 4, 2, 1, W), (2, 5, 2, 1, W), (2, 7, 2, 2, W))
    say = [(1, 0, 15, 9, W), (0, 1, 17, 7, W), (4, 9, 3, 1, W), (4, 10, 1, 1, W)]
    paint("talk", 17, 11, *say, *[(x, 4, 2, 2, dark) for x in (3, 7, 11)])
    paint("code", 17, 11, *say, (5, 2, 1, 1, blue), (4, 3, 1, 1, blue), (3, 4, 1, 1, blue), (4, 5, 1, 1, blue), (5, 6, 1, 1, blue),
          (11, 2, 1, 1, blue), (12, 3, 1, 1, blue), (13, 4, 1, 1, blue), (12, 5, 1, 1, blue), (11, 6, 1, 1, blue), (9, 2, 1, 2, COPD), (8, 4, 1, 1, COPD), (7, 5, 1, 2, COPD))
    for i in range(2):
        paint(f"robot{i}", 14, 18, (6, 0, 2, 2, COP if i else ok), (7, 2, 1, 1, steel), (1, 3, 12, 8, "#c3c6d2"), (2, 4, 10, 6, dark),
              (4, 6 + i, 2, 2 - i, ok), (8, 6 + i, 2, 2 - i, ok), (0, 6, 1, 3, steeld), (13, 6, 1, 3, steeld), (3, 11, 8, 5, steel), (5, 13, 4, 1, dark), (3, 16, 3, 2, steeld), (8, 16, 3, 2, steeld))

    parcel = [(0, 5, 25, 18, wood), (0, 22, 25, 1, woodd), (23, 5, 2, 18, woodd), (4, 7, 15, 15, dark), *logo(5, 8)]
    paint("pkg0", 25, 23, *parcel, (0, 5, 25, 1, "#d6a46e"), (10, 5, 3, 2, page))
    paint("pkg1", 31, 23, *[(x + 3, y, w, h, c) for x, y, w, h, c in parcel], (4, 5, 23, 1, "#4a3018"), (0, 2, 5, 2, "#d6a46e"), (2, 4, 3, 1, "#d6a46e"),
          (26, 2, 5, 2, "#d6a46e"), (26, 4, 3, 1, "#d6a46e"))
    for i in range(9):
        paint(f"load{i}", 28, 6, (0, 0, 28, 6, steeld), (1, 1, 26, 4, dark), (2, 2, 3 * i, 2, ok))
    paint("check", 11, 9, (0, 4, 3, 3, ok), (2, 6, 3, 3, ok), (4, 4, 3, 3, ok), (6, 2, 3, 3, ok), (8, 0, 3, 3, ok))

    case = [(0, 0, 22, 20, steeld), (1, 1, 20, 18, steel), (2, 20, 4, 2, steeld), (16, 20, 4, 2, steeld)]
    door = [(3, 3, 16, 14, "#7d8296"), (4, 4, 14, 12, "#a9adbd"), (19, 5, 1, 2, dark), (19, 13, 1, 2, dark)]
    paint("safe0", 22, 22, *case, *door, (8, 7, 6, 6, dark), (9, 8, 4, 4, W), (10, 6, 2, 8, dark), (7, 9, 8, 2, dark), (10, 9, 2, 2, COP))
    paint("safe1", 22, 22, *case, *door, (8, 7, 6, 6, dark), (9, 8, 4, 4, W), (8, 7, 1, 1, COP), (13, 7, 1, 1, COP), (8, 12, 1, 1, COP), (13, 12, 1, 1, COP), (10, 9, 2, 2, COP))
    paint("safe2", 28, 22, *case, (3, 3, 16, 14, dark), (3, 10, 16, 1, steeld), (5, 7, 4, 3, blue), (11, 6, 3, 4, COP), (6, 13, 7, 4, page), (22, 2, 5, 16, "#a9adbd"), (24, 9, 2, 3, dark))
    paint("key", 10, 5, (0, 0, 5, 5, yel), (1, 1, 2, 3, None), (5, 2, 5, 1, yel), (7, 3, 1, 1, yel), (9, 3, 1, 1, yel))
    paint("lock", 9, 10, (2, 0, 5, 1, steel), (1, 1, 2, 4, steel), (6, 1, 2, 4, steel), (0, 4, 9, 6, ok), (4, 6, 1, 2, dark))

    for i in range(2):
        paint(f"pc{i}", 18, 22, (0, 0, 18, 22, steeld), (1, 1, 16, 20, "#2b2e3b"), (2, 2, 11, 12, "#2f7a55"), (4, 4, 5, 5, steel), (5, 5, 3, 3, dark),
              (10, 4, 1, 6, page), (12, 4, 1, 6, page), (3, 11, 8, 1, yel), (2, 16, 8, 4, steel), (4, 17, 4, 2, dark),
              (14, 3, 2, 1, ok if i else red), (15, 5, 1, 1, ok if i else steeld))
    paint("driver", 11, 3, (0, 0, 5, 3, COP), (5, 1, 6, 1, W))

    # The labyrinth on a board, and the way through it.
    walls = ["#############",
             "#.....#.....#",
             "#.###.#.###.#",
             "#.#...#.#...#",
             "#.#.###.#.###",
             "#.#.....#...#",
             "#.#########.#",
             "#...........#",
             "#############"]
    way = [(11, 0), (11, 1), (10, 1), (9, 1), (8, 1), (7, 1), (7, 2), (7, 3), (7, 4), (7, 5), (6, 5), (5, 5), (4, 5), (3, 5), (3, 4), (3, 3), (4, 3), (5, 3),
           (5, 2), (5, 1), (4, 1), (3, 1), (2, 1), (1, 1), (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7), (1, 8)]
    for i in range(6):
        n = round(len(way) * i / 5)
        paint(f"map{i}", 28, 23, (0, 0, 28, 20, woodd), (1, 1, 26, 18, page),
              *[(1 + 2 * x, 1 + 2 * y, 2, 2, "#3a3f52") for y, row in enumerate(walls) for x, ch in enumerate(row) if ch == "#" and (x, y) not in (way[0], way[-1])],
              *[(1 + 2 * x, 1 + 2 * y, 2, 2, COP) for x, y in way[:n]], (5, 20, 2, 3, wood), (21, 20, 2, 3, wood))

    for i in range(2):
        paint(f"bug{i}", 11, 7, (1, 1, 7, 4, red), (2, 0, 5, 1, red), (4, 0, 1, 5, "#7c2233"), (8, 1, 2, 3, K), (10, 0, 1, 1, K), (2, 2, 1, 1, K), (6, 2, 1, 1, K),
              *[(x + (i if k % 2 else -i), 5, 1, 2, K) for k, x in enumerate((2, 4, 6, 8))])
    paint("jar", 13, 13, (2, 0, 9, 2, COP), (1, 2, 11, 11, "#a9d8f0"), (2, 3, 9, 9, "#5b8aa3"), (3, 7, 6, 4, red), (5, 7, 1, 4, "#7c2233"), (9, 8, 1, 2, K), (3, 11, 1, 1, K), (7, 11, 1, 1, K), (2, 3, 1, 5, W))
    for i in range(2):
        paint(f"battery{i}", 18, 9, (0, 0, 16, 9, W), (1, 1, 14, 7, dark), (16, 3, 2, 3, W), *([(2, 2, 3, 5, red)] if i else []))
    paint("box", 30, 18, (0, 0, 30, 18, wood), (0, 0, 30, 1, "#d6a46e"), (28, 1, 2, 17, woodd), (0, 17, 30, 1, woodd), (7, 1, 15, 15, dark), *logo(8, 2))
    # For the three grave ones; see pet/stern.py.
    blade = [(3, 4, 3, 6, steeld), (1, 3, 2, 8, steel), (0, 2, 1, 10, W)]
    paint("axe", 13, 22, (6, 0, 1, 22, wood), *blade, *[(13 - x - w, y, w, h, c) for x, y, w, h, c in blade], (5, 5, 3, 4, "#4c5268"), (6, 6, 1, 2, COP), (6, 19, 1, 3, woodd))
    out["axeh"] = out["axe"].rotate(-90, expand=True)
    paint("block", 13, 9, (0, 0, 13, 9, "#6a7190"), (0, 0, 13, 1, "#98a0b8"), (0, 8, 13, 1, "#434960"), (12, 1, 1, 8, "#4c5268"), (3, 3, 4, 1, "#5a6078"), (8, 6, 2, 1, "#5a6078"))
    cyan, dim, night = "#60ebf4", "#1f5663", "#14131d"
    paint("print", 6, 2, (0, 0, 2, 2, "#8a86b8"), (4, 0, 2, 2, "#8a86b8"), outline=False)
    for i, c in enumerate((dim, cyan)):                 # a relay on the way through Tor
        paint(f"relay{i}", 9, 9, (2, 0, 5, 9, c), (0, 2, 9, 5, c), (1, 1, 7, 7, c), (2, 2, 5, 5, night), (3, 3, 3, 3, c), (4, 4, 1, 1, night if i else c))
    paint("bit", 3, 3, (0, 0, 3, 3, cyan), (1, 1, 1, 1, W), outline=False)
    for i in range(4):                                  # unreadable, and different every time
        paint(f"cipher{i}", 23, 9, (0, 0, 23, 9, night), *[(2 + 4 * n + x, 2 + y, 1, 1, cyan if (n + i) % 3 else "#3aa3b2")
              for n in range(5) for y in range(5) for x in range(3) if (n * 7 + i * 5 + y * 3 + x * x * (i + 2) + y * x) % 5 < 3])
    leather, gold = "#5a2f2a", "#d79a32"
    paint("tome0", 17, 11, (0, 1, 17, 10, leather), (8, 1, 1, 10, "#3f1f1c"), (0, 1, 2, 2, gold), (15, 1, 2, 2, gold), (0, 9, 2, 2, gold), (15, 9, 2, 2, gold), (3, 4, 3, 3, gold), (11, 4, 3, 3, gold))
    paint("tome1", 17, 13, (0, 3, 17, 10, leather), (1, 2, 7, 9, page), (9, 2, 7, 9, page), (8, 3, 1, 10, "#3f1f1c"), (8, 0, 5, 8, page), (9, 2, 3, 1, ink))
    chest = [(0, 7, 22, 11, "#4a3a34"), (0, 7, 22, 1, "#6a544a"), (0, 16, 22, 2, "#33272a"), (3, 7, 2, 11, steeld), (17, 7, 2, 11, steeld)]
    paint("chest0", 22, 18, *chest, (1, 0, 20, 5, "#4a3a34"), (1, 0, 20, 1, "#6a544a"), (3, 5, 16, 2, dark), (6, 4, 4, 3, page), (12, 4, 3, 3, blue))
    shut = [*chest, (0, 3, 22, 4, "#5a463d"), (1, 2, 20, 1, "#6a544a"), (3, 2, 2, 5, steeld), (17, 2, 2, 5, steeld)]
    paint("chest1", 22, 18, *shut, (9, 6, 4, 5, steel), (10, 8, 2, 2, dark))
    paint("chest2", 22, 18, *shut, (8, 5, 6, 7, gold), (9, 6, 4, 5, "#3a2418"), (10, 7, 2, 1, "#fdd67f"), (10, 9, 2, 1, "#fdd67f"))
    stone, stonel, stoned = "#6a7190", "#98a0b8", "#434960"
    fire, ember, glow = "#ff9a3c", "#e2552a", "#ffe08a"
    for i in range(4):                                  # the gate, coming down
        bars = 2 + 6 * i
        paint(f"gate{i}", 26, 28, *[(x, 4, 2, bars, steeld) for x in (6, 10, 14, 18)], *[(5, y, 16, 1, steel) for y in range(4, 4 + bars, 5)],
              *[(x, 4 + bars, 1, 1, steel) for x in (6, 10, 14, 18)],
              (0, 0, 5, 28, stone), (21, 0, 5, 28, stone), (0, 0, 26, 5, stone), (0, 0, 26, 1, stonel), (0, 9, 5, 1, stoned), (0, 18, 5, 1, stoned),
              (21, 13, 5, 1, stoned), (21, 22, 5, 1, stoned), (12, 1, 2, 4, stoned))
    paint("anvil", 20, 12, (0, 0, 18, 4, steeld), (0, 0, 18, 1, steel), (17, 1, 3, 2, steeld), (6, 4, 7, 4, "#454a5c"), (3, 8, 13, 4, steeld), (3, 11, 13, 1, "#3b4050"))
    paint("hot", 11, 2, (0, 0, 11, 2, fire), (2, 0, 6, 1, glow), outline=False)
    paint("hammer0", 9, 13, (4, 4, 1, 9, wood), (0, 0, 9, 5, steeld), (0, 0, 9, 1, steel), (4, 11, 1, 2, woodd))
    out["hammer1"] = out["hammer0"].rotate(-90, expand=True)
    disc = [(0, 0, 5, 11, stone), (0, 0, 5, 1, stonel), (0, 10, 5, 1, stoned), (1, 4, 2, 3, stoned)]
    paint("bar", 38, 11, (4, 5, 30, 1, steel), *disc, *[(x + 33, y, w, h, c) for x, y, w, h, c in disc])
    for n, c, sign in (("good", ok, ((3, 5, 1, 1), (4, 6, 1, 1), (5, 5, 1, 1), (6, 4, 1, 1), (7, 3, 1, 1))),
                       ("bad", "#e8453c", ((3, 3, 1, 1), (7, 3, 1, 1), (4, 4, 1, 1), (6, 4, 1, 1), (5, 5, 1, 1), (4, 6, 1, 1), (6, 6, 1, 1), (3, 7, 1, 1), (7, 7, 1, 1)))):
        paint(f"packet_{n}", 11, 11, (0, 0, 11, 11, "#20242f"), (0, 0, 11, 1, c), (0, 10, 11, 1, c), (0, 0, 1, 11, c), (10, 0, 1, 11, c), *[(*r, c) for r in sign])
    stand = [(4, 9, 2, 19, "#454a5c"), (1, 26, 8, 2, steeld), (2, 7, 6, 3, steeld)]
    paint("torch0", 10, 28, *stand)
    paint("torch1", 10, 28, *stand, (3, 3, 4, 4, ember), (4, 1, 2, 4, fire), (4, 4, 2, 2, glow))
    paint("torch2", 10, 28, *stand, (2, 4, 5, 3, ember), (3, 2, 3, 4, fire), (6, 0, 1, 2, ember), (4, 4, 2, 2, glow))
    eyeball = [(0, 2, 15, 9, "#c9cedb"), (0, 2, 15, 1, W), (0, 10, 15, 1, "#8d93a6"), (3, 11, 9, 3, steeld), (2, 3, 9, 7, "#1a1c24")]
    paint("cam0", 16, 14, *eyeball, (3, 4, 6, 5, "#7c1f1f"), (4, 5, 4, 3, "#ff4a3d"), (4, 5, 1, 1, W), (13, 4, 1, 1, "#ff4a3d"))
    paint("cam1", 16, 14, *eyeball, (3, 6, 6, 1, "#3c4050"), (13, 4, 1, 1, "#3c4050"))
    bin_ = [(0, 8, 20, 14, "#2b2f3d"), (0, 8, 20, 4, "#454b60"), (2, 9, 16, 1, "#14131d"), (16, 13, 2, 1, cyan), (0, 21, 20, 1, "#1d202b")]
    for i in range(4):                                  # paper in at the top, strips at the bottom
        paint(f"shred{i}", 20, 22, *([(5, 2 * i, 10, 9 - 2 * i, page), (7, 2 * i + 2, 6, 1, ink)] if i < 3 else []), *bin_,
              *[(3 + 3 * n, 14, 1, 2 * i + (n % 2) * (i > 0), page) for n in range(5) if i])
    for i in range(2):                                  # a way through the dark
        paint(f"portal{i}", 14, 34, (4, 0, 6, 34, dim), (2, 2, 10, 30, dim), (0, 7, 14, 20, dim), (4, 1, 6, 32, cyan), (2, 4, 10, 26, cyan), (1, 8, 12, 18, cyan),
              (4, 3, 6, 28, night), (3, 6, 8, 22, night), *[((5, 8)[(n + i) % 2], 6 + 5 * n, 2, 1, dim) for n in range(5)])
    lines = [(3, 3, 8, 1, ink), (3, 5, 6, 1, ink), (3, 7, 8, 1, ink), (3, 9, 5, 1, ink)]
    paint("note0", 14, 13, (0, 0, 14, 13, page), *lines)
    paint("note1", 14, 13, (0, 4, 14, 9, page), (3, 7, 8, 1, ink), (3, 9, 5, 1, ink), (0, 3, 14, 2, "#3a2a22"), (1, 1, 3, 2, ember), (6, 0, 2, 3, fire), (10, 1, 3, 2, ember), (6, 2, 2, 1, glow))
    paint("note2", 14, 13, (1, 9, 11, 4, page), (1, 8, 11, 2, "#3a2a22"), (2, 6, 3, 2, ember), (6, 4, 3, 4, fire), (7, 6, 1, 2, glow), (10, 7, 2, 1, ember))
    paint("note3", 14, 13, (3, 11, 3, 1, "#3a2a22"), (7, 12, 4, 1, "#3a2a22"), (5, 9, 1, 1, ember), (9, 10, 1, 1, ember), outline=False)
    amber, amberd = "#fdc65f", "#6b4a1e"
    nodes = ((2, 3), (2, 10), (2, 17), (12, 0), (12, 7), (12, 14), (12, 21), (22, 6), (22, 14))
    for i in range(4):                                  # a thought running through a small network
        layer = lambda x: (x - 2) // 10
        wires = [(ax + 3 + k, round(ay + 1 + (by - ay) * k / 7), 1, 1, amberd if layer(ax) != i - 1 else "#c98a35")
                 for ax, ay in nodes for bx, by in nodes if bx - ax == 10 for k in range(8)]
        paint(f"mind{i}", 27, 25, *wires, *[(x, y, 3, 3, amber if layer(x) < i else amberd) for x, y in nodes])
    disk = [(0, 0, 13, 18, "#3a3f52"), (0, 0, 13, 1, steeld), (0, 17, 13, 1, "#23262f"), (2, 14, 6, 1, steeld)]
    for i in range(5):
        paint(f"disk{i}", 13, 18, *disk, (2, 3, 9, 9, "#14131d"), *[(3 + 4 * (n % 2), 8 - 4 * (n // 2), 3, 3, amber) for n in range(i)], (10, 14, 1, 1, ok if i == 4 else amber))
    paint("cube", 4, 4, (0, 0, 4, 4, amber), (0, 0, 4, 1, glow))
    for i in range(4):                                  # the chronicle, line by line
        paint(f"scroll{i}", 18, 15, (1, 1, 16, 13, page), (0, 0, 18, 2, "#d9c9a4"), (0, 13, 18, 2, "#d9c9a4"), (0, 0, 1, 2, "#a08a5c"), (17, 0, 1, 2, "#a08a5c"), (0, 13, 1, 2, "#a08a5c"), (17, 13, 1, 2, "#a08a5c"),
              *[(3, 4 + 3 * n, (12, 9, 11)[n], 1, "#6d5a3a") for n in range(i)])
    paint("quill", 7, 9, (0, 7, 1, 2, "#3a3f52"), (1, 5, 1, 2, W), (2, 3, 2, 2, W), (3, 1, 3, 2, W), (5, 0, 2, 2, "#c9cedb"))
    for i in range(4):
        up, down = 3 - i, i
        paint(f"glass{i}", 13, 19, (0, 0, 13, 2, wood), (0, 17, 13, 2, wood), (2, 2, 9, 5, "#3b4356"), (3, 7, 7, 1, "#3b4356"), (5, 8, 3, 3, "#3b4356"), (3, 11, 7, 1, "#3b4356"), (2, 12, 9, 5, "#3b4356"),
              *([(3, 7 - up, 7, up, amber)] if up else []), *([(6, 8, 1, 6, amber)] if 0 < i < 3 else []), *([(3, 17 - down, 7, down, amber)] if down else []))
    for n, c in (("doc0", None), ("doc1", ok), ("doc2", "#e8453c")):
        paint(n, 11, 14, (0, 0, 11, 14, page), (8, 0, 3, 3, ink), (2, 3, 5, 1, ink), (2, 5, 7, 1, ink), (2, 7, 6, 1, ink), *([(3, 9, 5, 4, c), (4, 10, 3, 2, W if c == ok else "#7c1f1f")] if c else []))
    paint("beam", 13, 1, (0, 0, 13, 1, amber), outline=False)
    # The three stones of Echo's trial, dark and lit.
    big = ("y.y\nyyy\n.y.\n.y.\nyyy", "yyy\ny..\ny.y\n..y\nyyy", ".y.\nyyy\n.y.\ny.y\ny.y")
    for i, rows in enumerate(big):
        cells = [(x, y) for y, row in enumerate(rows.split("\n")) for x, ch in enumerate(row) if ch == "y"]
        for n, ground, c in (("stone", "#2c2e3a", "#8a6a3a"), ("lit", "#6b4a1e", "#ffe6a0"), ("wrong", "#5a1c1a", "#ff6a55")):
            paint(f"{n}{i}", 12, 14, (1, 0, 10, 14, ground), (0, 1, 12, 12, ground), (1, 0, 10, 1, "#434658" if n == "stone" else c), *[(3 + 2 * x, 2 + 2 * y, 2, 2, c) for x, y in cells])
    out["plane0"] = art("ww..........\nwwwww.......\nswwwwwww....\n.sswwwwwwww.\n..ssssssswww\n....sss.....", {"w": W, "s": "#b6bac8"})
    out["plane1"] = art("w...........\nwwww........\nswwwwwww....\n.sswwwwwwww.\n..ssssssswww\n...sss......", {"w": W, "s": "#b6bac8"})
    out["spark"] = art("..y..\n..w..\nywwwy\n..w..\n..y..", {"w": W, "y": yel}, outline=False)
    return out


draw_penguin.outline = rgba("#5a6480")      # a light edge: it is black, and so are many wallpapers
draw_penguin.size = draw_robot.size = 0.75    # as tall as the others: a block is 1.5 pixels
draw_minotaur_angry = partial(draw_minotaur, angry=True)
draw_minotaur_angry.chin = 22
draw_shade.outline = draw_shade_veiled.outline = draw_shade_angry.outline = rgba("#4a4960")      # so are they
draw_echo.outline = draw_echo_lit.outline = draw_echo_angry.outline = rgba("#4b4950")
# In bed: how far down the head goes, in pixels of the drawing.
draw_penguin.chin, draw_robot.chin, draw_mino.chin, draw_minotaur.chin = 24, 21, 18, 22
for d in (draw_shade, draw_shade_veiled, draw_shade_angry, draw_echo, draw_echo_lit, draw_echo_angry):
    d.chin, d.stern = 18, True
draw_minotaur.stern = draw_minotaur_angry.stern = True
PETS = {"penguin": draw_penguin, "robot": draw_robot, "mino": draw_mino, "minotaur": draw_minotaur,
        "shade": draw_shade, "echo": draw_echo}
# How a pet looks while something is going on; see Pet.guise in pet/brain.py.
GUISES = {"shade_veiled": draw_shade_veiled, "echo_lit": draw_echo_lit,
          "minotaur_angry": draw_minotaur_angry, "shade_angry": draw_shade_angry, "echo_angry": draw_echo_angry}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest: dict = {"cell": [CELL_W, CELL_H], "dense": DENSE, "animations": {}, "pets": list(PETS), "guises": list(GUISES), "props": {}}
    for name, draw in (PETS | GUISES).items():
        anims = animations(draw)
        cols = max(len(frames) for frames, _ in anims.values())
        sheet = Image.new("RGBA", (cols * CELL_W * DENSE, len(anims) * CELL_H * DENSE))
        for row, (anim, (frames, ms)) in enumerate(anims.items()):
            manifest["animations"][anim] = {"row": row, "frames": len(frames), "ms": ms}
            for col, im in enumerate(frames):
                sheet.paste(im, (col * CELL_W * DENSE, row * CELL_H * DENSE))
        sheet.save(OUT / f"{name}.png", optimize=True)
    x, items = 0, props()
    strip = Image.new("RGBA", (sum(i.width for i in items.values()), max(i.height for i in items.values())))
    for name, im in items.items():
        strip.paste(im, (x, 0))
        manifest["props"][name] = [x, 0, im.width, im.height]
        x += im.width
    strip.save(OUT / "props.png", optimize=True)
    (OUT / "pets.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {len(PETS)} pets, {len(manifest['animations'])} animations each, to {OUT}")


if __name__ == "__main__":
    main()
