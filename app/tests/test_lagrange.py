"""Проверка распределения воды на контрольном примере"""

import json
from pathlib import Path
from unittest import TestCase

from app.src.lagrange import allocate_water
from app.src.model import Crop


class LagrangeTests(TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        data_path = Path(__file__).resolve().parents[1] / "data" / "example_two_days.json"
        example = json.loads(data_path.read_text(encoding="utf-8"))
        cls.tomato = Crop(**example["crops"]["tomato"])
        cls.basil = Crop(**example["crops"]["basil"])

    def test_zero_water(self) -> None:
        self.assertEqual(
            allocate_water(0, self.tomato, self.basil),
            (0.0, 0.0, 0.0),
        )

    def test_boundary_all_water_to_tomatoes(self) -> None:
        self.assertEqual(
            allocate_water(1, self.tomato, self.basil),
            (1.0, 0.0, 3.0),
        )

    def test_boundary_all_water_to_second_crop(self) -> None:
        self.assertEqual(
            allocate_water(1, self.basil, self.tomato),
            (0.0, 1.0, 3.0),
        )

    def test_interior_maximum(self) -> None:
        tomato_water, basil_water, harvest = allocate_water(2, self.tomato, self.basil)

        self.assertAlmostEqual(tomato_water, 8 / 5)
        self.assertAlmostEqual(basil_water, 2 / 5)
        self.assertAlmostEqual(tomato_water + basil_water, 2)
        self.assertAlmostEqual(harvest, 14 / 3)

    def test_invalid_daily_water(self) -> None:
        for volume in (-1, 1.5, True):
            with self.subTest(volume=volume):
                with self.assertRaises(ValueError):
                    allocate_water(volume, self.tomato, self.basil)
