"""Планирование полива до ближайшей контрольной точки"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import isclose, isfinite
from typing import Literal

if __package__:
    from .model import remaining_water
else:
    from model import remaining_water


@dataclass(frozen=True)
class Day:
    """Минимум урожая и вероятность жары в один день"""

    min_harvest: float
    hot_probability: float

    def __post_init__(self) -> None:
        if not isfinite(self.min_harvest) or self.min_harvest < 0:
            raise ValueError("Минимум урожая должен быть неотрицательным числом.")
        if not 0 <= self.hot_probability <= 1:
            raise ValueError("Вероятность жары должна лежать от 0 до 1.")


@dataclass(frozen=True)
class Decision:
    """Рекомендуемый расход и оценка продолжения из данного состояния"""

    daily_water: int
    successful_days: float
    checkpoint_water: float


def solve_bellman(
    initial_water: int,
    days: Sequence[Day],
    hot_day_loss: int,
    best_harvest: Callable[[int], float],
    *,
    criterion: Literal["expected", "guaranteed"] = "expected",
) -> dict[tuple[int, int], Decision]:
    """Возвращает решения по состояниям (день от нуля, остаток в литрах)"""
    remaining_water(initial_water, 0, hot_day_loss)
    if criterion not in ("expected", "guaranteed"):
        raise ValueError("Выберите критерий expected или guaranteed.")
    if not days:
        return {}

    harvest_by_water = [best_harvest(volume) for volume in range(initial_water + 1)]
    if any(not isfinite(harvest) or harvest < 0 for harvest in harvest_by_water):
        raise ValueError("Урожай для каждого расхода должен быть неотрицательным числом.")

    # на контрольной точке считаем остаток до пополнения
    next_values = [(0.0, float(stock)) for stock in range(initial_water + 1)]
    decisions = {}
    for day_index in range(len(days) - 1, -1, -1):
        day = days[day_index]
        probability = day.hot_probability
        values = []
        for stock in range(initial_water + 1):
            # если все расходы ведут к провалу, выбираем нулевой расход
            best = (0.0, 0.0)
            best_volume = 0
            for volume in range(stock + 1):
                harvest = harvest_by_water[volume]
                if harvest < day.min_harvest and not isclose(harvest, day.min_harvest, rel_tol=1e-12):
                    continue

                normal_stock = remaining_water(stock, volume, 0)
                hot_stock = remaining_water(stock, volume, hot_day_loss)
                normal = next_values[normal_stock]
                hot = next_values[hot_stock]
                if probability == 0:
                    continuation = normal
                elif probability == 1:
                    continuation = hot
                elif criterion == "guaranteed":
                    continuation = min(normal, hot)
                else:
                    continuation = (
                        (1 - probability) * normal[0] + probability * hot[0],
                        (1 - probability) * normal[1] + probability * hot[1],
                    )

                candidate = (1 + continuation[0], continuation[1])
                days_tied = isclose(candidate[0], best[0], abs_tol=1e-12, rel_tol=0)
                more_days = not days_tied and candidate[0] > best[0]
                more_water = days_tied and candidate[1] > best[1] + 1e-12
                if more_days or more_water:
                    best = candidate
                    best_volume = volume

            values.append(best)
            decisions[day_index, stock] = Decision(best_volume, *best)
        next_values = values

    return decisions
