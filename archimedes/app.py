"""Управление опытом и основной цикл Pygame."""

from dataclasses import replace

import pygame as pg
from pygame import Rect

from .drawing import (
    AMBER, BG, CYAN, FIELD, FORCE_COLORS, LINE, MUTED, PANEL, SCALE, SURFACE_Y, TEXT,
    TRIAL_COLORS, Effects, blend, button, draw_tank, number, panel, text,
)
from .experiment import (
    CUSTOM, LIQUIDS, LITER_STEP, MATERIALS, MAX_DENSITY, MAX_LITERS, MIN_DENSITY,
    MIN_LITERS, Settings, Trial,
)
from .physics import DT, Shape

WIDTH, HEIGHT = 1280, 820
FPS = 60
SIDEBAR = Rect(30, 122, 300, 608)
STAGE = Rect(350, 122, 900, 608)
MATERIAL = Rect(50, 225, 260, 39)
BODY_DENSITY = Rect(50, 272, 260, 34)
SHAPE = Rect(50, 341, 260, 39)
SLIDER = Rect(55, 439, 250, 28)
LIQUID = Rect(50, 510, 260, 39)
LIQUID_DENSITY = Rect(50, 557, 260, 34)
COMPARE = Rect(50, 628, 260, 36)
VECTORS = Rect(50, 675, 260, 36)
TAB_A, TAB_B = Rect(224, 138, 39, 32), Rect(271, 138, 39, 32)
CHART = Rect(1080, 38, 170, 45)
DROP = Rect(350, 755, 179, 43)
IMMERSE = Rect(540, 755, 163, 43)
PAUSE = Rect(714, 755, 145, 43)
RESET = Rect(870, 755, 110, 43)
MODAL = Rect(72, 65, 1136, 683)
CLOSE = Rect(1051, 84, 125, 37)
DROPDOWNS = {
    "material": (MATERIAL, tuple(MATERIALS)),
    "shape": (SHAPE, tuple(Shape)),
    "liquid": (LIQUID, tuple(LIQUIDS)),
}
DROPDOWN_ROW = 31


def name(option):
    return option.value if isinstance(option, Shape) else option


