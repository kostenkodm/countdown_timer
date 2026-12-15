import unittest
from core.engine import Countdown


class FakeClock:
    now = 100.0
    def __call__(self):
        return self.now


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.timer = Countdown(self.clock)

    def test_pause_resume_preserves_fraction(self):
        self.timer.start(60)
        self.clock.now += 12.25
        self.assertEqual(self.timer.pause().remaining, 47.75)
        self.clock.now += 500
        self.assertEqual(self.timer.tick().remaining, 47.75)
        self.timer.resume()
        self.clock.now += 0.75
        self.assertEqual(self.timer.tick().remaining, 47)

    def test_expiry_once_even_if_tick_skips_zero(self):
        self.timer.start(2)
        self.clock.now += 3.5
        self.assertTrue(self.timer.tick().expired)
        self.assertFalse(self.timer.tick().expired)
        self.timer.pause()
        self.timer.resume()
        self.assertFalse(self.timer.tick().expired)

    def test_pause_at_expiry(self):
        self.timer.start(1)
        self.clock.now += 1
        self.assertTrue(self.timer.pause().expired)
        self.assertFalse(self.timer.resume().expired)

    def test_overtime_limit(self):
        self.timer.start(1)
        self.clock.now += 301
        s = self.timer.tick()
        self.assertTrue(s.finished)
        self.assertEqual(s.state, "idle")

    def test_stop_restart(self):
        self.timer.start(10)
        self.timer.pause()
        self.timer.stop()
        self.assertEqual(self.timer.resume().state, "idle")
        self.assertEqual(self.timer.start(20).seconds, 20)

    def test_invalid_duration(self):
        for value in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                self.timer.start(value)

    def test_adjust_crosses_zero_while_paused(self):
        self.timer.start(10)
        self.timer.pause()
        self.assertTrue(self.timer.adjust(-11).expired)
        self.assertFalse(self.timer.adjust(-1).expired)
        self.assertFalse(self.timer.adjust(20).expired)
        self.assertTrue(self.timer.adjust(-20).expired)

    def test_extension_after_delayed_tick_does_not_alarm(self):
        self.timer.start(1)
        self.clock.now += 2
        self.assertFalse(self.timer.adjust(60).expired)
        self.assertFalse(self.timer.tick().expired)

    def test_adjust(self):
        self.timer.start(60)
        self.clock.now += 30
        self.assertEqual(self.timer.adjust(60).remaining, 90)
        self.assertEqual(self.timer.snapshot().progress, 1)


if __name__ == "__main__":
    unittest.main()
