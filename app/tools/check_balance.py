"""Сравнение стратегий на одинаковых погодных последовательностях"""

from random import Random
from statistics import mean

from app.src.session import Session
from app.src.lagrange import allocate_water


def choose(session, strategy, random):
    crops = session.block.crops
    if strategy == "bellman":
        expense = session.plan().daily_water
        return expense, allocate_water(expense, *crops)[0]
    if strategy == "random":
        expense = random.randint(1, session.stock) if session.stock else 0
        return expense, random.randint(0, expense * 10) / 10
    if strategy == "fixed":
        expense = min(2, session.stock)
        return expense, allocate_water(expense, *crops)[0]
    for expense in range(session.stock + 1):
        doses = [expense / 2] if strategy == "equal" else [step / 10 for step in range(expense * 10 + 1)]
        for tomato in doses:
            if crops[0].harvest(tomato) + crops[1].harvest(expense - tomato) >= session.day.min_harvest - 1e-12:
                return expense, tomato
    return 0, 0


def run(seeds=100, horizon=12):
    rows = []
    for index in range(3):
        for strategy in ("bellman", "random", "equal", "fixed", "green_indicator"):
            results = []
            for seed in range(seeds):
                session = Session(index, seed)
                random = Random(seed ^ 8371)
                for _ in range(horizon):
                    expense, tomato = choose(session, strategy, random)
                    if not session.play(expense, tomato).result.successful:
                        break
                    if session.checkpoint:
                        session.next_block()
                results.append(session.successful_days)
            rows.append((index + 1, strategy, round(mean(results), 2), sum(x >= 4 for x in results), sum(x >= horizon for x in results)))
    return rows


if __name__ == "__main__":
    print("scenario strategy mean_days reached_4 reached_12 (100 seeds)")
    for row in run():
        print(*row)
