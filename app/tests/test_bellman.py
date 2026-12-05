"""Проверка планирования полива на небольших сценариях"""

import json
from pathlib import Path
from unittest import TestCase

from app.src.bellman import Day, Decision, solve_bellman


class BellmanTests(TestCase):
    def test_two_day_worked_example(self) -> None:
        example_path = Path(__file__).resolve().parents[1] / "data" / "example_two_days.json"
        example = json.loads(example_path.read_text(encoding="utf-8"))
        days = [Day(**day) for day in example["days"]]
        harvest_by_water = (0.0, 3.0, 14 / 3, 41 / 7, 27 / 4)

        expected = solve_bellman(example["initial_water"], days, example["hot_day_loss"], harvest_by_water.__getitem__)
        guaranteed = solve_bellman(
            example["initial_water"], days, example["hot_day_loss"], harvest_by_water.__getitem__, criterion="guaranteed"
        )

        self.assertEqual(expected[0, 4], Decision(1, 2.0, 3 / 8))
        self.assertEqual(guaranteed[0, 4], Decision(1, 2.0, 0.0))
        self.assertEqual(expected[0, 3], Decision(1, 1.5, 0.0))
        self.assertEqual(guaranteed[0, 3], Decision(1, 1.0, 0.0))

    def test_failure_stops_the_party(self) -> None:
        decisions = solve_bellman(3, [Day(4, 0), Day(1, 0)], 1, float)

        self.assertEqual(decisions[0, 3], Decision(0, 0.0, 0.0))

    def test_checkpoint_water_breaks_a_tie(self) -> None:
        decisions = solve_bellman(4, [Day(1, 0.5)], 1, float)

        self.assertEqual(decisions[0, 4], Decision(1, 1.0, 2.5))

    def test_smaller_expense_breaks_a_full_tie(self) -> None:
        decisions = solve_bellman(4, [Day(1, 1)], 4, float)

        self.assertEqual(decisions[0, 4], Decision(1, 1.0, 0.0))

    def test_guaranteed_criterion_excludes_an_impossible_weather_outcome(self) -> None:
        for probability, days_survived in ((0.0, 2.0), (1.0, 1.0)):
            with self.subTest(probability=probability):
                decisions = solve_bellman(2, [Day(1, probability), Day(1, 0)], 1, float, criterion="guaranteed")
                self.assertEqual(decisions[0, 2].successful_days, days_survived)
