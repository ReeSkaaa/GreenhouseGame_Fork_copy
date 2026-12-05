"""Расчет результата одного игрового дня"""

from dataclasses import dataclass
from math import isclose, isfinite

if __package__:
    from .model import Crop, remaining_water
else:
    from model import Crop, remaining_water


@dataclass(frozen=True)
class DayResult:
    """Урожай, результат дня и запас воды после погодных потерь"""

    harvest: float
    successful: bool
    water_left: int


def play_day(
    *,
    stock: int,
    daily_water: int,
    tomato: Crop,
    basil: Crop,
    tomato_water: float,
    basil_water: float,
    min_harvest: float,
    weather_loss: int,
) -> DayResult:
    """Проверяет ход и считает итог до пополнения бака"""
    if not isfinite(min_harvest) or min_harvest < 0:
        raise ValueError("Минимум урожая должен быть неотрицательным числом.")

    water_left = remaining_water(stock, daily_water, weather_loss)
    harvest = tomato.harvest(tomato_water) + basil.harvest(basil_water)
    if not isclose(tomato_water + basil_water, daily_water, rel_tol=1e-12):
        raise ValueError("Полив двух грядок должен в сумме давать дневной расход.")

    successful = harvest >= min_harvest or isclose(harvest, min_harvest, rel_tol=1e-12)
    return DayResult(harvest, successful, water_left)
