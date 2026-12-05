"""Проверка игрового пути и действий при изменении размера окна"""

import os
from unittest import TestCase

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from app.main import DayScreen


class InterfaceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.view = DayScreen(pygame.display.set_mode((1120, 800)))
        self.view.draw()

    def press(self, action):
        self.view.draw()
        self.view.click(self.view.ui.actions[action].center)

    def begin(self, index=0):
        self.view.start(index, seed=12)
        self.view.draw()
        self.press("close")

    def test_challenge_and_help_block_underlying_controls(self):
        self.view.start(0, seed=12)
        self.view.draw()
        self.assertNotIn("submit", self.view.ui.actions)
        self.assertFalse(self.view.ui.sliders)
        self.press("dismiss")
        self.assertIn("submit", self.view.ui.actions)
        self.press("guide")
        self.assertNotIn("submit", self.view.ui.actions)
        self.press("dismiss")
        self.assertEqual(self.view.session.successful_days, 0)

    def test_invalid_harvest_requires_confirmation_and_allows_cancel(self):
        self.begin()
        self.press("submit")
        self.assertEqual(self.view.overlay, "risk")
        self.assertFalse(self.view.session.finished)
        self.press("close")
        self.assertEqual(self.view.mode, "game")
        self.press("submit")
        self.press("confirm_submit")
        self.assertTrue(self.view.session.finished)
        self.press("submit")
        self.assertEqual(self.view.mode, "summary")

    def test_sliders_preserve_water_balance_at_both_layouts(self):
        self.begin()
        for size in ((1440, 900), (676, 773)):
            self.view.resize(pygame.display.set_mode(size))
            self.view.draw()
            expense = self.view.ui.sliders["expense"]
            self.view.click(expense.center)
            self.view.drag((expense.right, expense.centery))
            self.assertEqual(sum(self.view.doses), self.view.session.stock * 10)
            self.view.draw()
            split = self.view.ui.sliders["allocation"]
            self.view.click(split.center)
            self.view.drag((split.left, split.centery))
            self.assertEqual(self.view.doses[0], 0)
            self.view.drag((split.right, split.centery))
            self.assertEqual(self.view.doses[1], 0)
            self.assertEqual(sum(self.view.doses), self.view.session.stock * 10)

    def test_checkpoint_opens_next_challenge_and_replay_keeps_seed(self):
        self.begin()
        outcomes = []
        for _ in range(4):
            self.press("expense+")
            self.view.doses = [10, 0]
            self.press("submit")
            outcomes.append(self.view.turn.hot)
            self.press("submit")
        self.assertEqual(self.view.mode, "checkpoint")
        self.assertEqual(self.view.progress["unlocked"], 2)
        self.assertEqual(self.view.session.stock, 9 - 4 - sum(outcomes) + 8)
        self.press("next_block")
        self.assertEqual(self.view.session.block_index, 1)
        self.assertEqual(self.view.overlay, "challenge")
        self.press("close")
        self.press("back")
        self.press("finish")
        self.press("replay")
        self.assertEqual(self.view.session.seed, 12)
        self.assertEqual(self.view.session.successful_days, 0)

    def test_hint_availability_decreases_with_difficulty(self):
        for index in range(3):
            self.begin(index)
            self.assertEqual("hint" in self.view.ui.actions, index == 1)
            self.view.doses = [16, 4]
            self.press("submit")
            self.assertEqual("result" in self.view.ui.actions, index < 2)

    def test_lesson_requires_answer_before_completion(self):
        self.press("lesson:0")
        self.assertIn("lesson", self.view.ui.sliders)
        self.press("lesson_next")
        self.assertNotIn("lesson_next", self.view.ui.actions)
        self.assertNotIn("lesson", self.view.ui.sliders)
        for _ in range(2):
            answer = 0 if self.view.lesson.reversed_crops else 1
            self.press(f"choice:{answer}")
            self.press("lesson_next")
        self.assertIn(0, self.view.progress["mastered"])
        self.assertEqual(self.view.mode, "menu")

    def test_wrong_answer_cannot_complete_lesson(self):
        self.press("lesson:0")
        self.press("lesson_next")
        wrong = 1 if self.view.lesson.reversed_crops else 0
        self.press(f"choice:{wrong}")
        self.press("lesson_next")
        self.assertEqual(self.view.mode, "lesson")
        self.assertIsNone(self.view.lesson.choice)
        self.assertNotIn(0, self.view.progress["mastered"])

    def test_advanced_scenario_requires_verified_lessons(self):
        self.view.progress["unlocked"] = 3
        self.press("start:2")
        self.assertEqual(self.view.mode, "lesson")
        self.assertEqual(self.view.lesson.index, 0)

    def test_controls_remain_inside_the_viewport(self):
        for size in ((1366, 768), (1920, 1080), (676, 773)):
            self.view.resize(pygame.display.set_mode(size))
            for mode in ("menu", "game", "lesson"):
                self.view.start(0, 12)
                self.view.act("close")
                if mode == "lesson":
                    self.view.act("lesson:1")
                else:
                    self.view.mode = mode
                self.view.draw()
                for action, rect in self.view.ui.actions.items():
                    self.assertTrue(self.view.screen.get_rect().contains(rect), (size, mode, action))