class App:
    def __init__(self):
        pg.display.init()
        pg.font.init()
        desktop_width, desktop_height = pg.display.get_desktop_sizes()[0]
        fit = min(1.0, desktop_width / (WIDTH + 24), desktop_height / (HEIGHT + 74))
        self.window = pg.display.set_mode((int(WIDTH * fit), int(HEIGHT * fit)), pg.RESIZABLE)
        pg.display.set_caption("Закон Архимеда — симулятор плавучести")
        self.canvas = pg.Surface((WIDTH, HEIGHT)).convert()
        self.clock = pg.time.Clock()
        self.trials = [Trial(Settings())]
        self.second_settings = None
        self.effects = [Effects()]
        self.active = 0
        self.phase = "ready"
        self.accumulator = 0.0
        self.show_forces = True
        self.dropdown = None
        self.edit_field = None
        self.edit_value = ""
        self.sliding = False
        self.notice = ""
        self.chart = None
        self.mouse = (-1, -1)

    @property
    def settings(self):
        return self.trials[self.active].settings

    def begin(self, submerged=None):
        self.accumulator = 0.0
        self.phase = "ready" if submerged is None else "running"
        self.notice = ""
        self.effects = [Effects() for _ in self.trials]
        for trial, effect in zip(self.trials, self.effects):
            trial.reset(bool(submerged))
            if submerged:
                motion = trial.motion
                effect.splash(SURFACE_Y - (motion.y + motion.body.height / 2) * SCALE, 1, True)

    def toggle_comparison(self):
        if len(self.trials) == 1:
            if self.second_settings is None:
                self.second_settings = replace(self.settings)
            self.trials.append(Trial(self.second_settings))
            self.active = 1
        else:
            self.trials.pop()
            self.active = 0
        self.begin()

    def toggle_pause(self):
        if self.phase == "running":
            self.phase = "paused"
        elif self.phase == "paused":
            self.phase = "running"

    def update_setting(self, field, value):
        if getattr(self.settings, field) != value:
            setattr(self.settings, field, value)
            self.begin()

    def open_chart(self):
        from .charts import render_charts

        self.chart = render_charts(self.trials)

    def set_volume(self, x):
        fraction = min(1.0, max(0.0, (x - SLIDER.left) / SLIDER.w))
        steps = round(fraction * (MAX_LITERS - MIN_LITERS) / LITER_STEP)
        self.update_setting("liters", MIN_LITERS + steps * LITER_STEP)

    def start_edit(self, field):
        self.edit_field = field
        self.edit_value = ""
        self.notice = ""
        pg.key.start_text_input()

    def finish_edit(self, commit=True):
        field, value = self.edit_field, self.edit_value.strip()
        self.edit_field = None
        pg.key.stop_text_input()
        if not commit or not value:
            return
        try:
            density = float(value.replace(",", "."))
        except ValueError:
            density = 0
        if MIN_DENSITY <= density <= MAX_DENSITY:
            self.update_setting(field, round(density, 2))
        else:
            self.notice = "Введите плотность от 20 до 20 000 кг/м³."

    def layout(self):
        width, height = self.window.get_size()
        scale = min(width / WIDTH, height / HEIGHT)
        view_width = max(1, round(WIDTH * scale))
        view_height = max(1, round(HEIGHT * scale))
        return Rect((width - view_width) // 2, (height - view_height) // 2, view_width, view_height)

    def to_canvas(self, point):
        view = self.layout()
        return ((point[0] - view.x) * WIDTH / view.w, (point[1] - view.y) * HEIGHT / view.h)

    def dropdown_box(self):
        anchor, options = DROPDOWNS[self.dropdown]
        return Rect(anchor.x, anchor.bottom + 4, anchor.w, len(options) * DROPDOWN_ROW + 8)

    def clicked(self, point):
        if self.chart is not None:
            if CLOSE.collidepoint(point) or not MODAL.collidepoint(point):
                self.chart = None
            return
        if self.dropdown:
            field = self.dropdown
            box = self.dropdown_box()
            self.dropdown = None
            if box.collidepoint(point):
                _, options = DROPDOWNS[field]
                index = int((point[1] - box.y - 4) // DROPDOWN_ROW)
                if 0 <= index < len(options):
                    selected = options[index]
                    self.update_setting(field, selected)
                    if selected == CUSTOM:
                        self.start_edit("body_density" if field == "material" else "liquid_density")
                return

        if self.edit_field:
            self.finish_edit()
        for field, (rect, _) in DROPDOWNS.items():
            if rect.collidepoint(point):
                self.dropdown = field
                return
        if BODY_DENSITY.collidepoint(point) and self.settings.material == CUSTOM:
            self.start_edit("body_density")
        elif LIQUID_DENSITY.collidepoint(point) and self.settings.liquid == CUSTOM:
            self.start_edit("liquid_density")
        elif SLIDER.inflate(8, 0).collidepoint(point):
            self.sliding = True
            self.set_volume(point[0])
        elif len(self.trials) == 2 and (TAB_A.collidepoint(point) or TAB_B.collidepoint(point)):
            self.active = int(TAB_B.collidepoint(point))
        elif COMPARE.collidepoint(point):
            self.toggle_comparison()
        elif VECTORS.collidepoint(point):
            self.show_forces = not self.show_forces
        elif DROP.collidepoint(point):
            self.begin(False)
        elif IMMERSE.collidepoint(point):
            self.begin(True)
        elif PAUSE.collidepoint(point):
            self.toggle_pause()
        elif RESET.collidepoint(point):
            self.begin()
        elif CHART.collidepoint(point):
            self.open_chart()

    def keydown(self, key):
        if self.chart is not None:
            if key in (pg.K_ESCAPE, pg.K_g):
                self.chart = None
            return
        if self.edit_field:
            if key in (pg.K_RETURN, pg.K_KP_ENTER):
                self.finish_edit()
            elif key == pg.K_ESCAPE:
                self.finish_edit(False)
            elif key == pg.K_BACKSPACE:
                self.edit_value = self.edit_value[:-1]
            return
        if self.dropdown:
            if key == pg.K_ESCAPE:
                self.dropdown = None
            return
        if key == pg.K_SPACE:
            self.toggle_pause()
        elif key == pg.K_d:
            self.begin(False)
        elif key == pg.K_i:
            self.begin(True)
        elif key == pg.K_r:
            self.begin()
        elif key == pg.K_f:
            self.show_forces = not self.show_forces
        elif key == pg.K_g:
            self.open_chart()
        elif key == pg.K_c:
            self.toggle_comparison()

    def update(self, elapsed):
        if self.chart is not None or self.phase == "paused":
            return
        for effect in self.effects:
            effect.advance(elapsed)
        if self.phase != "running":
            return
        self.accumulator += elapsed
        while self.accumulator >= DT:
            for trial, effect in zip(self.trials, self.effects):
                motion = trial.motion
                limit = motion.body.height / 2
                trial.step()
                if trial.previous_y >= limit > motion.y and motion.v < -0.22:
                    effect.splash(SURFACE_Y, min(1.7, abs(motion.v)))
            self.accumulator -= DT

    def draw_header(self):
        target = self.canvas
        text(target, "Закон Архимеда", (30, 27), 38, TEXT, True)
        text(target, "Плавучесть тел в разных жидкостях", (33, 79), 17, MUTED)
        button(target, CHART, "Графики  G", CHART.collidepoint(self.mouse))
        pg.draw.line(target, LINE, (30, 106), (1250, 106))

    def select_box(self, field, rect):
        selected = getattr(self.settings, field)
        if field in ("material", "liquid"):
            fill = MATERIALS[selected].color if field == "material" else LIQUIDS[selected].color
            pg.draw.circle(self.canvas, fill, (rect.x + 15, rect.centery), 4)
            x = rect.x + 27
        else:
            x = rect.x + 12
        pg.draw.polygon(self.canvas, MUTED, [(rect.right - 20, rect.centery - 2),
                                            (rect.right - 12, rect.centery - 2),
                                            (rect.right - 16, rect.centery + 3)])
        text(self.canvas, name(selected), (x, rect.centery), 15, TEXT, align="midleft")

    def draw_density(self, rect, field, value, editable):
        target = self.canvas
        focused = self.edit_field == field
        panel(target, rect, FIELD if editable else PANEL, CYAN if focused else LINE, 7)
        text(target, "Плотность", (rect.x + 11, rect.centery), 13, MUTED, align="midleft")
        if focused:
            display = (self.edit_value or number(value, 2).rstrip("0").rstrip(",")) + "│"
        else:
            display = number(value, 2).rstrip("0").rstrip(",")
        text(target, "кг/м³", (rect.right - 10, rect.centery), 12, MUTED, align="midright")
        text(target, display, (rect.right - 52, rect.centery), 15, CYAN if editable else TEXT,
             editable, "midright")

    def draw_sidebar(self):
        target = self.canvas
        panel(target, SIDEBAR)
        text(target, "Параметры", (50, 145), 23, TEXT, True)
        if len(self.trials) == 2:
            for i, rect in enumerate((TAB_A, TAB_B)):
                button(target, rect, ("А", "Б")[i], rect.collidepoint(self.mouse),
                       "selected" if i == self.active else "normal")
        pg.draw.line(target, LINE, (50, 188), (310, 188))

        for label, field, rect in (("Материал", "material", MATERIAL), ("Форма", "shape", SHAPE),
                                   ("Жидкость", "liquid", LIQUID)):
            text(target, label, (rect.x, rect.y - 23), 14, MUTED, True)
            panel(target, rect, blend(FIELD, LINE, 0.25) if rect.collidepoint(self.mouse) else FIELD,
                  CYAN if self.dropdown == field else LINE, 7)
            self.select_box(field, rect)

        self.draw_density(BODY_DENSITY, "body_density", self.settings.rho_body, self.settings.material == CUSTOM)
        self.draw_density(LIQUID_DENSITY, "liquid_density", self.settings.rho_liquid, self.settings.liquid == CUSTOM)
        text(target, "Объём", (50, 408), 14, MUTED, True)
        text(target, f"{number(self.settings.liters, 1)} л", (309, 405), 19, CYAN, True, "topright")
        fraction = (self.settings.liters - MIN_LITERS) / (MAX_LITERS - MIN_LITERS)
        knob = round(SLIDER.left + fraction * SLIDER.w)
        pg.draw.line(target, LINE, (SLIDER.left, SLIDER.centery), (SLIDER.right, SLIDER.centery), 4)
        pg.draw.line(target, CYAN, (SLIDER.left, SLIDER.centery), (knob, SLIDER.centery), 4)
        pg.draw.circle(target, CYAN, (knob, SLIDER.centery), 7)
        text(target, "0,5", (SLIDER.left, 466), 11, MUTED)
        text(target, "32 л", (SLIDER.right, 466), 11, MUTED, align="topright")
        pg.draw.line(target, LINE, (50, 611), (310, 611))
        for rect, label, enabled in ((COMPARE, "Сравнение   C", len(self.trials) == 2),
                                     (VECTORS, "Векторы сил   F", self.show_forces)):
            panel(target, rect, blend(FIELD, LINE, 0.35) if rect.collidepoint(self.mouse) else FIELD, LINE, 7)
            text(target, label, (rect.x + 11, rect.centery), 14, TEXT, align="midleft")
            track = Rect(rect.right - 42, rect.centery - 8, 29, 16)
            pg.draw.rect(target, CYAN if enabled else LINE, track, border_radius=8)
            pg.draw.circle(target, BG if enabled else MUTED,
                           (track.right - 8 if enabled else track.left + 8, rect.centery), 5)

    def draw_dropdown(self):
        if not self.dropdown:
            return
        box = self.dropdown_box()
        panel(self.canvas, box.move(3, 5), BG, BG, 8)
        panel(self.canvas, box, FIELD, CYAN, 8)
        _, options = DROPDOWNS[self.dropdown]
        for i, option in enumerate(options):
            row = Rect(box.x + 4, box.y + 4 + i * DROPDOWN_ROW, box.w - 8, DROPDOWN_ROW)
            selected = option == getattr(self.settings, self.dropdown)
            hovered = row.collidepoint(self.mouse)
            if selected or hovered:
                pg.draw.rect(self.canvas, (33, 64, 77) if selected else LINE, row, border_radius=5)
            text(self.canvas, name(option), (row.x + 10, row.centery), 14,
                 CYAN if selected else TEXT, selected, "midleft")

    def draw_metrics(self, rect, trial):
        motion = trial.motion
        forces = motion.forces()
        submerged = motion.body.submerged_volume(motion.y)
        share = 100 * submerged / motion.body.volume
        items = (
            (f"Под водой  ·  {number(share)}%", f"{number(1000 * submerged, 2)} л", TEXT),
            ("Высота центра", f"{number(motion.y, 3)} м", TEXT),
            ("Скорость", f"{number(motion.v, 2)} м/с", TEXT),
            ("Масса", f"{number(motion.body.mass, 2)} кг", TEXT),
            ("Тяжесть", f"{number(forces.weight, 2)} Н", FORCE_COLORS[0]),
            ("Сила Архимеда", f"{number(forces.buoyancy, 2)} Н", FORCE_COLORS[1]),
            ("Сопротивление", f"{number(forces.drag, 2)} Н", FORCE_COLORS[2]),
            ("Реакция опоры", f"{number(forces.normal, 2)} Н", FORCE_COLORS[3]),
        )
        for index, (label, value, color) in enumerate(items):
            row, col = divmod(index, 4)
            x, y = rect.x + col * rect.w // 4, 578 + row * 50
            text(self.canvas, label, (x, y), 11, MUTED)
            text(self.canvas, value, (x, y + 18), 14, color, True)

        if self.phase == "ready":
            status = "Готов к запуску"
        elif forces.normal > 0:
            status = "Покоится на дне"
        elif abs(motion.v) < 0.015 and abs(forces.net / motion.body.mass) < 0.05:
            status = "В равновесии"
        elif motion.v > 0.01:
            status = "Всплывает"
        elif motion.v < -0.01:
            status = "Опускается"
        else:
            status = "Меняет направление"
        if motion.body.density > motion.liquid_density:
            prediction = "Тонет"
        elif motion.body.density == motion.liquid_density:
            prediction = "Нейтральная плавучесть"
        else:
            predicted = number(motion.equilibrium_fraction() * 100, 1)
            prediction = f"При плавании под водой {predicted}%"
        pg.draw.line(self.canvas, LINE, (rect.x, 682), (rect.right, 682))
        text(self.canvas, status, (rect.x, 694), 13, CYAN, True)
        text(self.canvas, prediction, (rect.right, 694), 12, MUTED, align="topright")

    def draw_stage(self):
        target = self.canvas
        panel(target, STAGE)
        text(target, "Резервуар" if len(self.trials) == 1 else "Два резервуара", (370, 144), 23, TEXT, True)
        clock = f"{number(self.trials[0].time, 2)} с"
        if self.phase == "paused":
            clock = "Пауза  ·  " + clock
        text(target, clock, (1228, 151), 16, CYAN, True, "topright")
        alpha = min(1.0, self.accumulator / DT)
        tank_width = 860 if len(self.trials) == 1 else 420
        for index, (trial, effect) in enumerate(zip(self.trials, self.effects)):
            tank = Rect(370 + index * 440, 193, tank_width, 372)
            settings = trial.settings
            text_x = tank.x
            if len(self.trials) == 2:
                color = TRIAL_COLORS[index]
                badge = Rect(tank.x, 174, 24, 19)
                pg.draw.rect(target, blend(PANEL, color, 0.25), badge, border_radius=5)
                text(target, ("А", "Б")[index], badge.center, 12, color, True, "center")
                text_x += 31
            text(target, f"{settings.material}  /  {settings.liquid}", (text_x, 176), 13, MUTED)
            draw_tank(target, tank, trial, effect, alpha, LIQUIDS[settings.liquid].color,
                      MATERIALS[settings.material].color, self.show_forces)
            text(target, "м", (tank.x + 37, 216), 12, MUTED, align="topright")
            self.draw_metrics(tank, trial)

    def draw_footer(self):
        target = self.canvas
        text(target, "Запуск опыта", (30, 753), 16, TEXT, True)
        hint = self.notice or "Выберите начальное положение тела"
        text(target, hint, (30, 778), 13, AMBER if self.notice else MUTED)
        buttons = ((DROP, "Отпустить  D", "primary"), (IMMERSE, "Погрузить  I", "normal"),
                   (PAUSE, "Продолжить" if self.phase == "paused" else "Пауза",
                    "disabled" if self.phase == "ready" else "normal"),
                   (RESET, "Сброс  R", "normal"))
        for rect, label, kind in buttons:
            button(target, rect, label, rect.collidepoint(self.mouse), kind)
        text(target, "Пробел — пауза / продолжить", (1249, 776), 13, MUTED, align="midright")

    def draw_modal(self):
        shade = pg.Surface((WIDTH, HEIGHT), pg.SRCALPHA)
        shade.fill((5, 10, 16, 200))
        self.canvas.blit(shade, (0, 0))
        panel(self.canvas, MODAL)
        text(self.canvas, "Динамика опыта", (101, 88), 27, TEXT, True)
        button(self.canvas, CLOSE, "Закрыть", CLOSE.collidepoint(self.mouse))
        legend = "А — сплошная линия, Б — пунктир. " if len(self.trials) == 2 else ""
        text(self.canvas, legend + "Ось направлена вверх. Показаны последние 60 секунд.",
             (103, 133), 14, MUTED)
        self.canvas.blit(self.chart, (100, 162))

    def render(self):
        self.canvas.fill(BG)
        self.draw_header()
        self.draw_sidebar()
        self.draw_stage()
        self.draw_footer()
        self.draw_dropdown()
        if self.chart is not None:
            self.draw_modal()
        view = self.layout()
        self.window.fill(BG)
        image = self.canvas if view.size == self.canvas.get_size() else pg.transform.smoothscale(self.canvas, view.size)
        self.window.blit(image, view)
        pg.display.flip()

    def run(self, frame_limit=None):
        pg.key.stop_text_input()
        frames = 0
        while frame_limit is None or frames < frame_limit:
            elapsed = min(self.clock.tick(FPS) / 1000, 0.067)
            for event in pg.event.get():
                if event.type == pg.QUIT:
                    return
                if event.type == pg.KEYDOWN:
                    self.keydown(event.key)
                elif event.type == pg.TEXTINPUT and self.edit_field:
                    digits = "".join(char for char in event.text if char in "0123456789.,")
                    self.edit_value = (self.edit_value + digits)[:11]
                elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                    self.clicked(self.to_canvas(event.pos))
                elif event.type == pg.MOUSEMOTION and self.sliding:
                    self.set_volume(self.to_canvas(event.pos)[0])
                elif (event.type == pg.MOUSEBUTTONUP and event.button == 1
                      or event.type == pg.WINDOWFOCUSLOST):
                    self.sliding = False
            self.mouse = self.to_canvas(pg.mouse.get_pos())
            self.update(elapsed)
            self.render()
            frames += 1
