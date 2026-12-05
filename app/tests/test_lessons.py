"""Проверка учебных примеров и учета правильных ответов"""

from unittest import TestCase

from app.src.lessons import Lesson
from app.src.session import STANDARD_CROPS, recommend


class LessonTests(TestCase):
    def test_generated_plans_have_a_valid_answer(self):
        lesson = Lesson(1, seed=19)
        answers = set()
        for _ in range(80):
            lesson.new_question()
            answer = recommend(lesson.stock, (lesson.today, lesson.tomorrow), STANDARD_CROPS).daily_water - 1
            self.assertIn(answer, (0, 1))
            lesson.answer(answer)
            self.assertTrue(lesson.correct)
            answers.add(answer)
        self.assertEqual(answers, {0, 1})

    def test_error_resets_streak_and_same_question_is_not_counted_twice(self):
        lesson = Lesson(0, seed=13)
        lesson.new_question()
        answer = 0 if lesson.reversed_crops else 1
        lesson.answer(answer)
        lesson.answer(answer)
        self.assertEqual(lesson.correct_count, 1)
        lesson.new_question()
        lesson.answer(1 if lesson.reversed_crops else 0)
        self.assertEqual(lesson.correct_count, 0)
        self.assertFalse(lesson.complete)
