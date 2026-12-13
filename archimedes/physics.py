"""Одномерная механика в СИ. Ноль высоты — уровень жидкости, ось направлена вверх."""

from dataclasses import dataclass
from enum import Enum
from functools import cached_property
from math import copysign, isfinite, pi, sqrt

G = 9.81
DT = 1 / 480
DEPTH = 0.80
CLEARANCE = 0.11


class Shape(Enum):
    CUBE = "Куб"
    SPHERE = "Шар"
    CYLINDER = "Цилиндр"


@dataclass(frozen=True)
class Body:
    shape: Shape
    volume: float
    density: float

    def __post_init__(self):
        if not isfinite(self.volume) or self.volume <= 0:
            raise ValueError("Объём должен быть положительным и конечным.")
        if not isfinite(self.density) or self.density <= 0:
            raise ValueError("Плотность тела должна быть положительной и конечной.")

    @cached_property
    def mass(self):
        return self.density * self.volume

    @cached_property
    def height(self):
        if self.shape == Shape.SPHERE:
            return (6 * self.volume / pi) ** (1 / 3)
        if self.shape == Shape.CYLINDER:
            # Для вертикального цилиндра высота равна диаметру.
            return (4 * self.volume / pi) ** (1 / 3)
        return self.volume ** (1 / 3)

    @cached_property
    def area(self):
        """Наибольшая площадь сечения поперёк движения."""
        if self.shape == Shape.CUBE:
            return self.height**2
        return pi * (self.height / 2) ** 2

    def submerged_volume(self, y):
        h = min(self.height, max(0.0, self.height / 2 - y))
        if h == self.height:
            return self.volume
        if self.shape == Shape.SPHERE:
            # Объём нижнего шарового сегмента высотой h.
            return pi * h**2 * (self.height / 2 - h / 3)
        return self.volume * (h / self.height)


@dataclass(frozen=True)
class Forces:
    weight: float
    buoyancy: float
    drag: float
    normal: float

    @property
    def net(self):
        return self.buoyancy - self.weight + self.drag + self.normal


@dataclass
class Motion:
    body: Body
    liquid_density: float
    viscosity: float = 0.001
    y: float = 0.0
    v: float = 0.0

    def __post_init__(self):
        if not isfinite(self.liquid_density) or self.liquid_density <= 0:
            raise ValueError("Плотность жидкости должна быть положительной и конечной.")
        if not isfinite(self.viscosity) or self.viscosity < 0:
            raise ValueError("Вязкость должна быть неотрицательной и конечной.")
        if self.body.height > DEPTH:
            raise ValueError("Тело должно помещаться в резервуар.")

    @property
    def floor_y(self):
        return -DEPTH + self.body.height / 2

    def place(self, submerged=False):
        half_height = self.body.height / 2
        self.y = max(self.floor_y, -half_height - CLEARANCE) if submerged else half_height + CLEARANCE
        self.v = 0.0

    def drag_coefficients(self, fraction):
        # Приближённая модель сопротивления с затуханием у поверхности.
        linear = fraction * (2.4 * sqrt(self.body.mass) + 3 * pi * self.viscosity * self.body.height)
        quadratic = fraction * 0.5 * self.liquid_density * 0.8 * self.body.area
        return linear, quadratic

    def forces(self):
        volume = self.body.submerged_volume(self.y)
        weight = self.body.mass * G
        buoyancy = self.liquid_density * volume * G
        linear, quadratic = self.drag_coefficients(volume / self.body.volume)
        drag = -(linear + quadratic * abs(self.v)) * self.v
        normal = max(0.0, weight - buoyancy) if self.y <= self.floor_y and self.v == 0 else 0.0
        return Forces(weight, buoyancy, drag, normal)

    def step(self):
        mass = self.body.mass
        volume = self.body.submerged_volume(self.y)
        acceleration = (self.liquid_density * volume / mass - 1) * G
        free_v = self.v + acceleration * DT
        linear, quadratic = self.drag_coefficients(volume / self.body.volume)

        # Полунеявный Эйлер: координата использует новую скорость.
        # Сопротивление вычисляем по новой скорости, решая квадратное уравнение.
        a = 1 + DT * linear / mass
        b = DT * quadratic / mass
        speed = 2 * abs(free_v) / (a + sqrt(a**2 + 4 * b * abs(free_v)))
        self.v = copysign(speed, free_v)
        self.y += self.v * DT

        if self.y <= self.floor_y:
            self.y = self.floor_y
            self.v = max(0.0, self.v)

    def equilibrium_fraction(self):
        return min(1.0, self.body.density / self.liquid_density)
