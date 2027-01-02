"""Daylight scenery, sprite atlas and building pieces for the play view."""

from math import pi, sin
from random import Random

import pygame as pg

from game import settings
from game.vision.hand_tracker import CameraFrame

INK = "#231809"
CREAM = "#fffcc7"
GOLD = "#ffcb19"
MINT = "#a8e333"

HAND_PATHS = (
    (0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (9, 10, 11, 12),
    (13, 14, 15, 16), (17, 18, 19, 20), (5, 9, 13, 17, 0),
)


def hd(point):
    """Map logical game coordinates to pixels in the Full HD layers."""
    scale = settings.RENDER_SIZE[0] / settings.WINDOW_SIZE[0]
    return tuple(round(value * scale) for value in point)


def camera_background(frame: CameraFrame) -> pg.Surface:
    """Compose a single mirrored frame behind the game, never onto the camera buffer."""
    source = pg.image.frombuffer(frame.rgb, frame.size, "RGB")
    view = pg.Surface(frame.size)
    view.blit(source, (0, 0))
    if frame.joints:
        joints = [hd(joint) for joint in frame.joints]
        for path in HAND_PATHS:
            points = [joints[index] for index in path]
            pg.draw.lines(view, "#48515d", False, points, 4)
            pg.draw.aalines(view, "white", False, points)
        for joint in joints:
            pg.draw.circle(view, "#48515d", joint, 6)
            pg.draw.circle(view, "white", joint, 4)

    width, height = frame.size
    ground = hd((0, settings.GROUND_Y))[1]
    floor = pg.Surface((width, height-ground), pg.SRCALPHA)
    floor.fill((12, 17, 29, 78))
    pg.draw.line(floor, (255, 255, 255, 205), (0, 1), (width, 1), 3)
    view.blit(floor, (0, ground))
    return view


def font(size):
    return pg.font.Font(settings.FONT_PATH, size)


def characters():
    """Crop the six transparent cells and scale once at scene creation."""
    atlas = pg.image.load(settings.CHARACTERS_PATH)
    side = atlas.get_width() // 3
    sprites = []
    for i in range(6):
        cell = atlas.subsurface((i % 3 * side, i // 3 * side, side, side))
        sprites.append(cell.subsurface(cell.get_bounding_rect(128)))
    return sprites


def fit(sprite, width):
    size = (width, round(sprite.get_height() * width / sprite.get_width()))
    return pg.transform.smoothscale(sprite, size)


def armed_bomb(sprite, age):
    """Lower the brows first, then heat the face without tinting the cached sprite."""
    bird = sprite.copy()
    w, h = bird.get_size()
    scowl = min(1, age / settings.BOMB_SCOWL_STEPS)
    heat = max(0, (age - settings.BOMB_SCOWL_STEPS)
               / (settings.BOMB_FUSE_STEPS - settings.BOMB_SCOWL_STEPS))
    if heat:
        pulse = sin(2 * pi * (3 * heat + 4 * heat**2))
        tint = pg.Surface((w, h))
        pg.draw.ellipse(tint, (round(heat * (217 + 22 * pulse)), 0, 0),
                        (round(.03*w), round(.27*h), round(.91*w), round(.70*h)))
        bird.blit(tint, (0, 0), special_flags=pg.BLEND_RGB_ADD)
    # Match the two brow roots on the original, right-facing black sprite.
    for x, y, end_x in ((.32, .37, .67), (.94, .41, .78)):
        start = (round(w*x), round(h*(y - .035*scowl)))
        end = (round(w*end_x), round(h*(.46 + .04*scowl)))
        pg.draw.line(bird, "#260e12", start, end, round(w*.115))
        pg.draw.line(bird, "#ff9221", start, end, round(w*.065))
    for x in (.61, .86):
        pg.draw.circle(bird, "#140b13", (round(w*x), round(h*.512)), max(2, round(w*.053)))
    return bird


def landscape():
    """Draw in two-times resolution for smooth edges, then cache the whole meadow."""
    width, height = settings.WINDOW_SIZE
    ground = settings.GROUND_Y
    rng = Random(settings.SCENERY_SEED)
    sky = pg.Surface((width * 2, height * 2))

    def ellipse(color, x, y, rx, ry):
        pg.draw.ellipse(sky, color, ((x-rx)*2, (y-ry)*2, rx*4, ry*4))

    def polygon(color, points):
        pg.draw.polygon(sky, color, [(x*2, y*2) for x, y in points])

    def ridge(color, curve, step=4):
        edge = [(x, curve(x)) for x in range(0, width + step, step)]
        polygon(color, [(0, height), *edge, (width, height)])

    def stem(color, x, y, h, lean):
        polygon(color, [(x-4, y), (x-2, y-h*.62), (x+lean*.4, y-h*.9),
                        (x+lean, y-h), (x+lean+2, y-h+3), (x+lean*.4+3, y-h*.85),
                        (x+3, y-h*.54), (x+6, y)])
        polygon(color, [(x, y-h*.32), (x-10, y-h*.57), (x-29, y-h*.65),
                        (x-28, y-h*.69), (x-9, y-h*.63), (x+2, y-h*.48)])
        ellipse(color, x+lean, y-h, h*.14, h*.16)
        ellipse(color, x-29, y-h*.65, h*.13, h*.14)

    # Gradient sky and the low, continuous cloud bank.
    palette = [(0, "#88c9e9"), (207, "#93cfed"), (304, "#b3dff6"),
               (429, "#d6f4ff"), (560, "#f4fcfc")]
    for (top, a), (bottom, b) in zip(palette, palette[1:]):
        for y in range(top*2, bottom*2):
            color = pg.Color(a).lerp(b, (y/2-top)/(bottom-top))
            pg.draw.line(sky, color, (0, y), (width*2, y))
    for i, color in enumerate(("#a2d8f1", "#b3e0f7")):
        y = 201 + i*23
        edge = [(x, y+6*sin(x/87)+4*sin(x/34)) for x in range(0, width+1, 8)]
        polygon(color, [*edge, (width, y+35), (0, y+35)])
    clouds = [(x, rng.randint(27, 62), rng.randrange(4)) for x in range(-20, width+50, 43)]
    for color, base in (("#acd7ef", 318), ("#e7f8ff", 307)):
        pg.draw.rect(sky, color, (0, (base-26)*2, width*2, 51))
        for x, r, offset in clouds:
            ellipse(color, x, base-r*.46+offset, r*.81, r*.60)

    ridge("#d9e6f5", lambda x: 547+5*sin(x/77)+4*sin(x/29))
    ridge("#badddd", lambda x: 580+19*sin(x/118)+11*sin(x/70))
    ridge("#97bfce", lambda x: 607+26*sin(x/89)+7*sin(x/47))
    stem("#9ebfcd", 335, 639, 86, -22)
    stem("#97bccc", 662, 601, 101, 18)
    stem("#94bbcb", 1220, 612, 70, -14)
    for x, y, radius in [(15, 660, 52), (128, 658, 78), (240, 649, 84),
                         (446, 653, 62), (580, 666, 96), (760, 666, 59),
                         (936, 650, 68), (1135, 654, 80), (1285, 660, 84)]:
        for i in range(7):
            dx = (i-3)*radius*.32
            r = radius*rng.uniform(.32, .54)
            cy = y - radius*.55 + abs(dx)*.52
            ellipse("#b8d938", x+dx, cy, r, r*1.19)
            ellipse("#90bb33", x+dx+5, cy+12, r, r*1.05)
        for i in range(7):
            dx = (i-3)*radius*.34
            r = radius*rng.uniform(.28, .46)
            ellipse("#739c23", x+dx, y-radius*.31+abs(dx)*.38, r, r*1.1)

    # Separate turf ledges leave the flight path open between the two banks.
    for left, right in ((72, 293), (760, 1241)):
        pg.draw.rect(sky, "#1a1a09", (left*2, ground*2, (right-left)*2, 65), border_radius=10)
        for x in range(left+8, right-6, 8):
            ellipse("#2d340b", x, ground+11, 8, rng.randint(5, 10))
            ellipse("#161c05", x, ground+6, 8, 6)
    for x in range(0, width, 7):
        h = rng.randrange(3, 16)
        polygon("#415300", [(x, 665), (x-4, 662-h), (x+6, 664)])
    for color, top, rough in [("#262015", 665, 2), ("#422f22", 681, 4),
                              ("#271c15", 700, 5), ("#493324", 711, 3)]:
        ridge(color, lambda x: top+rough*sin(x/49)+rng.uniform(-1, 1), 11)
    for x in range(0, width, 5):
        polygon("#6b7222", [(x, 659), (x+1, 664+rng.randrange(5, 17)), (x+7, 660)])
    for x in range(0, width, 3):
        y = 660 + 2*sin(x/33) + 1.6*sin(x/11)
        ellipse("#84921c", x, y+3, 7, 5)
        ellipse("#c9d732", x, y, 7, 3.5)
        ellipse("#f2f590", x, y-2, 6, 1.3)
    return pg.transform.smoothscale(sky, settings.RENDER_SIZE)


def slingshot():
    """Carved fork centered on the launch point, with the handle on the turf."""
    image = pg.Surface((160, 292), pg.SRCALPHA)
    brown = "#45200c"
    outline = [(8, 7), (33, 5), (36, 75), (42, 102), (65, 142), (81, 161),
               (99, 140), (115, 99), (121, 63), (122, 10), (147, 9),
               (146, 70), (138, 105), (122, 140), (94, 188), (96, 285),
               (69, 285), (68, 187), (40, 146), (21, 100)]
    pg.draw.polygon(image, "#ac682e", outline)
    pg.draw.polygon(image, brown, outline, 4)
    pg.draw.lines(image, "#e2a658", False,
                  [(16, 9), (23, 85), (48, 139), (76, 183), (78, 278)], 6)
    pg.draw.lines(image, "#e5a45c", False, [(130, 11), (127, 82), (115, 120), (91, 165)], 5)
    pg.draw.lines(image, "#74411c", False, [(142, 44), (133, 100), (116, 137), (89, 188), (90, 281)], 5)
    pg.draw.ellipse(image, "#774216", (78, 217, 7, 20))
    for x, y in ((7, 5), (121, 8)):
        pg.draw.ellipse(image, brown, (x, y-3, 28, 11))
        pg.draw.ellipse(image, "#ffe59f", (x+3, y, 22, 5))
        pg.draw.rect(image, "#462014", (x+1, 32, 31, 31), border_radius=5)
        pg.draw.line(image, "#753722", (x+3, 38), (x+27, 38), 4)
    return pg.transform.smoothscale(image, hd((80, 146)))


def beam(block, damaged):
    """Use the collider's dimensions for every rotated game piece."""
    w, h = round(block.w), round(block.h)
    vertical = w < h
    if vertical:
        w, h = h, w
    sprite = pg.Surface((w*2, h*2), pg.SRCALPHA)
    rect = sprite.get_rect()
    if block.finish in ("left_cap", "right_cap", "stone"):
        tri = [(2, 2), (2, 2*h-3), (2*w-3, 2*h-3)]
        pg.draw.polygon(sprite, "#b4afad", tri)
        pg.draw.polygon(sprite, "#545150", tri, 4)
        pg.draw.lines(sprite, "#e0dcd6", False, [(7, 18), (7, 2*h-9), (21, 2*h-9)], 5)
        pg.draw.polygon(sprite, "#8f8b89", [(w, 2*h-6), (w+23, 2*h-14), (2*w-12, 2*h-6)])
        if block.finish == "stone":
            sprite.blit(pg.transform.rotate(sprite, 180), (0, 0))
        if block.finish == "right_cap":
            sprite = pg.transform.flip(sprite, True, False)
    elif block.finish == "ice":
        sprite.fill("#57aada")
        sprite.fill("#dbfdff", rect.inflate(-4, -4))
        sprite.fill("#80d5ff", rect.inflate(-8, -8))
        for x in (14, 24, w+7):
            pg.draw.polygon(sprite, "#c5efff", [(x, 2*h-5), (x+13, 4), (x+21, 4), (x+8, 2*h-5)])
        pg.draw.line(sprite, "#479eed", (7, 2*h-6), (2*w-7, 2*h-6), 2)
    elif block.finish == "metal":
        pg.draw.rect(sprite, "#26323d", rect, border_radius=5)
        pg.draw.rect(sprite, "#5d7388", rect.inflate(-6, -6), border_radius=4)
        pg.draw.line(sprite, "#a9bfd1", (7, 6), (2*w-8, 6), 3)
        for x in range(14, 2*w-8, 44):
            pg.draw.circle(sprite, "#26323d", (x, h+1), 5)
            pg.draw.circle(sprite, "#d3e0ea", (x-1, h), 3)
    else:
        pg.draw.rect(sprite, "#6f370a", rect, border_radius=4)
        pg.draw.rect(sprite, "#bf6a12", rect.inflate(-4, -4), border_radius=3)
        pg.draw.rect(sprite, "#ec9823", (3, 3, 2*w-6, 2*h-10), border_radius=3)
        pg.draw.line(sprite, "#ffda71", (4, 4), (2*w-6, 4), 3)
        pg.draw.line(sprite, "#fff497", (4, 6), (4, 2*h-6), 2)
        pg.draw.polygon(sprite, "#ffc24c", [(9, 7), (w, 8), (2*w-10, 7), (w-8, 13)])
        pg.draw.lines(sprite, "#d47d15", False, [(10, h+3), (w, h), (2*w-8, h+3)], 2)
        pg.draw.ellipse(sprite, "#db7f1f", (w//2, h, 18, 5), 2)
    if damaged:
        pg.draw.lines(sprite, INK, False, [(w, 1), (w+8, h-3), (w-6, h+4), (w+2, 2*h)], 4)
    sprite = pg.transform.smoothscale(sprite, hd((w, h)))
    return pg.transform.rotate(sprite, 90) if vertical else sprite
