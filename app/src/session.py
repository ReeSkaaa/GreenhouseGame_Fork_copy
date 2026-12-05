"""Правила партии, сценарии и расчетный план"""

from dataclasses import dataclass
from random import Random

from .bellman import Day, solve_bellman
from .game import DayResult, play_day
from .lagrange import allocate_water
from .model import Crop


@dataclass(frozen=True)
class Scenario:
    title: str
    description: str
    stock: int
    refill: int
    days: tuple[Day, ...]


STANDARD_CROPS = Crop(9, 2), Crop(4, 2)
SCENARIOS = (
    Scenario("Первый полив", "Минимум одинаковый. Проверь, сколько воды нужно для каждого дня", 9, 8,
             tuple(Day(3, risk) for risk in (0.1, 0.2, 0.15, 0.2))),
    Scenario("Жара впереди", "После жаркого дня ожидается высокий минимум", 10, 8,
             (Day(3, 0.2), Day(3, 0.7), Day(5, 0.2), Day(4, 0.25))),
    Scenario("Малый запас", "Воды впритык. Учитывай отдачу обеих грядок", 8, 8,
             (Day(4.5, 0.25), Day(3, 0), Day(4.5, 0.35), Day(3, 0.25))),
)


@dataclass(frozen=True)
class Block:
    title: str
    description: str
    days: tuple[Day, ...]
    crops: tuple[Crop, Crop] = STANDARD_CROPS
    kind: int = -1


@dataclass(frozen=True)
class Turn:
    result: DayResult
    hot: bool
    lost: int
    target: float
    expense: int
    same_expense: tuple[float, float, float]
    planned_expense: int
    planned_days: float


def recommend(stock, days, crops):
    """Подставляет максимум урожая по Лагранжу в схему Беллмана"""
    return solve_bellman(stock, days, 1, lambda volume: allocate_water(volume, *crops)[2])[0, stock]


class Session:
    """Хранит ход партии и последовательность испытаний для повтора"""

    def __init__(self, index, seed):
        self.index = index
        self.seed = seed
        self.scenario = SCENARIOS[index]
        self.stock = self.scenario.stock
        self.successful_days = 0
        self.day_index = 0
        self.block_index = 0
        self.block = Block(self.scenario.title, self.scenario.description, self.scenario.days)
        self.checkpoint = False
        self.finished = False
        self.advice = None
        self.weather = Random(seed)
        self.challenges = Random(seed ^ 0x5246)

    @property
    def day(self):
        return self.block.days[self.day_index]

    def plan(self):
        if self.advice is None:
            self.advice = recommend(self.stock, self.block.days[self.day_index:], self.block.crops)
        return self.advice

    def play(self, expense, tomato_water):
        if self.checkpoint or self.finished:
            raise ValueError("Сначала завершите текущий этап.")
        if type(expense) is not int or not 0 <= expense <= self.stock or not 0 <= tomato_water <= expense:
            raise ValueError("Недопустимый объем полива.")
        decision = self.plan()
        hot = self.weather.random() < self.day.hot_probability
        tomato, basil = self.block.crops
        result = play_day(
            stock=self.stock, daily_water=expense, tomato=tomato, basil=basil,
            tomato_water=tomato_water, basil_water=expense - tomato_water,
            min_harvest=self.day.min_harvest, weather_loss=int(hot),
        )
        turn = Turn(result, hot, self.stock - expense - result.water_left, self.day.min_harvest,
                    expense, allocate_water(expense, tomato, basil), decision.daily_water, decision.successful_days)
        self.stock = result.water_left
        self.finished = not result.successful
        if result.successful:
            self.successful_days += 1
            self.checkpoint = self.day_index == len(self.block.days) - 1
            if self.checkpoint:
                self.stock += self.scenario.refill
            else:
                self.day_index += 1
        self.advice = None
        return turn

    def next_block(self):
        if not self.checkpoint:
            raise ValueError("Контрольная точка еще не достигнута.")
        self.block_index += 1
        self.day_index = 0
        self.checkpoint = False
        # Первое испытание знакомит с изменением погоды или минимума
        count = 2 if self.block_index == 1 else 3
        kind = self.challenges.choice([index for index in range(count) if index != self.block.kind])
        shift = self.challenges.randrange(2)
        crops = STANDARD_CROPS
        if kind == 0:
            title = "Жара перед сбором"
            description = "Перед высоким минимумом ожидается жаркий день"
            risks = (0.2, 0.65, 0.2, 0.25) if shift == 0 else (0.65, 0.2, 0.25, 0.2)
            goals = (3, 3, 5, 3) if shift == 0 else (3, 5, 3, 3)
        elif kind == 1:
            title = "Срочный сбор"
            description = "Сегодня требуется большой урожай. Дальше минимумы ниже"
            goals = (5, 3, 3, 4) if shift == 0 else (5, 3, 4, 3)
            risks = (0.25, 0.15, 0.3, 0.2)
        else:
            title = "Смена отдачи"
            description = "Базилик теперь быстрее прибавляет урожай при поливе"
            goals = (3, 4, 4, 3)
            risks = (0.2, 0.25, 0.2, 0.3)
            crops = Crop(7, 2), Crop(6 + shift, 1.5)
        if self.block_index >= 3:
            risks = tuple(min(0.8, risk + 0.15) for risk in risks)
            increase = min(1.8, 0.3 * (1 + (self.block_index - 3) // 2))
            goals = tuple(round(goal + increase, 2) for goal in goals)
            description = "Жара вероятнее, минимумы выше. Сравни условия в прогнозе"
        self.block = Block(title, description, tuple(Day(goal, risk) for goal, risk in zip(goals, risks)), crops, kind)

    def benchmark(self, attempts):
        """Сравнивает планы на тех же открытых прогнозах и погодных исходах"""
        trial = Session(self.index, self.seed)
        for _ in range(attempts):
            decision = trial.plan()
            allocation = allocate_water(decision.daily_water, *trial.block.crops)
            turn = trial.play(decision.daily_water, allocation[0])
            if not turn.result.successful:
                break
            if trial.checkpoint:
                trial.next_block()
        return trial.successful_days
