"""Настройки опытов и прореженная история для графиков."""

from collections import deque
from dataclasses import dataclass, field

from .physics import DT, Body, Motion, Shape

Color = tuple[int, int, int]
CUSTOM = "Свой вариант"
NEUTRAL = "Нейтральное тело"
MIN_DENSITY, MAX_DENSITY = 20, 20000
MIN_LITERS, MAX_LITERS, LITER_STEP = 0.5, 32.0, 0.5
SAMPLE_STEPS = 12
HISTORY_SECONDS = 60


@dataclass(frozen=True)
class Material:
    density: float
    color: Color


@dataclass(frozen=True)
class Liquid:
    density: float
    viscosity: float
    color: Color


MATERIALS = {
    "Дерево": Material(650, (225, 160, 92)),
    "Пенопласт": Material(35, (232, 240, 240)),
    "Пробка": Material(240, (221, 175, 118)),
    "Лёд": Material(917, (167, 224, 245)),
    "Полипропилен": Material(905, (236, 140, 116)),
    "Алюминий": Material(2700, (184, 197, 207)),
    "Железо": Material(7870, (152, 162, 176)),
    "Медь": Material(8960, (220, 135, 105)),
    NEUTRAL: Material(1000, (146, 221, 197)),
    CUSTOM: Material(1000, (192, 162, 234)),
}

LIQUIDS = {
    "Вода": Liquid(1000, 0.001, (54, 199, 224)),
    "Морская вода": Liquid(1025, 0.0011, (78, 162, 251)),
    "Растительное масло": Liquid(920, 0.065, (223, 186, 98)),
    "Этанол": Liquid(789, 0.0012, (133, 190, 250)),
    "Глицерин": Liquid(1260, 1.49, (178, 153, 246)),
    "Ртуть": Liquid(13546, 0.0015, (194, 215, 227)),
    CUSTOM: Liquid(1000, 0.001, (94, 218, 180)),
}


@dataclass
class Settings:
    material: str = "Дерево"
    shape: Shape = Shape.SPHERE
    liters: float = 8.0
    liquid: str = "Вода"
    body_density: float = 1000
    liquid_density: float = 1000

    @property
    def rho_liquid(self):
        return self.liquid_density if self.liquid == CUSTOM else LIQUIDS[self.liquid].density

    @property
    def rho_body(self):
        if self.material == NEUTRAL:
            return self.rho_liquid
        if self.material == CUSTOM:
            return self.body_density
        return MATERIALS[self.material].density

    def make_motion(self, submerged):
        body = Body(self.shape, self.liters / 1000, self.rho_body)
        motion = Motion(body, self.rho_liquid, LIQUIDS[self.liquid].viscosity)
        motion.place(submerged)
        return motion


@dataclass(frozen=True)
class Sample:
    time: float
    height: float
    speed: float
    submerged_liters: float
    gravity: float
    buoyancy: float
    drag: float
    normal: float


@dataclass
class Trial:
    settings: Settings
    motion: Motion = field(init=False)
    history: deque = field(init=False)
    step_number: int = field(init=False)
    previous_y: float = field(init=False)

    def __post_init__(self):
        self.reset()

    def reset(self, submerged=False):
        self.motion = self.settings.make_motion(submerged)
        self.previous_y = self.motion.y
        self.step_number = 0
        self.history = deque(maxlen=round(HISTORY_SECONDS / (DT * SAMPLE_STEPS)) + 1)
        self.history.append(self.sample())

    @property
    def time(self):
        return self.step_number * DT

    def sample(self):
        motion = self.motion
        forces = motion.forces()
        return Sample(self.time, motion.y, motion.v, motion.body.submerged_volume(motion.y) * 1000,
                      -forces.weight, forces.buoyancy, forces.drag, forces.normal)

    def step(self):
        self.previous_y = self.motion.y
        self.motion.step()
        self.step_number += 1
        if self.step_number % SAMPLE_STEPS == 0:
            self.history.append(self.sample())

    def samples(self):
        if self.history[-1].time < self.time:
            return [*self.history, self.sample()]
        return list(self.history)
