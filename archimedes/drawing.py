"""Оформление интерфейса и декоративная анимация резервуара."""

from dataclasses import dataclass, field
from functools import lru_cache
from math import cos, exp, sin, sqrt
from random import Random

import pygame as pg

from .physics import DEPTH, Shape

BG = (10, 17, 26)
PANEL = (16, 26, 38)
FIELD = (20, 33, 47)
LINE = (43, 62, 78)
TEXT = (235, 243, 249)
MUTED = (167, 187, 204)
CYAN = (90, 225, 214)
AMBER = (255, 188, 117)
VIOLET = (202, 177, 253)
GREEN = (153, 222, 151)
FORCE_COLORS = (AMBER, CYAN, VIOLET, GREEN)
TRIAL_COLORS = (CYAN, AMBER)
SURFACE_Y, FLOOR_Y = 332, 550
SCALE = (FLOOR_Y - SURFACE_Y) / DEPTH


def blend(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


@lru_cache(maxsize=32)
def font(size, bold=False):
    return pg.font.SysFont("dejavusans,liberationsans,arial", size, bold=bold)


@lru_cache(maxsize=768)
def text_image(value, size, color, bold):
    return font(size, bold).render(value, True, color)


def text(surface, value, point, size=16, color=TEXT, bold=False, align="topleft"):
    image = text_image(value, size, color, bold)
    surface.blit(image, image.get_rect(**{align: point}))


def number(value, decimals=0):
    rounded = round(value, decimals) or 0
    return f"{rounded:,.{decimals}f}".replace(",", " ").replace(".", ",")


def panel(surface, rect, fill=PANEL, border=LINE, radius=14):
    pg.draw.rect(surface, fill, rect, border_radius=radius)
    pg.draw.rect(surface, border, rect, width=1, border_radius=radius)


def button(surface, rect, label, hover, kind="normal", size=15):
    fill, border, color = {
        "normal": (FIELD, LINE, TEXT),
        "primary": (CYAN, CYAN, BG),
        "selected": ((24, 58, 64), (58, 133, 134), CYAN),
        "disabled": (PANEL, LINE, MUTED),
    }[kind]
    if hover and kind != "disabled":
        fill = blend(fill, (255, 255, 255), 0.13)
    panel(surface, rect, fill, border, 8)
    text(surface, label, rect.center, size, color, True, "center")


@lru_cache(maxsize=24)
def tank_back(width, height, surface_level, floor_level, color):
    image = pg.Surface((width, height)).convert()
    for y in range(height):
        if y >= surface_level:
            depth = min(1.0, (y - surface_level) / (floor_level - surface_level))
            tint = blend((13, 30, 45), color, 0.30 * (1 - depth) + 0.08)
        else:
            tint = blend((17, 28, 43), (22, 38, 53), y / surface_level)
        pg.draw.line(image, tint, (0, y), (width, y))
    for x in range(63, width - 18, 38):
        pg.draw.line(image, blend((17, 33, 47), color, 0.08), (x, 0), (x, floor_level))
    for y in range(surface_level - 3 * round(SCALE / 5), floor_level + 1, round(SCALE / 5)):
        pg.draw.line(image, blend((25, 45, 59), color, 0.13), (51, y), (width - 10, y))
    for x in range(-10, width, 16):
        pg.draw.line(image, (28, 46, 59), (x, height), (x + 12, floor_level + 2))
    return image


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    age: float
    life: float
    size: float
    bubble: bool


@dataclass
class Effects:
    random: Random = field(default_factory=Random)
    particles: list[Particle] = field(default_factory=list)
    ripples: list[tuple[float, float]] = field(default_factory=list)
    time: float = 0.0

    def splash(self, body_y, strength, submerged=False):
        for i in range(18):
            bubble = submerged or i >= 11
            self.particles.append(Particle(
                self.random.uniform(-12, 12), body_y + self.random.uniform(3, 13) if bubble else SURFACE_Y,
                self.random.uniform(-45, 45) if bubble else self.random.uniform(-105, 105),
                self.random.uniform(-48, -18) if bubble else self.random.uniform(-105, -45) * strength,
                0.0, self.random.uniform(0.55, 1.6) if bubble else self.random.uniform(0.32, 0.62),
                self.random.uniform(1.5, 4), bubble,
            ))
        if not submerged:
            self.ripples.append((0.0, strength))

    def advance(self, dt):
        self.time += dt
        self.ripples = [(age + dt, amplitude) for age, amplitude in self.ripples if age + dt < 2.4]
        for p in self.particles:
            p.age += dt
            p.vy += (235 * dt) if not p.bubble else 0
            p.x += (p.vx + 6 * sin(p.age * 8)) * dt
            p.y += p.vy * dt
        self.particles = [p for p in self.particles if p.age < p.life and (
            p.y > SURFACE_Y if p.bubble else p.y < SURFACE_Y + 5)]

    def wave(self, x, center):
        offset = 1.6 * sin(x * 0.039 + self.time * 2.5) + 0.7 * cos(x * 0.071 - self.time * 2)
        for age, amplitude in self.ripples:
            distance = abs(x - center)
            envelope = exp(-((distance - age * 95) / 42) ** 2 - age * 1.6)
            offset += 7 * amplitude * envelope * sin(distance * 0.12 - age * 12)
        return SURFACE_Y + round(offset)

    def draw(self, surface, center, color):
        water_light = blend(color, TEXT, 0.38)
        for p in self.particles:
            background = (22, 39, 51) if p.bubble else (18, 32, 46)
            tint = blend(background, water_light, 0.85 * (1 - p.age / p.life))
            point = (round(center + p.x), round(p.y))
            pg.draw.circle(surface, tint, point, max(1, round(p.size)), 1 if p.bubble else 0)


@lru_cache(maxsize=96)
def body_art(shape, side, color):
    image = pg.Surface((side + 4, side + 4), pg.SRCALPHA)
    edge = blend(color, TEXT, 0.43)
    shade = blend(color, BG, 0.48)
    if shape == Shape.SPHERE:
        radius = side / 2
        for row in range(side):
            for col in range(side):
                x = (col + 0.5 - radius) / radius
                y = (row + 0.5 - radius) / radius
                squared = x * x + y * y
                if squared < 1:
                    light = max(0, -0.44 * x - 0.50 * y + 0.74 * sqrt(1 - squared))
                    tinted = blend(shade, edge, light * 0.91)
                    alpha = round(min(1.0, (1 - sqrt(squared)) * radius) * 255)
                    image.set_at((col + 2, row + 2), (*tinted, alpha))
    elif shape == Shape.CUBE:
        pg.draw.rect(image, shade, (2, 2, side, side), border_radius=2)
        bevel = max(3, round(side * 0.11))
        for row in range(bevel, side):
            line = blend(color, shade, 0.12 + 0.46 * row / side)
            pg.draw.line(image, line, (3, row + 2), (side + 1 - bevel, row + 2))
        pg.draw.polygon(image, edge, [(3, 3), (side, 3), (side - bevel + 1, bevel + 2), (3, bevel + 2)])
        pg.draw.line(image, blend(color, TEXT, 0.22), (3, bevel + 3), (3, side))
        pg.draw.rect(image, blend(color, edge, 0.40), (2, 2, side, side), 1, border_radius=2)
    else:
        cap = max(5, round(side * 0.20))
        pg.draw.ellipse(image, shade, (2, side - cap + 2, side, cap))
        for col in range(side):
            x = 2 * col / (side - 1) - 1
            lit = max(0.0, 0.90 - (x + 0.36) ** 2)
            pg.draw.line(image, blend(shade, color, lit), (col + 2, cap // 2 + 2),
                         (col + 2, side - cap // 2 + 1))
        pg.draw.ellipse(image, color, (2, 2, side, cap))
        pg.draw.ellipse(image, edge, (2, 2, side, cap), 1)
    return image


def arrow(surface, x, y, force, maximum, color, label):
    if abs(force) < 0.02 or maximum <= 0:
        return
    length = max(8, round(56 * sqrt(abs(force) / maximum)))
    direction = -1 if force > 0 else 1
    end = max(195, min(FLOOR_Y + 10, y + length * direction))
    if abs(end - y) < 5:
        return
    base = end - 7 * direction
    pg.draw.line(surface, color, (x, y), (x, base), 2)
    pg.draw.polygon(surface, color, [(x, end), (x - 4, base), (x + 4, base)])
    label_y = max(205, min(FLOOR_Y, end))
    shadow = text_image(label, 12, color, True).get_rect(midleft=(x + 6, label_y)).inflate(6, 3)
    pg.draw.rect(surface, BG, shadow, border_radius=3)
    text(surface, label, (x + 6, label_y), 12, color, True, "midleft")


def draw_tank(surface, rect, trial, effect, alpha, color, material_color, show_forces):
    motion = trial.motion
    center = rect.centerx + 12
    y = trial.previous_y + (motion.y - trial.previous_y) * alpha
    pixel_y = round(SURFACE_Y - y * SCALE)
    background = tank_back(rect.w, rect.h, SURFACE_Y - rect.top, FLOOR_Y - rect.top, color)
    surface.blit(background, rect)
    old_clip = surface.get_clip()
    surface.set_clip(rect)
    for i in range(-1, 5):
        height = round(SURFACE_Y + i * (SCALE / 5))
        pg.draw.line(surface, blend(LINE, color, 0.45), (rect.x + 43, height), (rect.x + 48, height))
        text(surface, number(-i * 0.2, 1), (rect.x + 39, height), 12, MUTED, align="midright")

    for i in range(14):
        phase = i * 7.19 + effect.time * 0.23
        dot_y = SURFACE_Y + 13 + (i * 23 - effect.time * (6 + i % 4)) % (FLOOR_Y - SURFACE_Y - 22)
        dot_x = rect.x + 64 + (i * 79 % (rect.w - 88)) + 6 * sin(phase)
        pg.draw.circle(surface, blend((26, 55, 70), color, 0.38), (round(dot_x), round(dot_y)), 1 + i % 2, 1)

    waves = [(x, effect.wave(x, center)) for x in range(rect.x + 48, rect.right, 5)]
    waves.append((rect.right - 1, effect.wave(rect.right - 1, center)))
    pg.draw.lines(surface, blend((35, 91, 109), color, 0.44), False,
                  [(x, y + 4) for x, y in waves], 2)
    pg.draw.lines(surface, blend(color, TEXT, 0.14), False, waves, 2)
    pg.draw.line(surface, blend((39, 59, 71), color, 0.31),
                 (rect.left, FLOOR_Y), (rect.right, FLOOR_Y), 2)

    diameter = max(12, round(motion.body.height * SCALE))
    art = body_art(motion.body.shape, diameter, material_color)
    placement = art.get_rect(center=(center, pixel_y))
    surface.blit(art, placement)
    # Слой повторяет альфа-канал тела, обрезаясь по плоскости поверхности.
    if placement.bottom > SURFACE_Y:
        wet = art.copy()
        wet.fill((*blend((118, 166, 192), color, 0.30), 255), special_flags=pg.BLEND_RGBA_MULT)
        waterline = max(0, SURFACE_Y - placement.top)
        wet_area = pg.Rect(0, waterline, art.get_width(), art.get_height() - waterline)
        surface.blit(wet, (placement.x, placement.y + waterline), wet_area)
        if placement.top + 2 < SURFACE_Y < placement.bottom - 2:
            line_width = diameter
            if motion.body.shape == Shape.SPHERE:
                radius = diameter / 2
                line_width = 2 * sqrt(max(0.0, radius**2 - (pixel_y - SURFACE_Y) ** 2))
            if line_width > 2:
                pg.draw.line(surface, blend(color, TEXT, 0.42), (center - line_width / 2, SURFACE_Y),
                             (center + line_width / 2, SURFACE_Y))

    effect.draw(surface, center, color)
    if show_forces:
        forces = motion.forces()
        values = (-forces.weight, forces.buoyancy, forces.drag, forces.normal)
        maximum = max(abs(value) for value in values)
        outside = diameter // 2 + 13
        for offset, value, tint, label in zip(
            (-outside, outside, outside + 52, -outside - 51),
            values, FORCE_COLORS, ("Fт", "Fₐ", "Fс", "N"),
        ):
            arrow(surface, center + offset, pixel_y, value, maximum, tint, label)
    surface.set_clip(old_clip)
    pg.draw.rect(surface, LINE, rect, 1)
