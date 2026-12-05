"""Игровые экраны теплицы"""

import asyncio
from base64 import b64encode
import json
from pathlib import Path
from random import randrange
import sys

import pygame

if __package__:
    from .src.lessons import Lesson
    from .src.interface import Interface, BG
    from .src.session import SCENARIOS, Session
else:
    from src.lessons import Lesson
    from src.interface import Interface, BG
    from src.session import SCENARIOS, Session


WIDTH, HEIGHT = 1120, 800
BACKGROUND = BG
APP = Path(__file__).resolve().parent
STORAGE_KEY = "greenhouse-progress-v1"


def display_number(value):
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")


class DayScreen:
    """Принимает действия игрока и передает результат интерфейсу"""

    number = staticmethod(display_number)

    def __init__(self, screen, browser=None):
        self.browser = browser
        self.screen = screen
        self.assets = APP / "assets"
        self.mode = "menu"
        self.lesson = None
        self.session = None
        self.last_turn = None
        self.turn = None
        self.overlay = None
        self.dragging = None
        self.challenge_open = False
        self.motion = True
        self.progress = {"mastered": [], "unlocked": 1, "best": [0, 0, 0]}
        if browser is not None:
            try:
                saved = browser.localStorage.getItem(STORAGE_KEY)
                if isinstance(saved, str):
                    self.progress.update(json.loads(saved))
                self.motion = not bool(browser.matchMedia("(prefers-reduced-motion: reduce)").matches)
            except (ValueError, TypeError, AttributeError):
                pass
        self.sound_on = False
        self.water_sound = None
        self.music = None
        self.art_source = pygame.image.load(self.assets / "greenhouse.png").convert()
        self.ui = Interface(self)

    def save(self):
        if self.browser is not None:
            try:
                self.browser.localStorage.setItem(STORAGE_KEY, json.dumps(self.progress))
            except (ValueError, TypeError):
                pass

    def toggle_sound(self):
        self.sound_on = not self.sound_on
        if self.browser is not None:
            if self.sound_on:
                if self.music is None:
                    self.music = self.browser_audio("music", volume=0.18, loop=True)
                    self.water_sound = self.browser_audio("water", volume=0.25, loop=False)
                self.music.play()
            elif self.music is not None:
                self.music.pause()
                self.water_sound.pause()
            return
        if not self.sound_on:
            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
                self.water_sound.stop()
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            if self.water_sound is None:
                self.water_sound = pygame.mixer.Sound(APP / "assets" / "water.ogg")
                self.water_sound.set_volume(0.25)
                pygame.mixer.music.load(APP / "assets" / "music.ogg")
            pygame.mixer.music.set_volume(0.18)
            pygame.mixer.music.play(-1)
        except pygame.error:
            self.sound_on = False

    def browser_audio(self, name, *, volume, loop):
        audio = self.browser.document.createElement("audio")
        data = b64encode((APP / "assets" / f"{name}.ogg").read_bytes()).decode("ascii")
        audio.src = f"data:audio/ogg;base64,{data}"
        audio.volume = volume
        audio.loop = loop
        audio.hidden = True
        self.browser.document.body.appendChild(audio)
        return audio

    def play_water(self):
        if self.browser is not None:
            self.water_sound.currentTime = 0
        self.water_sound.play()

    def start(self, index, seed=None):
        self.session = Session(index, randrange(2 ** 32) if seed is None else seed)
        self.mode = "game"
        self.last_turn = None
        self.prepare_day(challenge=True)

    def prepare_day(self, challenge=False):
        self.challenge_open = challenge
        self.overlay = "challenge" if challenge else None
        self.doses = [0, 0]
        self.turn = None
        self.block_day = self.session.day_index
        self.dragging = None
        self.ui.focus = None

    def resize(self, screen):
        self.screen = screen
        self.ui.resize()
        self.dragging = None

    def draw(self):
        self.ui.draw()

    def adjust_expense(self, change):
        old_total = sum(self.doses)
        new_total = min(self.session.stock * 10, max(0, old_total + change))
        tomato = round(self.doses[0] * new_total / old_total) if old_total else new_total // 2
        self.doses = [tomato, new_total - tomato]

    def click(self, position):
        for name, rect in self.ui.sliders.items():
            if rect.inflate(8, 12).collidepoint(position):
                self.dragging = name
                self.drag(position)
                return
        for action, rect in self.ui.actions.items():
            if rect.collidepoint(position):
                self.act(action)
                return

    def drag(self, position):
        rect = self.ui.sliders.get(self.dragging)
        if rect is None or self.overlay:
            return
        fraction = min(1, max(0, (position[0] - rect.x) / rect.w))
        if self.dragging == "expense":
            total = round(fraction * self.session.stock) * 10
            self.adjust_expense(total - sum(self.doses))
        elif self.dragging == "allocation":
            total = sum(self.doses)
            tomato = round(total * fraction)
            self.doses = [tomato, total - tomato]
        elif self.dragging == "lesson":
            self.lesson.dose = round(fraction * 20)

    def key(self, event):
        if event.key == pygame.K_ESCAPE:
            self.act("close" if self.overlay else "back")
        elif event.key == pygame.K_TAB:
            keys = list(self.ui.actions)
            if keys:
                index = keys.index(self.ui.focus) if self.ui.focus in keys else -1
                delta = -1 if event.mod & pygame.KMOD_SHIFT else 1
                self.ui.focus = keys[(index + delta) % len(keys)]
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE) and self.ui.focus in self.ui.actions:
            self.act(self.ui.focus)

    def act(self, action):
        self.dragging = None
        self.ui.focus = None
        if action in ("close", "dismiss"):
            self.overlay = None
            self.challenge_open = False
        elif action == "sound":
            self.toggle_sound()
        elif action == "motion":
            self.motion = not self.motion
        elif action in ("guide", "allocation", "planning", "forecast", "settings", "challenge", "result"):
            self.overlay = action
        elif action == "hint":
            if self.mode == "game" and self.session.index == 1 and self.turn is None:
                self.overlay = action
        elif action in ("back", "menu"):
            if self.mode == "game" and self.last_turn is not None:
                self.overlay = "exit"
            else:
                self.overlay = None
                self.mode = "menu"
        elif action == "finish":
            self.overlay = None
            self.finish("summary")
        elif action.startswith("lesson:"):
            self.lesson = Lesson(int(action.split(":")[1]))
            self.mode = "lesson"
        elif action.startswith("start:"):
            index = int(action.split(":")[1])
            if index < self.progress["unlocked"]:
                missing = [number for number in (0, 1) if number not in self.progress["mastered"]]
                if index > 0 and missing:
                    self.lesson = Lesson(missing[0])
                    self.mode = "lesson"
                else:
                    self.start(index)
        elif action == "lesson_next":
            if self.lesson.stage == 0:
                self.lesson.new_question()
            elif self.lesson.complete:
                if self.lesson.index not in self.progress["mastered"]:
                    self.progress["mastered"].append(self.lesson.index)
                    self.save()
                self.mode = "menu"
            elif self.lesson.choice is not None:
                self.lesson.new_question()
        elif action.startswith("choice:"):
            self.lesson.answer(int(action.split(":")[1]))
        elif action == "replay":
            self.start(self.session.index, self.session.seed)
        elif action == "next_block":
            self.session.next_block()
            self.mode = "game"
            self.prepare_day(challenge=True)
        elif action == "submit":
            if self.turn is None:
                if self.harvest() < self.session.day.min_harvest - 1e-12:
                    self.overlay = "risk"
                else:
                    self.submit()
            elif self.session.finished or self.session.checkpoint:
                self.finish("summary" if self.session.finished else "checkpoint")
            else:
                self.prepare_day()
        elif action == "confirm_submit":
            self.overlay = None
            self.submit()
        elif self.mode == "game" and self.turn is None:
            if action.startswith("expense"):
                self.adjust_expense(10 if action.endswith("+") else -10)
            elif action.startswith("crop"):
                index = int(action[4])
                change = 1 if action.endswith("+") else -1
                if 0 <= self.doses[index] + change <= sum(self.doses):
                    self.doses[index] += change
                    self.doses[1 - index] -= change
        # Новый набор областей должен соответствовать экрану до следующего события
        self.draw()

    def harvest(self):
        return sum(crop.harvest(dose / 10) for crop, dose in zip(self.session.block.crops, self.doses))

    def finish(self, mode):
        self.turn = self.last_turn
        attempts = self.session.successful_days + int(self.session.finished)
        self.comparison = self.session.benchmark(attempts)
        self.mode = mode

    def submit(self):
        expense = sum(self.doses) // 10
        self.turn = self.session.play(expense, self.doses[0] / 10)
        self.last_turn = self.turn
        self.turn_started = pygame.time.get_ticks()
        if self.sound_on and expense:
            self.play_water()
        index = self.session.index
        best = self.progress["best"]
        best[index] = max(best[index], self.session.successful_days)
        if self.session.checkpoint:
            self.progress["unlocked"] = min(len(SCENARIOS), max(self.progress["unlocked"], index + 2))
        self.save()


