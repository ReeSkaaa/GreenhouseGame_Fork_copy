"""Проверки ручного хода на одном игровом дне"""

from unittest import TestCase

from app.src.game import DayResult, play_day
from app.src.model import Crop


class GameTests(TestCase):
    def setUp(self) -> None:
        self.turn = {
            "stock": 4,
            "daily_water": 1,
            "tomato": Crop(9, 2),
            "basil": Crop(4, 2),
            "tomato_water": 1,
            "basil_water": 0,
            "min_harvest": 3,
            "weather_loss": 0,
        }

    def test_harvest_equal_to_minimum_is_successful(self) -> None:
        self.assertEqual(play_day(**self.turn), DayResult(3.0, True, 3))

    def test_heat_reduces_water_left_without_changing_harvest(self) -> None:
        self.turn["weather_loss"] = 1
        self.assertEqual(play_day(**self.turn), DayResult(3.0, True, 2))

    def test_harvest_below_minimum_fails_the_day(self) -> None:
        self.turn["min_harvest"] = 4.5
        self.assertEqual(play_day(**self.turn), DayResult(3.0, False, 3))

    def test_fractional_split_and_loss_capped_at_water_left(self) -> None:
        self.turn.update(stock=2, daily_water=2, tomato_water=1.6, basil_water=0.4, weather_loss=1)
        result = play_day(**self.turn)
        self.assertAlmostEqual(result.harvest, 14 / 3)
        self.assertTrue(result.successful)
        self.assertEqual(result.water_left, 0)

    def test_expense_above_available_stock_is_rejected(self) -> None:
        self.turn.update(daily_water=5, tomato_water=5)
        with self.assertRaises(ValueError):
            play_day(**self.turn)

    def test_split_must_match_the_daily_expense(self) -> None:
        self.turn["basil_water"] = 0.5
        with self.assertRaises(ValueError):
            play_day(**self.turn)
