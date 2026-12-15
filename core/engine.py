"""GUI-independent countdown with monotonic timing."""
from dataclasses import dataclass
from math import ceil, isfinite
from time import monotonic


@dataclass(frozen=True)
class Snapshot:
    state: str
    remaining: float
    duration: float
    expired: bool = False
    finished: bool = False

    @property
    def seconds(self):
        return ceil(self.remaining)

    @property
    def progress(self):
        return max(0.0, min(1.0, self.remaining / self.duration)) if self.duration else 0.0


class Countdown:
    def __init__(self, clock=monotonic, overtime=300):
        self.clock = clock
        self.overtime = overtime
        self.stop()

    def stop(self):
        self.state = "idle"
        self.duration = 0.0
        self.remaining = 0.0
        self.deadline = None
        self.signaled = False

    def start(self, seconds):
        if not isfinite(seconds) or seconds <= 0:
            raise ValueError("Duration must be positive and finite")
        self.stop()
        self.duration = self.remaining = float(seconds)
        self.deadline = self.clock() + self.remaining
        self.state = "running"
        return self.snapshot()

    def snapshot(self):
        return Snapshot(self.state, self.remaining, self.duration)

    def tick(self):
        if self.state != "running":
            return self.snapshot()
        self.remaining = self.deadline - self.clock()
        expired = self.remaining <= 0 and not self.signaled
        if expired:
            self.signaled = True
        if self.remaining <= -self.overtime:
            self.stop()
            return Snapshot("idle", 0.0, 0.0, expired, True)
        return Snapshot(self.state, self.remaining, self.duration, expired)

    def pause(self):
        snap = self.tick()
        if self.state == "running":
            self.state = "paused"
        return Snapshot(self.state, self.remaining, self.duration, snap.expired, snap.finished)

    def resume(self):
        if self.state == "paused":
            self.deadline = self.clock() + self.remaining
            self.state = "running"
        return self.snapshot()

    def adjust(self, seconds):
        if self.state == "idle":
            return self.snapshot()
        snap = self.tick()
        if snap.finished:
            return snap
        self.remaining += seconds
        self.duration = max(self.duration, self.remaining, 1.0)
        if self.state == "running":
            self.deadline = self.clock() + self.remaining
        if self.remaining > 0:
            self.signaled = False
            return self.snapshot()
        expired = snap.expired or not self.signaled
        self.signaled = True
        if self.remaining <= -self.overtime:
            self.stop()
            return Snapshot("idle", 0.0, 0.0, expired, True)
        return Snapshot(self.state, self.remaining, self.duration, expired)


class Stopwatch:
    """Elapsed time with the same state/snapshot contract as Countdown."""
    overtime = 300
    signaled = False

    def __init__(self, clock=monotonic):
        self.clock = clock
        self.stop()

    def stop(self):
        self.state = "idle"
        self.elapsed = 0.0
        self.started_at = None

    def snapshot(self):
        return Snapshot(self.state, self.elapsed, 0.0)

    def start(self, seconds=0):
        self.elapsed = max(0.0, float(seconds))
        self.started_at = self.clock() - self.elapsed
        self.state = "running"
        return self.snapshot()

    def tick(self):
        if self.state == "running":
            self.elapsed = self.clock() - self.started_at
        return self.snapshot()

    def pause(self):
        self.tick()
        if self.state == "running":
            self.state = "paused"
        return self.snapshot()

    def resume(self):
        if self.state == "paused":
            self.started_at = self.clock() - self.elapsed
            self.state = "running"
        return self.snapshot()

    def adjust(self, seconds):
        self.tick()
        if self.state != "idle":
            self.elapsed = max(0.0, self.elapsed + seconds)
            if self.state == "running":
                self.started_at = self.clock() - self.elapsed
        return self.snapshot()