def browser_viewport(browser):
    density = float(browser.devicePixelRatio)
    width = max(1, round(browser.innerWidth * density))
    height = max(1, round(browser.innerHeight * density))
    return width, height, density


def fit_browser_canvas(style, viewport):
    width, height, density = viewport
    style.setProperty("--game-width", f"{width / density}px")
    style.setProperty("--game-height", f"{height / density}px")
    style.setProperty("width", f"{width / density}px", "important")
    style.setProperty("height", f"{height / density}px", "important")


async def main():
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_caption("Теплица")
    browser = None
    if sys.platform == "emscripten":
        from platform import window

        browser = window
        browser.document.title = "Теплица"
        browser.document.body.style.setProperty("background", BACKGROUND, "important")
        browser.document.body.style.setProperty("overflow", "hidden", "important")
        style = browser.document.getElementById("canvas").style
        stylesheet = browser.document.createElement("style")
        stylesheet.textContent = (
            "html body canvas#canvas {position:fixed!important;inset:0 auto auto 0!important;"
            "margin:0!important;width:var(--game-width)!important;height:var(--game-height)!important;"
            "max-width:none!important;max-height:none!important;transform:none!important}"
        )
        browser.document.head.appendChild(stylesheet)
        for key, value in (
            ("position", "fixed"), ("inset", "0 auto auto 0"), ("margin", "0"),
            ("max-width", "none"), ("max-height", "none"), ("transform", "none"),
        ):
            style.setProperty(key, value, "important")

    viewport = browser_viewport(browser) if browser is not None else (WIDTH, HEIGHT, 1)
    if browser is not None:
        fit_browser_canvas(style, viewport)
    screen = pygame.display.set_mode(viewport[:2], 0 if browser else pygame.RESIZABLE)
    view = DayScreen(screen, browser=browser)
    if browser is not None:
        loading_screen = browser.document.getElementById("loading-screen")
        if loading_screen:
            loading_screen.style.display = "none"
    clock = pygame.time.Clock()
    running = True
    while running:
        if browser is not None:
            new_viewport = browser_viewport(browser)
            if new_viewport != viewport:
                viewport = new_viewport
                fit_browser_canvas(style, viewport)
                screen = pygame.display.set_mode(viewport[:2], 0 if browser else pygame.RESIZABLE)
                view.resize(screen)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                view.click(event.pos)
            elif event.type == pygame.MOUSEMOTION and view.dragging:
                view.drag(event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                view.dragging = None
            elif event.type == pygame.KEYDOWN:
                view.key(event)
            elif event.type == pygame.VIDEORESIZE and browser is None:
                screen = pygame.display.set_mode(event.size, pygame.RESIZABLE)
                view.resize(screen)
        view.draw()
        pygame.display.flip()
        clock.tick(30)
        await asyncio.sleep(0)
    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
