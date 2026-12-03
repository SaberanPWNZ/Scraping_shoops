from app.services.scrape_progress import StreamLimits, progress_events

LIMITS = StreamLimits(poll_seconds=2, keepalive_seconds=15, idle_seconds=30, stall_seconds=900)


class _Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    async def sleep(self, seconds):
        self.now += seconds


def _reader(states):
    it = iter(states)
    last = None

    async def read():
        nonlocal last
        last = next(it, last)
        return last

    return read


async def _collect(states, limits=LIMITS):
    clock = _Clock()
    events = [e async for e in progress_events(_reader(states), limits, clock, clock.sleep)]
    return events, clock.now


async def test_stream_reports_changes_and_ends_when_run_completes():
    events, _ = await _collect([(3, 0), (3, 0), (3, 1), (3, 3)])

    assert events == [
        'data: {"total": 3, "done": 0}\n\n',
        'data: {"total": 3, "done": 1}\n\n',
        'data: {"total": 3, "done": 3}\n\n',
    ]


async def test_stream_without_active_run_closes_after_idle_timeout():
    events, elapsed = await _collect([(0, 0)])

    assert events[0] == 'data: {"total": 0, "done": 0}\n\n'
    assert events.count(": keepalive\n\n") == 1
    assert elapsed == 30


async def test_stalled_run_sends_keepalives_then_closes():
    events, elapsed = await _collect([(5, 2)])

    assert events[0] == 'data: {"total": 5, "done": 2}\n\n'
    assert set(events[1:]) == {": keepalive\n\n"}
    assert len(events) - 1 == 900 // 16
    assert elapsed == 900


async def test_run_starting_late_keeps_the_stream_open():
    states = [(0, 0)] * 10 + [(2, 0), (2, 2)]

    events, _ = await _collect(states)

    assert events[-1] == 'data: {"total": 2, "done": 2}\n\n'
