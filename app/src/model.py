"""Общие расчеты урожая и запаса воды для двух алгоритмов"""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Crop:
    """Параметры прироста культуры при поливе"""

    max_harvest: float
    half_saturation: float

    def __post_init__(self) -> None:
        if not isfinite(self.max_harvest) or self.max_harvest <= 0:
            raise ValueError("Предельный прирост должен быть положительным числом.")
        if not isfinite(self.half_saturation) or self.half_saturation <= 0:
            raise ValueError("Объем половинного насыщения должен быть положительным числом.")

    def harvest(self, water: float) -> float:
        """Возвращает прирост в килограммах для заданного объема в литрах"""
        if not isfinite(water) or water < 0:
            raise ValueError("Объем полива должен быть неотрицательным числом.")
        return self.max_harvest * (water / (self.half_saturation + water))


def remaining_water(stock: int, daily_water: int, weather_loss: int) -> int:
    """Считает остаток после полива и погодных потерь до пополнения бака"""
    for value in (stock, daily_water, weather_loss):
        if type(value) is not int or value < 0:
            raise ValueError("Запас, дневной расход и потеря задаются целыми литрами от нуля.")
    if daily_water > stock:
        raise ValueError("Дневной расход не может превышать запас воды.")
    return max(0, stock - daily_water - weather_loss)
