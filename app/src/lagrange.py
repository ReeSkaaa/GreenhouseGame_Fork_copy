"""Распределение дневного полива методом множителей Лагранжа"""

from math import isclose, sqrt

if __package__:
    from .model import Crop
else:
    from model import Crop


def allocate_water(
    daily_water: int,
    tomato: Crop,
    basil: Crop,
) -> tuple[float, float, float]:
    """Возвращает полив томатов, полив базилика и общий прирост урожая"""
    if type(daily_water) is not int or daily_water < 0:
        raise ValueError("Дневной расход задается целым числом литров от нуля.")

    tomato_weight = sqrt(tomato.max_harvest * tomato.half_saturation)
    basil_weight = sqrt(basil.max_harvest * basil.half_saturation)
    # во внутренней точке предельные приросты обеих культур равны
    candidate = (
        tomato_weight * (basil.half_saturation + daily_water)
        - basil_weight * tomato.half_saturation
    ) / (tomato_weight + basil_weight)

    # за пределами допустимого отрезка максимум лежит на ближайшей границе
    tomato_water = min(float(daily_water), max(0.0, candidate))
    if isclose(tomato_water, 0.0, rel_tol=0.0, abs_tol=1e-12):
        tomato_water = 0.0
    elif isclose(tomato_water, daily_water, rel_tol=0.0, abs_tol=1e-12):
        tomato_water = float(daily_water)
    basil_water = daily_water - tomato_water
    harvest = tomato.harvest(tomato_water) + basil.harvest(basil_water)
    return tomato_water, basil_water, harvest
