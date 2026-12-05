"""Состояние интерактивного урока перед проверкой и после ответа"""

from random import Random

from .bellman import Day
from .session import STANDARD_CROPS, recommend
from .model import Crop


class Lesson:
    """Сначала позволяет исследовать пример, затем выбрать решение"""

    def __init__(self, index, seed=None):
        self.index = index
        self.stage = 0
        self.choice = None
        self.dose = 10
        self.random = Random(seed)
        self.correct_count = 0
        self.correct = False
        self.reversed_crops = True
        self.allocation_crops = STANDARD_CROPS[::-1]
        self.stock = 5
        self.today = Day(3.8, 0.75)
        self.tomorrow = Day(4.5, 0.25)

    @property
    def crops(self):
        return self.allocation_crops if self.stage else STANDARD_CROPS

    @property
    def complete(self):
        return self.correct_count >= 2

    def new_question(self):
        self.stage = 1
        self.choice = None
        self.correct = False
        variants = [(Crop(high, 2), Crop(low, 2)) for high in (8, 9, 10) for low in (3, 4)]
        variants += [pair[::-1] for pair in variants]
        self.allocation_crops = self.random.choice([pair for pair in variants if pair != self.allocation_crops])
        self.reversed_crops = self.allocation_crops[0].max_harvest < self.allocation_crops[1].max_harvest
        plans = [(stock, Day(goal, risk)) for stock in (4, 5) for goal in (2.8, 3.0, 3.6, 3.8) for risk in (0.25, 0.5, 0.75)]
        self.stock, self.today = self.random.choice([plan for plan in plans if plan != (self.stock, self.today)])

    def answer(self, choice):
        if self.stage != 1 or self.choice is not None:
            return
        self.choice = choice
        if self.index == 0:
            crops = self.crops
            harvests = [crops[0].harvest(dose) + crops[1].harvest(2 - dose) for dose in (0.5, 1.5)]
            expected = int(harvests[1] > harvests[0])
        else:
            expected = recommend(self.stock, (self.today, self.tomorrow), STANDARD_CROPS).daily_water - 1
        self.correct = choice == expected
        self.correct_count = self.correct_count + 1 if self.correct else 0
