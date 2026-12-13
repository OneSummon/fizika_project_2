"""Графики Matplotlib, встроенные в окно Pygame через растровый бэкенд Agg."""

import pygame as pg
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from .drawing import FORCE_COLORS, TRIAL_COLORS

CHART_SIZE = (1080, 564)
CHART_BG = "#101a26"
AXES_BG = "#14212f"
TEXT = "#ebf3f9"
MUTED = "#a7bbcc"


def mpl_color(color):
    return tuple(value / 255 for value in color)


def render_charts(trials):
    figure = Figure(figsize=(CHART_SIZE[0] / 100, CHART_SIZE[1] / 100),
                    dpi=100, facecolor=CHART_BG, layout="constrained")
    canvas = FigureCanvasAgg(figure)
    axes = figure.subplots(2, 2, sharex=True)
    height, speed, volume, forces = axes.flat
    for axis, title, unit in zip(
        axes.flat, ("Высота центра", "Вертикальная скорость", "Погружённый объём", "Вертикальные силы"),
        ("м", "м/с", "л", "Н"),
    ):
        axis.set_title(title, loc="left", color=TEXT, fontsize=11, pad=8)
        axis.set_ylabel(unit, color=MUTED, fontsize=9)
        axis.set_facecolor(AXES_BG)
        axis.tick_params(colors=MUTED, labelsize=8, length=3)
        axis.grid(color="#304253", alpha=0.7, linewidth=0.6)
        for spine in axis.spines.values():
            spine.set_color("#2b3e4e")
        axis.axhline(0, color="#607689", linewidth=0.7, zorder=1)
    for axis in (volume, forces):
        axis.set_xlabel("Время, с", color=MUTED, fontsize=9)

    for index, trial in enumerate(trials):
        samples = trial.samples()
        times = [sample.time for sample in samples]
        label = "А" if index == 0 else "Б"
        style = "-" if index == 0 else "--"
        marker = "." if len(times) == 1 else None
        for axis, attr in ((height, "height"), (speed, "speed"), (volume, "submerged_liters")):
            axis.plot(times, [getattr(sample, attr) for sample in samples],
                      color=mpl_color(TRIAL_COLORS[index]), label=label, linestyle=style, marker=marker)
        for attr, title, color in zip(("gravity", "buoyancy", "drag", "normal"),
                                      ("Тяжесть", "Архимед", "Сопротивление", "Опора"), FORCE_COLORS):
            forces.plot(times, [getattr(sample, attr) for sample in samples],
                        color=mpl_color(color), label=title if index == 0 else "_nolegend_",
                        linestyle=style, linewidth=1.35, marker=marker)

    first = min(trial.history[0].time for trial in trials)
    last = max(trial.time for trial in trials)
    height.set_xlim(first, max(first + 1, last))
    forces.legend(loc="best", ncols=2, facecolor=CHART_BG, edgecolor="#2b3e4e",
                  labelcolor=TEXT, fontsize=8)
    if len(trials) == 2:
        height.legend(loc="best", facecolor=CHART_BG, edgecolor="#2b3e4e",
                      labelcolor=TEXT, fontsize=8)
    canvas.draw()
    return pg.image.frombuffer(canvas.buffer_rgba(), CHART_SIZE, "RGBA").convert()
