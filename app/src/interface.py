"""Оформление игровых экранов и справочных панелей"""

from math import sin

import pygame

from .lagrange import allocate_water
from .session import SCENARIOS, STANDARD_CROPS, recommend
from .bellman import Day
from .model import remaining_water


BG = "#f3f1e7"
PAPER = "#fffdf5"
INK = "#253c32"
MUTED = "#64766a"
GREEN = "#326a4d"
SOFT = "#e5eddd"
LINE = "#d8dece"
BLUE = "#3e8fa5"
RED = "#ad513a"
AMBER = "#936929"


class Interface:
    """Рисует интерфейс в разрешении окна и хранит области действий"""

    def __init__(self, view):
        self.view = view
        self.actions = {}
        self.sliders = {}
        self.cache = {}
        self.focus = None
        self.resize()

    def resize(self):
        width, height = self.view.screen.get_size()
        self.narrow = width / height < 1.25
        self.width, self.height = (800, 1000) if self.narrow else (1120, 800)
        self.sx, self.sy = width / self.width, height / self.height
        self.scale = min(self.sx, self.sy)
        self.cache.clear()
        if self.narrow:
            self.scene = pygame.Rect(24, 150, 752, 330)
            self.forecast = pygame.Rect(24, 496, 752, 192)
            self.controls = pygame.Rect(24, 704, 458, 272)
            self.decision = pygame.Rect(498, 704, 278, 272)
        else:
            self.scene = pygame.Rect(24, 150, 708, 396)
            self.forecast = pygame.Rect(750, 150, 346, 396)
            self.controls = pygame.Rect(24, 562, 708, 214)
            self.decision = pygame.Rect(750, 562, 346, 214)
        self.art = self.fit_art(self.scene.size)
        self.menu_art = self.fit_art((self.width - 48, 340) if self.narrow else (634, 512))

    def rect(self, rect):
        x, y, w, h = rect
        return pygame.Rect(round(x * self.sx), round(y * self.sy),
                           round(w * self.sx), round(h * self.sy))

    def point(self, x, y):
        return round(x * self.sx), round(y * self.sy)

    def fit_art(self, size):
        target = self.rect((0, 0, *size))
        source = self.view.art_source
        factor = max(target.w / source.get_width(), target.h / source.get_height())
        # Ближайший сосед сохраняет четкие края пиксельной иллюстрации
        art = pygame.transform.scale(source, (round(source.get_width() * factor), round(source.get_height() * factor)))
        return art.subsurface(pygame.Rect((art.get_width() - target.w) // 2,
                                         (art.get_height() - target.h) // 2, target.w, target.h))

    def font(self, size, bold=False):
        key = size, bold
        if key not in self.cache:
            name = "Manrope-Bold.ttf" if bold else "Manrope-Medium.ttf"
            self.cache[key] = pygame.font.Font(self.view.assets / name, max(1, round(size * self.scale)))
        return self.cache[key]

    def text(self, message, x, y, size=18, color=INK, bold=False, width=None):
        font = self.font(size, bold)
        image = font.render(str(message), True, color)
        if width is not None:
            while image.get_width() > width * self.sx and size > 12:
                size -= 1
                image = self.font(size, bold).render(str(message), True, color)
        self.view.screen.blit(image, self.point(x, y))

    def paragraph(self, message, x, y, width, size=18, color=MUTED, spacing=27):
        line = ""
        for word in message.split():
            candidate = f"{line} {word}".strip()
            if line and self.font(size).size(candidate)[0] > width * self.sx:
                self.text(line, x, y, size, color)
                y += spacing
                line = word
            else:
                line = candidate
        if line:
            self.text(line, x, y, size, color)
        return y + spacing

    def panel(self, box, fill=PAPER, border=LINE, radius=14, shadow=False):
        rect = self.rect(box)
        rounded = max(1, round(radius * self.scale))
        if shadow:
            pygame.draw.rect(self.view.screen, "#e3e6d9", rect.move(0, max(2, round(4 * self.scale))), border_radius=rounded)
        pygame.draw.rect(self.view.screen, fill, rect, border_radius=rounded)
        if border:
            pygame.draw.rect(self.view.screen, border, rect, max(1, round(self.scale)), border_radius=rounded)

    def button(self, action, box, title, primary=False, enabled=True, size=18, subtle=False):
        rect = self.rect(box)
        hover = rect.collidepoint(pygame.mouse.get_pos()) or self.focus == action
        fill = GREEN if primary else (PAPER if subtle else SOFT)
        color = PAPER if primary else INK
        if not enabled:
            fill, color = "#eceee5", "#7a8577"
        elif hover:
            fill = "#24563d" if primary else "#d6e3cc"
        self.panel(box, fill, None, 9)
        font = self.font(size, primary)
        label = font.render(title, True, color)
        while label.get_width() > rect.w - 14 * self.scale and size > 12:
            size -= 1
            label = self.font(size, primary).render(title, True, color)
        self.view.screen.blit(label, label.get_rect(center=rect.center))
        if enabled:
            self.actions[action] = rect
        if self.focus == action and enabled:
            pygame.draw.rect(self.view.screen, BLUE, rect.inflate(4, 4), max(1, round(2 * self.scale)), border_radius=9)

    def icon(self, kind, x, y, size=24, color=GREEN):
        # Простые пиксельные значки рисуются без отдельного шрифта
        patterns = {
            "leaf": ("00001110", "00111110", "01111100", "01111000", "00110000", "01100000", "01000000"),
            "drop": ("0001000", "0011100", "0011100", "0111110", "1111111", "1111111", "0111110"),
            "sun": ("1001001", "0100010", "0011100", "1011101", "0011100", "0100010", "1001001"),
            "check": ("0000001", "0000011", "1000110", "1101100", "0111000", "0010000"),
        }
        pattern = patterns[kind]
        unit = size / 8
        for row, line in enumerate(pattern):
            for column, char in enumerate(line):
                if char == "1":
                    pygame.draw.rect(self.view.screen, color, self.rect((x + column * unit, y + row * unit, unit, unit)))

    def meter(self, box, fraction, color=GREEN):
        self.panel(box, "#e9ecdf", None, 4)
        if fraction > 0:
            x, y, w, h = box
            self.panel((x, y, max(2, w * min(1, fraction)), h), color, None, 4)

    def slider(self, name, box, fraction, enabled=True, color=BLUE):
        x, y, w, h = box
        self.meter((x, y + h / 2 - 3, w, 6), fraction, color)
        point = self.point(x + w * fraction, y + h / 2)
        pygame.draw.circle(self.view.screen, PAPER, point, max(3, round(9 * self.scale)))
        pygame.draw.circle(self.view.screen, color if enabled else MUTED, point, max(3, round(9 * self.scale)), max(1, round(2 * self.scale)))
        if enabled:
            self.sliders[name] = self.rect(box)

    def header(self):
        self.icon("leaf", 26, 25, 34)
        self.text("Теплица", 70, 17, 30, bold=True)
        self.text("Вырасти урожай. Сохрани воду.", 72, 53, 14, MUTED)
        w = self.width
        if self.view.mode != "menu":
            self.button("back", (w - 420, 24, 100, 38), "В меню", subtle=True)
        self.button("guide", (w - 310, 24, 120, 38), "?  Справка", subtle=True)
        self.button("settings", (w - 180, 24, 156, 38), "Настройки", subtle=True)

    def draw(self):
        self.actions = {}
        self.sliders = {}
        self.view.screen.fill(BG)
        self.header()
        if self.view.mode == "menu":
            self.draw_menu()
        elif self.view.mode == "lesson":
            self.draw_lesson()
        elif self.view.mode in ("summary", "checkpoint"):
            self.draw_summary()
        else:
            self.draw_game()
        if self.view.overlay:
            self.draw_overlay()

    def draw_menu(self):
        v = self.view
        if self.narrow:
            hero = pygame.Rect(24, 92, 752, 340)
            cards_x, cards_y, cards_w = 24, 494, 752
        else:
            hero = pygame.Rect(24, 104, 634, 512)
            cards_x, cards_y, cards_w = 680, 144, 416
        self.view.screen.blit(self.menu_art, self.rect(hero))
        self.panel((hero.x + 16, hero.bottom - 94, hero.w - 32, 78), PAPER, None, 10)
        self.text("Каждая капля имеет значение", hero.x + 32, hero.bottom - 82, 26, bold=True, width=hero.w - 64)
        self.text("Две грядки. Один запас. Твой план.", hero.x + 32, hero.bottom - 44, 17, MUTED)
        self.text("Начни с двух коротких уроков", cards_x + 2, cards_y - 38, 23, bold=True)
        for index, title in enumerate(("Как поделить воду", "Сколько потратить сегодня")):
            y = cards_y + index * 78
            self.panel((cards_x, y, cards_w, 66), shadow=True)
            self.icon("check" if index in v.progress["mastered"] else "leaf", cards_x + 16, y + 22, 24)
            self.text(title, cards_x + 52, y + 10, 19, bold=True, width=cards_w - 154)
            self.text(("Лагранж" if index == 0 else "Беллман") + (" / пройден" if index in v.progress["mastered"] else " / попробуй сам"), cards_x + 52, y + 37, 14, MUTED)
            self.button(f"lesson:{index}", (cards_x + cards_w - 94, y + 14, 78, 38), "Открыть", size=15)
        self.text("Выживание", cards_x + 2, cards_y + 177, 24, bold=True)
        for index, scenario in enumerate(SCENARIOS):
            y = cards_y + 219 + index * 82
            unlocked = index < v.progress["unlocked"]
            self.panel((cards_x, y, cards_w, 70), fill=PAPER if unlocked else "#e9ecdf", shadow=unlocked)
            self.text(f"0{index + 1}", cards_x + 16, y + 17, 26, GREEN if unlocked else MUTED, True)
            self.text(scenario.title, cards_x + 62, y + 9, 20, bold=True, width=cards_w - 165)
            descriptions = ("С разбором после хода", "Подсказка по запросу", "Самостоятельная игра")
            needs_lessons = index > 0 and len(v.progress["mastered"]) < 2
            detail = descriptions[index] if unlocked else "Пройди 4 дня предыдущего сценария"
            if unlocked and needs_lessons:
                detail = "Сначала пройди оба урока"
            self.text(detail, cards_x + 62, y + 40, 13, MUTED, width=cards_w - 165)
            self.button(f"start:{index}", (cards_x + cards_w - 94, y + 16, 78, 38), ("Учиться" if needs_lessons else "Играть") if unlocked else "Закрыто", primary=unlocked, enabled=unlocked, size=15)
        if not self.narrow:
            self.panel((24, 636, 634, 140), shadow=True)
            self.text("Твоя цель", 46, 655, 21, bold=True)
            self.paragraph("Выполняй минимум урожая каждый день. Через четыре успешных дня бак пополнится, и начнется новое испытание.", 46, 690, 586, 18)
            self.text("Рекорды: " + " / ".join(f"{days} дн." for days in v.progress["best"]), 686, 734, 15, MUTED)
            self.text("Прогресс сохраняется только в этом браузере", 686, 760, 13, MUTED)
        else:
            self.text("Рекорды: " + " / ".join(f"{days} дн." for days in v.progress["best"]) + "    Сохранено в этом браузере", 26, 975, 13, MUTED)

    def draw_game(self):
        v, s = self.view, self.view.session
        turn = v.turn
        day = s.block_index * 4 + v.block_day + 1
        self.panel((24, 88, self.width - 48, 48), "#e6eddf", None, 10)
        self.text(f"ДЕНЬ {day:02}", 42, 102, 18, GREEN, True)
        self.text(s.block.title, 152, 101, 20, bold=True, width=self.width - 365)
        self.button("challenge", (self.width - 198, 96, 158, 32), "Условия испытания", size=14, subtle=True)
        self.view.screen.blit(self.art, self.rect(self.scene))
        scene = self.scene
        self.panel((scene.x + 14, scene.y + 14, 200, 34), PAPER, None, 6)
        self.icon("leaf", scene.x + 25, scene.y + 23, 17)
        self.text("Твоя маленькая теплица", scene.x + 50, scene.y + 23, 13, GREEN)
        for index, title in enumerate(("Томаты", "Базилик")):
            x = scene.x + scene.w * (0.12 if index == 0 else 0.59)
            self.panel((x, scene.bottom - 48, 142, 32), PAPER, None, 5)
            self.text(title, x + 14, scene.bottom - 42, 16, RED if index == 0 else GREEN, True)
        self.draw_animation()
        if s.index == 1 and turn is None:
            self.button("hint", (scene.right - 164, scene.y + 14, 150, 34), "Подсказка", size=16)
        self.draw_forecast()
        if turn is not None:
            self.draw_result_strip()
        self.draw_controls()

    def draw_forecast(self):
        v, s = self.view, self.view.session
        box = self.forecast
        self.panel(box, shadow=True)
        x, y, w, h = box
        water = s.stock if v.turn is None else v.turn.result.water_left
        shown = water
        if v.turn is not None and v.motion:
            fraction = min(1, (pygame.time.get_ticks() - v.turn_started) / 700)
            shown += (v.turn.expense + v.turn.lost) * (1 - fraction)
        tank = (x + 20, y + 22, 44, 62)
        self.panel(tank, "#e2eff0", "#b4d2d8", 6)
        fill = 50 * min(1, shown / s.scenario.stock)
        if fill:
            self.panel((x + 25, y + 78 - fill, 34, fill), "#6bafc1", None, 3)
        self.text("В баке", x + 78, y + 19, 15, MUTED)
        self.text(f"{water} л", x + 78, y + 42, 32, bold=True)
        last_day = s.block_index * 4 + len(s.block.days)
        first = s.block_index * 4 + 1
        if self.narrow:
            self.text(f"+{s.scenario.refill} л после", x + 20, y + 111, 15, GREEN)
            self.text(f"дня {last_day}", x + 20, y + 134, 15, GREEN)
            self.button("forecast", (x + 196, y + 10, 240, 30), "Прогноз на четыре дня  ?", size=15, subtle=True)
            for index, day in enumerate(s.block.days):
                cx = x + 194 + index * 133
                active = index == v.block_day
                self.panel((cx, y + 50, 124, 122), SOFT if active else "#f4f4ec", None, 8)
                self.text(f"День {first + index}", cx + 12, y + 60, 17, GREEN if active else MUTED, active)
                self.icon("sun", cx + 12, y + 97, 19, AMBER)
                self.text(f"{day.hot_probability:.0%}", cx + 42, y + 94, 19)
                self.text(f"от {v.number(day.min_harvest)} кг", cx + 12, y + 135, 17, bold=True)
        else:
            self.text(f"+{s.scenario.refill} л после дня {last_day}", x + 185, y + 38, 14, GREEN, width=w - 200)
            self.button("forecast", (x + 14, y + 106, 300, 30), "Прогноз на четыре дня  ?", size=17, subtle=True)
            self.text("День", x + 23, y + 153, 14, MUTED)
            self.text("Жара", x + 122, y + 153, 14, MUTED)
            self.text("Мин. урожай", x + 220, y + 153, 14, MUTED)
            for index, day in enumerate(s.block.days):
                cy = y + 184 + index * 45
                active = index == v.block_day
                if active:
                    self.panel((x + 14, cy - 4, w - 28, 40), SOFT, None, 6)
                self.text(f"{first + index:02}", x + 25, cy + 3, 19, GREEN if active else INK, active)
                if index < v.block_day:
                    self.icon("check", x + 64, cy + 8, 17)
                self.icon("sun", x + 98, cy + 7, 18, AMBER)
                self.text(f"{day.hot_probability:.0%}", x + 124, cy + 3, 18)
                self.text(f"{v.number(day.min_harvest)} кг", x + 231, cy + 3, 18, bold=active)
            if v.turn is None:
                remainder = s.stock - sum(v.doses) // 10
                self.text(f"После полива {remainder} л / в жару {max(0, remainder - 1)} л", x + 22, y + 348, 14, MUTED)
            self.text("Жара забирает до 1 л из остатка", x + 22, y + 374, 13, MUTED)

    def stepper(self, name, x, y, width, value, enabled=True, minus=True, plus=True):
        self.panel((x, y, width, 42), "#f6f5ec", None, 7)
        self.button(f"{name}-", (x, y, 34, 42), "−", enabled=enabled and minus, size=23)
        self.button(f"{name}+", (x + width - 34, y, 34, 42), "+", enabled=enabled and plus, size=23)
        label = self.font(23, True).render(value, True, INK)
        self.view.screen.blit(label, label.get_rect(center=self.rect((x + 34, y, width - 68, 42)).center))

    def draw_controls(self):
        v, s = self.view, self.view.session
        box, goal = self.controls, self.decision
        x, y, w, _ = box
        editing = v.turn is None and not v.overlay
        total = sum(v.doses)
        self.panel(box, shadow=True)
        self.panel(goal, shadow=True)
        self.text("План полива", x + 20, y + 15, 21, bold=True)
        self.button("allocation", (x + w - 140, y + 15, 120, 29), "Как это работает?", size=13, subtle=True)
        if self.narrow:
            self.text("1. Расход на день", x + 20, y + 58, 16, MUTED)
            self.stepper("expense", x + 248, y + 51, 190, f"{total // 10} л", editing, total > 0, total < s.stock * 10)
            self.slider("expense", (x + 20, y + 90, w - 40, 24), total / max(1, s.stock * 10), editing)
            cy, cw = y + 125, (w - 60) / 2
            positions = (x + 20, x + 40 + cw)
        else:
            self.text("1. Расход на день", x + 20, y + 64, 16, MUTED)
            self.stepper("expense", x + 20, y + 100, 176, f"{total // 10} л", editing, total > 0, total < s.stock * 10)
            self.slider("expense", (x + 26, y + 156, 164, 30), total / max(1, s.stock * 10), editing)
            self.text("2. Распредели между грядками", x + 232, y + 61, 16, MUTED)
            cy, cw = y + 92, 214
            positions = (x + 232, x + 466)
        for index, (cx, name) in enumerate(zip(positions, ("Томаты", "Базилик"))):
            dose = v.doses[index]
            color = RED if index == 0 else GREEN
            self.text(name, cx, cy, 17, color, True)
            harvest = s.block.crops[index].harvest(dose / 10)
            self.text(f"{v.number(harvest)} кг", cx + cw - 74, cy, 16, MUTED, width=74)
            self.stepper(f"crop{index}", cx, cy + 28, cw, f"{v.number(dose / 10)} л", editing, dose > 0, dose < total)
        self.slider("allocation", (positions[0] + 7, cy + 82, positions[1] + cw - positions[0] - 14, 24), v.doses[0] / max(1, total), editing and total > 0, RED)
        if self.narrow:
            self.text("Перенос воды между грядками, шаг 0,1 л", x + 20, y + 246, 12, MUTED)
        gx, gy, gw, gh = goal
        target = s.day.min_harvest if v.turn is None else v.turn.target
        harvest = v.harvest()
        enough = harvest >= target - 1e-12
        self.text("Прогноз урожая" if v.turn is None else "Собрано сегодня", gx + 20, gy + 15, 16, MUTED)
        self.text(f"{v.number(harvest)} кг", gx + 20, gy + 44, 34, GREEN if enough else INK, True)
        self.text(f"из {v.number(target)} кг", gx + 20, gy + 90, 17, MUTED)
        self.meter((gx + 20, gy + 120, gw - 40, 7), harvest / max(target, 0.01), GREEN if enough else "#c4a95e")
        if v.turn is None:
            label = "Минимум выполнен" if enough else f"Не хватает {v.number(max(0, target - harvest))} кг"
            self.text(label, gx + 20, gy + 137, 14, GREEN if enough else AMBER)
            if self.narrow:
                normal = s.stock - total // 10
                self.text(f"На завтра {normal} л, в жару {max(0, normal - 1)} л", gx + 20, gy + 166, 14, MUTED, width=gw - 40)
            title = "Полить грядки"
        else:
            self.text("Минимум выполнен" if v.turn.result.successful else "Минимум не выполнен", gx + 20, gy + 137, 14, GREEN if enough else RED)
            title = "К итогам" if s.finished or s.checkpoint else "Следующий день"
        self.button("submit", (gx + 20, gy + gh - 52, gw - 40, 38), title, True, not v.overlay, size=18)

    def draw_result_strip(self):
        v, t, r = self.view, self.view.turn, self.scene
        self.panel((r.x + 14, r.y + 62, r.w - 28, 78), PAPER, None, 9)
        self.text("Урожай собран" if t.result.successful else "Урожая не хватило", r.x + 30, r.y + 72, 21, GREEN if t.result.successful else RED, True)
        weather = "Жара" if t.hot else "Обычная погода"
        self.text(f"{weather} / потеря {t.lost} л / осталось {t.result.water_left} л", r.x + 30, r.y + 108, 16, MUTED)
        if v.session.index < 2:
            self.button("result", (r.right - 178, r.y + 76, 146, 36), "Разбор хода", size=16)
        if v.session.index == 0:
            possible = v.number(t.same_expense[2])
            self.panel((r.x + 14, r.bottom - 100, r.w - 28, 38), PAPER, None, 7)
            self.text(f"При тех же {t.expense} л Лагранж дает до {possible} кг. Открой разбор, чтобы сравнить.", r.x + 28, r.bottom - 90, 14, GREEN, width=r.w - 56)

    def draw_animation(self):
        v, r = self.view, self.scene
        if not v.motion:
            return
        now = pygame.time.get_ticks()
        # Редкие блики у окон дают движение, не отвлекая от чисел
        for index in range(3):
            phase = now / 1800 + index * 2.1
            if sin(phase) > 0.5:
                x = r.x + r.w * (0.35 + index * 0.19)
                y = r.y + 36 + 12 * sin(phase)
                self.panel((x, y, 3, 7), "#fff5c8", None, 0)
        if v.turn is None:
            return
        elapsed = now - v.turn_started
        if elapsed < 850:
            for bed, dose in enumerate(v.doses):
                if not dose:
                    continue
                for index in range(12):
                    x = r.x + r.w * (0.17 + bed * 0.45 + (index % 4) * 0.055)
                    y = r.y + r.h * 0.33 + ((elapsed * 0.18 + index * 19) % (r.h * 0.42))
                    self.panel((x, y, 3, 10), "#83d6ec", None, 0)
        elif elapsed < 1800:
            phase = (elapsed - 850) / 950
            for bed, dose in enumerate(v.doses):
                if dose:
                    x = r.x + r.w * (0.26 + bed * 0.45)
                    y = r.y + r.h * 0.58 - phase * 48
                    self.icon("leaf", x, y, 16 + 10 * sin(phase * 3.14), "#e1f1a2")
                    self.text(f"+{v.number(v.session.block.crops[bed].harvest(dose / 10))} кг", x + 28, y - 4, 20, PAPER, True)

    def draw_summary(self):
        v, s, t = self.view, self.view.session, self.view.turn
        checkpoint = v.mode == "checkpoint"
        w = self.width
        self.text("Вода пополнена. Можно идти дальше." if checkpoint else "У каждого плана есть следующий шанс", 26, 105, 28, bold=True, width=w - 52)
        self.text("Контрольная точка" if checkpoint else "Итог партии", 27, 148, 17, MUTED)
        cy = 194
        card_w = (w - 66) / 2
        for index, (title, value, subtitle) in enumerate((
            ("Твой результат", s.successful_days, "успешных дней"),
            ("Расчетный план", v.comparison, "при той же погоде и испытаниях"),
        )):
            x = 24 + index * (card_w + 18)
            self.panel((x, cy, card_w, 160), shadow=True)
            self.text(title, x + 24, cy + 18, 19, MUTED)
            self.text(str(value), x + 24, cy + 48, 48, GREEN, True)
            self.text(subtitle, x + 24, cy + 119, 16, MUTED, width=card_w - 48)
        self.panel((24, 376, w - 48, 244 if not self.narrow else 380), shadow=True)
        self.text("Что произошло в последнем ходе", 48, 395, 23, bold=True)
        shortage = max(0, t.target - t.result.harvest)
        rows = [f"Полив {t.expense} л / урожай {v.number(t.result.harvest)} из {v.number(t.target)} кг",
                f"Не хватило {v.number(shortage)} кг" if shortage else "Дневной минимум выполнен",
                f"Потери от погоды {t.lost} л. Остаток после хода {t.result.water_left} л.",
                f"Лагранж при том же расходе: {v.number(t.same_expense[2])} кг. Беллман выбрал бы {t.planned_expense} л."]
        y = 439
        for row in rows:
            y = self.paragraph(row, 48, y, w - 96, 18, spacing=28) + 4
        self.button("result", (48, (701 if self.narrow else 567), 240, 34), "Посмотреть подробный разбор", size=15)
        bottom = self.height - 150
        if checkpoint:
            self.text(f"В баке {s.stock} л: остаток сохранен, добавлено {s.scenario.refill} л", 27, bottom - 8, 19, GREEN, True, width=w - 54)
        else:
            self.text("Сравнение ограничено числом сыгранных тобой дней", 27, bottom - 8, 16, MUTED)
        self.button("menu", (24, bottom + 43, 144, 48), "В меню")
        self.button("replay", (184, bottom + 43, 280, 48), "Повторить с той же погодой", size=16)
        if checkpoint:
            self.button("next_block", (w - 316, bottom + 43, 292, 48), "Следующее испытание", True, size=18)

    def draw_overlay(self):
        v = self.view
        self.actions = {}
        self.sliders = {}
        shade = pygame.Surface(v.screen.get_size(), pygame.SRCALPHA)
        shade.fill((20, 39, 29, 155))
        v.screen.blit(shade, (0, 0))
        w = min(720, self.width - 48)
        h = 622 if self.narrow else 620
        x, y = (self.width - w) / 2, (self.height - h) / 2
        self.panel((x, y, w, h), shadow=False)
        self.button("dismiss", (x + w - 64, y + 20, 40, 36), "×", size=24, subtle=True)
        titles = {"guide": "Как играть", "allocation": "Как поделить воду", "planning": "Как сохранить воду на завтра",
                  "forecast": "Как читать прогноз", "hint": "Подсказка по текущему дню", "result": "Разбор последнего хода",
                  "challenge": "Новое испытание" if v.challenge_open else "Условия испытания",
                  "risk": "Урожая не хватит", "exit": "Завершить эту партию?", "settings": "Настройки"}
        self.text(titles[v.overlay], x + 28, y + 24, 27, bold=True, width=w - 108)
        cx, cy, cw = x + 28, y + 84, w - 56
        if v.overlay in ("guide", "allocation", "planning"):
            for index, (name, label) in enumerate((("guide", "Правила"), ("allocation", "Лагранж"), ("planning", "Беллман"))):
                self.button(name, (cx + index * (cw + 12) / 3, cy, (cw - 24) / 3, 36), label, primary=v.overlay == name, size=16)
            cy += 62
            content = {
                "guide": [("1. Посмотри вперед", "Проверь запас воды, дневной минимум и прогноз до пополнения. Погода пока неизвестна."),
                          ("2. Выбери полив", "Задай общий расход в целых литрах. Затем переноси воду между грядками ползунком или кнопками с шагом 0,1 л."),
                          ("3. Проверь урожай", "Числа у грядок и общий индикатор меняются сразу. Минимум нужно выполнить каждый день. При недоборе партия заканчивается."),
                          ("4. Сохрани запас", "После полива раскрывается погода. Жара забирает до 1 л из остатка. Через четыре успеха бак пополнится, а испытание сменится.")],
                "allocation": [("Один расход, два решения", "Одинаковый полив не всегда дает лучший урожай: грядки по-разному отвечают на воду."),
                               ("Сравнивай небольшую прибавку", "Перенос выгоден, пока выигрыш одной грядки больше потери другой. Первые порции воды обычно полезнее следующих."),
                               ("Что делает метод Лагранжа", "Он ищет равенство предельных прибавок при фиксированном расходе. Если расчет выходит за границу, проверяет вариант с нулевым поливом одной грядки."),
                               ("Попробуй в игре", "Не меняя расход, передвинь ползунок и посмотри на общий урожай. После хода сравни свое распределение с расчетом.")],
                "planning": [("Сегодняшний урожай связан с завтрашним", "Слишком большой расход может помочь сейчас, но оставить слишком мало воды на следующий день."),
                             ("Что делает Беллман", "Для каждого дня и остатка он сравнивает расходы, используя лучший урожай от Лагранжа. Отдельно проверяет обычную погоду и потерю воды в жару."),
                             ("Как выбирается план", "Главная цель: больше ожидаемых успешных дней до контрольной точки. При равенстве сохраняется больше воды. Провал завершает план."),
                             ("Прогноз не обещает исход", "Ожидаемое число дней является оценкой, а не гарантией. Новое испытание открывает новые условия, и план рассчитывается заново.")],
            }
            for title, body in content[v.overlay]:
                self.text(title, cx, cy, 19, GREEN, True)
                cy = self.paragraph(body, cx, cy + 30, cw, 17, spacing=25) + 16
        elif v.overlay == "settings":
            self.text("Звук включается только по твоему нажатию", cx, cy, 19, bold=True)
            self.button("sound", (cx, cy + 46, cw, 46), "Выключить музыку и звуки" if v.sound_on else "Включить музыку и звуки", primary=v.sound_on)
            self.text("Движение", cx, cy + 126, 20, bold=True)
            self.paragraph("Капли при поливе, блики у окон и плавный уровень воды. Можно отключить, если движение мешает сосредоточиться.", cx, cy + 163, cw, 18)
            self.button("motion", (cx, cy + 259, cw, 46), "Анимации включены" if v.motion else "Анимации выключены", primary=v.motion)
            self.paragraph("Рекорды, открытые сценарии и пройденные уроки сохраняются в этом браузере. Текущая незавершенная партия после перезагрузки не сохраняется.", cx, cy + 350, cw, 17)
        elif v.overlay == "challenge":
            s = v.session
            self.text(s.block.title, cx, cy, 30, GREEN, True)
            cy = self.paragraph(s.block.description, cx, cy + 48, cw, 19) + 16
            self.text(f"Запас {s.stock} л / пополнение +{s.scenario.refill} л после дня {(s.block_index + 1) * 4}", cx, cy, 18, bold=True, width=cw)
            for i, day in enumerate(s.block.days):
                row_y = cy + 48 + i * 43
                self.panel((cx, row_y, cw, 36), SOFT if i == s.day_index else "#f4f4ec", None, 6)
                self.text(f"День {s.block_index * 4 + i + 1}", cx + 12, row_y + 7, 17)
                self.text(f"Жара {day.hot_probability:.0%}", cx + cw * 0.36, row_y + 7, 17, AMBER)
                self.text(f"Минимум {v.number(day.min_harvest)} кг", cx + cw * 0.65, row_y + 7, 17)
            note = ("После каждого хода доступно сравнение твоего распределения с Лагранжем.",
                    "Рекомендацию можно открыть кнопкой «Подсказка» после закрытия этой карточки.",
                    "Это самостоятельный сценарий. Рекомендации доступны только в итоговом разборе.")[s.index]
            self.paragraph(note, cx, cy + 240, cw, 17)
            self.button("close", (cx, y + h - 70, cw, 44), "Начать испытание" if v.challenge_open else "Вернуться к поливу", True)
        elif v.overlay in ("hint", "result"):
            s = v.session
            t = v.turn or v.last_turn
            if v.overlay == "hint":
                plan = s.plan()
                expense, days = plan.daily_water, plan.successful_days
                tomato, basil, harvest = allocate_water(expense, *s.block.crops)
                heading = "Вариант расчетного плана"
                lines = [f"Беллман: расход {expense} л сегодня", f"Лагранж: томатам {v.number(tomato)} л, базилику {v.number(basil)} л",
                         f"Урожай {v.number(harvest)} кг", f"Оценка до контрольной точки: {v.number(days)} успешных дней"]
            else:
                heading = "Твой ход и решение алгоритмов"
                lines = [f"Твой расход {t.expense} л / урожай {v.number(t.result.harvest)} кг",
                         f"Минимум {v.number(t.target)} кг / недобор {v.number(max(0, t.target - t.result.harvest))} кг",
                         f"Лагранж при том же расходе: {v.number(t.same_expense[2])} кг",
                         f"Томатам {v.number(t.same_expense[0])} л / базилику {v.number(t.same_expense[1])} л",
                         f"Беллман перед ходом: {t.planned_expense} л",
                         f"Оценка до контрольной точки: {v.number(t.planned_days)} дн."]
            self.text(heading, cx, cy, 21, GREEN, True)
            cy += 42
            for line in lines:
                cy = self.paragraph(line, cx, cy, cw, 19) + 17
            self.paragraph("Лагранж делит дневной расход. Беллман выбирает сам расход с учетом будущих дней. Расчет использует тот же прогноз, который видишь ты.", cx, y + h - 155, cw, 17)
        elif v.overlay == "forecast":
            for title, body in [("Процент означает вероятность жары", "Например, 20% не обещает обычную погоду. Решение принимается до того, как станет известен исход."),
                                ("Минимум нужен в каждый день", "Большой урожай сегодня не компенсирует завтрашний недобор. Сравни весь отрезок до пополнения."),
                                ("Жара влияет на следующий запас", "После полива из остатка пропадает до 1 л. На урожай текущего дня погода в нашей модели не влияет."),
                                ("Пополнение не обнуляет бак", "Остаток сохраняется. После каждого четвертого успешного дня к нему добавляется указанная порция воды.")]:
                self.text(title, cx, cy, 20, GREEN, True)
                cy = self.paragraph(body, cx, cy + 34, cw, 18) + 24
        elif v.overlay == "risk":
            missing = v.session.day.min_harvest - v.harvest()
            self.text(f"Не хватает {v.number(missing)} кг до минимума", cx, cy, 25, RED, True)
            self.paragraph("Если подтвердить этот полив, партия закончится. Можно вернуться и изменить расход или распределение воды.", cx, cy + 61, cw, 20, spacing=30)
            self.button("close", (cx, y + h - 136, cw, 46), "Вернуться к поливу", True)
            self.button("confirm_submit", (cx, y + h - 76, cw, 42), "Все равно завершить день", size=16)
        elif v.overlay == "exit":
            self.paragraph("Рекорд уже сохранен, но продолжить эту партию после выхода не получится. Можно посмотреть итог или вернуться к грядкам.", cx, cy, cw, 21, spacing=32)
            self.button("close", (cx, y + h - 136, cw, 46), "Продолжить партию", True)
            self.button("finish", (cx, y + h - 76, cw, 42), "Завершить и показать итог", size=16)

    def draw_lesson(self):
        v, lesson = self.view, self.view.lesson
        w = self.width
        title = "Как поделить воду" if lesson.index == 0 else "Сколько потратить сегодня"
        self.text(title, 26, 101, 28, bold=True)
        self.text("Шаг 1 из 2 / исследуй" if lesson.stage == 0 else f"Проверка: {lesson.correct_count} из 2 верных ответов подряд", 27, 143, 17, MUTED)
        if lesson.index == 0:
            self.draw_allocation_lesson()
        else:
            self.draw_planning_lesson()
        if lesson.choice is not None:
            self.text("Верно" if lesson.correct else "Пока неверно. Разбери пример и попробуй новый", 26, self.height - 42, 16, GREEN if lesson.correct else RED, width=w - 345)
        if lesson.stage == 0 or lesson.choice is not None:
            self.button("lesson_next", (w - 300, self.height - 70, 276, 46), "Проверить себя" if lesson.stage == 0 else ("Завершить урок" if lesson.complete else "Новый пример"), True)

    def draw_allocation_lesson(self):
        v, lesson = self.view, self.view.lesson
        crops = lesson.crops
        revealed = lesson.stage == 0 or lesson.choice is not None
        dose = lesson.dose / 10 if lesson.stage == 0 else (1.5 if lesson.choice == 1 else 0.5)
        graph = pygame.Rect(24, 194, self.width - 48 if self.narrow else 672, 330 if self.narrow else 386)
        self.panel(graph, shadow=True)
        x, y, w, h = graph
        self.text("Урожай каждой грядки при разном поливе", x + 20, y + 15, 18, bold=True)
        plot = pygame.Rect(x + 53, y + 74, w - 83, h - 122)
        self.text("кг", x + 16, y + 55, 14, MUTED)
        for i in range(5):
            py = plot.bottom - i * plot.h / 5
            pygame.draw.line(v.screen, LINE, self.point(plot.x, py), self.point(plot.right, py))
            self.text(str(i), x + 23, py - 10, 14, MUTED)
        for i in range(5):
            self.text(v.number(i / 2), plot.x + i * plot.w / 4 - 5, plot.bottom + 10, 14, MUTED)
        self.text("литры", plot.right - 50, plot.bottom + 10, 13, MUTED)
        for index, crop in enumerate(crops):
            color = RED if index == 0 else GREEN
            points = [self.point(plot.x + plot.w * step / 60, plot.bottom - plot.h / 5 * crop.harvest(step / 30)) for step in range(61)]
            pygame.draw.lines(v.screen, color, False, points, max(2, round(3 * self.scale)))
            if revealed:
                water = dose if index == 0 else 2 - dose
                point = self.point(plot.x + plot.w * water / 2, plot.bottom - plot.h / 5 * crop.harvest(water))
                pygame.draw.circle(v.screen, color, point, max(4, round(6 * self.scale)))
        self.text("Томаты", plot.right - 192, y + 49, 14, RED)
        self.text("Базилик", plot.right - 92, y + 49, 14, GREEN)
        tx, ty, tw = (24, 542, self.width - 48) if self.narrow else (716, 194, 380)
        self.panel((tx, ty, tw, 152 if self.narrow else 386), shadow=True)
        self.text("Всего 2 литра", tx + 20, ty + 17, 24, GREEN, True)
        message = ("Передвигай ползунок: вода переходит с одной грядки на другую, а общий расход не меняется. Следи за общим урожаем." if lesson.stage == 0 else
                   "Посмотри на новые кривые. Куда выгоднее отдать 1,5 л из двух? Нужны два верных ответа подряд. После ошибки будет новый пример.")
        if lesson.stage == 1 and lesson.choice is not None:
            better = "базилику" if lesson.reversed_crops else "томатам"
            message = f"В этих условиях больше воды выгодно отдать {better}: выигрыш этой грядки больше потери другой. Сравни общий урожай с максимумом под графиком."
        cy = self.paragraph(message, tx + 20, ty + 59, tw - 40, 18)
        if not self.narrow:
            self.paragraph("Лагранж ищет такой перенос, при котором следующая капля дает одинаковую прибавку на обеих грядках. На границе одна грядка может остаться без воды.", tx + 20, cy + 32, tw - 40, 18)
        by = 716 if self.narrow else 602
        if lesson.stage == 0:
            self.text(f"Томаты {v.number(dose)} л", 44, by, 20, RED, True)
            self.text(f"Базилик {v.number(2 - dose)} л", self.width / 2, by, 20, GREEN, True)
            self.slider("lesson", (52, by + 42, self.width - 104, 30), dose / 2, color=RED)
        else:
            self.button("choice:0", (24, by, (self.width - 64) / 2, 48), "Больше базилику", primary=lesson.choice == 0, enabled=lesson.choice is None or lesson.choice == 0)
            self.button("choice:1", (self.width / 2 + 8, by, (self.width - 64) / 2, 48), "Больше томатам", primary=lesson.choice == 1, enabled=lesson.choice is None or lesson.choice == 1)
        if revealed:
            harvest = crops[0].harvest(dose) + crops[1].harvest(2 - dose)
            optimum = allocate_water(2, *crops)
            self.text(f"Твой урожай {v.number(harvest)} кг / максимум {v.number(optimum[2])} кг", 26, by + 88, 18, GREEN, True)
            if lesson.stage == 1:
                self.text(f"Лагранж: томатам {v.number(optimum[0])} л, базилику {v.number(optimum[1])} л", 26, by + 119, 16, MUTED)

    def draw_planning_lesson(self):
        v, lesson = self.view, self.view.lesson
        stock = 4 if lesson.stage == 0 else lesson.stock
        today = Day(3, 0.5) if lesson.stage == 0 else lesson.today
        tomorrow = Day(4.5, 0.25)
        revealed = lesson.stage == 0 or lesson.choice is not None
        w = self.width
        self.panel((24, 194, w - 48, 105), shadow=True)
        self.text(f"В баке {stock} л / жара сегодня {today.hot_probability:.0%} / потеря до 1 л", 46, 213, 21, bold=True)
        self.text(f"Нужно сегодня {v.number(today.min_harvest)} кг, завтра 4,5 кг", 46, 254, 19, MUTED)
        card_w = (w - 66) / 2
        for index, expense in enumerate((1, 2)):
            x = 24 + index * (card_w + 18)
            self.panel((x, 322, card_w, 266 if self.narrow else 240), shadow=True)
            harvest = allocate_water(expense, *STANDARD_CROPS)[2]
            normal, hot = stock - expense, max(0, stock - expense - 1)
            self.text(f"План {index + 1}: потратить {expense} л", x + 20, 342, 22, GREEN, True, width=card_w - 40)
            self.text(f"Сегодня до {v.number(harvest)} кг", x + 20, 388, 19)
            self.text(f"Завтра останется {normal} л", x + 20, 423, 18, MUTED)
            self.text(f"В жару останется {hot} л", x + 20, 453, 18, AMBER)
            if revealed:
                normal_h = allocate_water(normal, *STANDARD_CROPS)[2]
                hot_h = allocate_water(hot, *STANDARD_CROPS)[2]
                expected = 0
                if harvest >= today.min_harvest:
                    expected = 1 + (1 - today.hot_probability) * (normal_h >= 4.5) + today.hot_probability * (hot_h >= 4.5)
                self.text(f"Завтра без жары / в жару: {v.number(normal_h)} / {v.number(hot_h)} кг", x + 20, 493, 16, width=card_w - 40)
                self.text(f"Ожидаемо {v.number(expected)} успешных дней", x + 20, 529, 17, GREEN, True, width=card_w - 40)
        by = 616 if self.narrow else 585
        if lesson.stage == 1:
            self.button("choice:0", (24, by, card_w, 44), "Выбрать 1 л", primary=lesson.choice == 0, enabled=lesson.choice is None or lesson.choice == 0)
            self.button("choice:1", (42 + card_w, by, card_w, 44), "Выбрать 2 л", primary=lesson.choice == 1, enabled=lesson.choice is None or lesson.choice == 1)
        if revealed:
            best = recommend(stock, (today, tomorrow), STANDARD_CROPS)
            message = ("Беллман начинает с завтрашних остатков. При каждом остатке Лагранж считает лучший урожай. Сегодня выгоднее 1 л: лишний полив не добавит успешных дней." if lesson.stage == 0 else
                       f"Беллман выбирает {best.daily_water} л. " + ("Один литр не даст нужного урожая сегодня." if best.daily_water == 2 else "Сегодня хватит 1 л. Второй литр лучше сохранить на завтра."))
            self.paragraph(message, 26, by + 67, w - 52, 18, GREEN)
