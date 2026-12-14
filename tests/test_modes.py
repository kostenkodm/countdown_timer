from datetime import datetime
import unittest

from core.engine import Stopwatch
from core.modes import parse_sequence, seconds_until


class ModesTests(unittest.TestCase):
    def test_target_today(self):
        self.assertEqual(seconds_until("13:30", datetime(2026, 12, 14, 13, 0)), 1800)

    def test_target_next_day(self):
        self.assertEqual(seconds_until("00:10", datetime(2026, 12, 14, 23, 50)), 1200)

    def test_sequence(self):
        self.assertEqual(parse_sequence("Доклад | 3:30; Вопросы | 2"), [("Доклад", 210), ("Вопросы", 120)])

    def test_invalid_sequence(self):
        for value in ("", "0", "1:60", "-1", "abc"):
            with self.assertRaises(ValueError):
                parse_sequence(value)

    def test_stopwatch_pause_resume(self):
        now = [100.0]
        timer = Stopwatch(lambda: now[0])
        timer.start()
        now[0] += 10.5
        self.assertEqual(timer.pause().remaining, 10.5)
        now[0] += 50
        self.assertEqual(timer.tick().remaining, 10.5)
        timer.resume()
        now[0] += 0.5
        self.assertEqual(timer.tick().remaining, 11)
