"""Cache the skyline, textured asphalt, soft light pools and car sprite sizes."""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pygame as pg

ASSETS = Path(__file__).resolve().parents[2] / "assets"


def backdrops(width, height, horizon):
    atlas = pg.image.load(ASSETS / "horizon.png").convert()
    w, h = atlas.get_size()
    frames = []
    for night in (False, True):
        source = atlas.subsurface((0, h//2 * int(night) + 2, w, h//2 - 4))
        sky = pg.transform.smoothscale(source, (width, round(horizon / .76)))
        frame = pg.Surface((width, height)).convert()
        frame.blit(sky, (0, 0))
        water = sky.subsurface((0, sky.get_height()-16, width, 16))
        frame.blit(pg.transform.smoothscale(water, (width, height-sky.get_height())), (0, sky.get_height()))
        frames.append(frame)
    return frames


def asphalt(width, height, night):
    """Static grain under projected moving paint, tyre wear and expansion joints."""
    rng = np.random.default_rng(11)
    y = np.linspace(0, 1, height)[None, :, None]
    x = np.linspace(-1, 1, width)[:, None, None]
    grain = rng.normal(size=(width, height, 1)) * (1 + 5*y)
    base = np.array([36,38,44] if night else [66,66,71])
    fog = np.array([43,49,62] if night else [94,71,53]) * np.exp(-12*y)
    reflection = (1 - abs(x))**4 * np.array([28,22,15] if night else [69,45,24])
    pixels = base + fog + reflection + grain
    return pg.surfarray.make_surface(np.clip(pixels, 0, 255).astype('uint8')).convert()


@lru_cache(96)
def glow(radius, color, ratio=1):
    size = (radius*2, max(2, round(radius*2*ratio)))
    halo = pg.Surface(size)
    for r in range(radius, 0, -1):
        strength = (1-r/(radius+1))**3
        pg.draw.ellipse(halo, tuple(round(c*strength) for c in color),
                        (radius-r, (radius-r)*ratio, 2*r, max(1, 2*r*ratio)))
    return halo


def light(screen, center, radius, color, ratio=1):
    halo = glow(radius, color, ratio)
    screen.blit(halo, halo.get_rect(center=center), special_flags=pg.BLEND_RGB_ADD)


class Fleet:
    def __init__(self):
        sheet = pg.image.load(ASSETS / "vehicles.png").convert_alpha()
        w, h = sheet.get_width()//2, sheet.get_height()//2
        self.plate = pg.font.Font(None, 12).render("ARENA",True,(245,219,170))
        self.models = []
        for i in range(4):
            tile = sheet.subsurface((i%2*w, i//2*h, w, h))
            bounds = tile.get_bounding_rect(min_alpha=140)
            model = tile.subsurface(bounds).copy()
            self.models.append(pg.transform.smoothscale(model, (360, round(360*bounds.h/bounds.w))))

    @lru_cache(220)
    def sprite(self, index, width):
        src = self.models[index]
        return pg.transform.smoothscale(src, (width, round(width*src.get_height()/360)))

    def draw(self, screen, project, side, z, index):
        rear = z - 2.45
        x, y = project(side, rear)
        width = max(6, round(2.26*790/(rear+13)))
        if x < -width or x > screen.get_width()+width:
            return
        body = self.sprite(index, width)
        pg.draw.ellipse(screen, (14,14,17), (x-width*.57, y-width*.09, width*1.14, width*.14))
        if width > 26:
            for sign in (-1,1):
                light(screen, (x+int(width*.34*sign),y+4), max(5,width//3), (93,9,3), .23)
        screen.blit(body, body.get_rect(midbottom=(x,y+1)))
        if index == 0:
            plate = self.plate
            screen.blit(plate,plate.get_rect(center=(x,y-int(width*.197))))
