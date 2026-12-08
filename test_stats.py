"""Regression test for stats.py — concurrent hit recording must not lose
increments.

Deterministic by construction, not by thread-scheduling luck: the module's
counter map is swapped for a gated one whose first two concurrent get()
calls each capture the current value and then park at a barrier until BOTH
have read. A non-atomic record_hit (unsynchronized read-modify-write) then
has both threads read the SAME current value before either writes, so one
increment is provably lost. Once record_hit is made atomic (e.g. a
threading.Lock around the read-modify-write) the second thread can never be
inside get() while the first is — the barrier times out, the first reader
falls through, and both increments land.

(An earlier revision of this test hammered record_hit with 50 threads and
`sys.setswitchinterval(1e-6)`, hoping the scheduler would interleave the
race. On CPython 3.12 that only manifested ~1 run in 10 — the buggy counter
passed most runs. The forced interleaving above replaced it: the bug must
fail this test on every machine, every run, loaded or idle.)
"""
from __future__ import annotations

import threading

import stats

# Bounded wait. Only the *fixed* (serialized) path ever pays this timeout;
# the buggy path releases as soon as the second reader arrives (microseconds).
_GATE_TIMEOUT_S = 5.0


class _ForcedInterleaveDict(dict):
    """dict whose first two get() calls capture their values and then block
    until the other has captured too — a forced read-read-write-write
    interleaving. Later reads pass through untouched (the gate is one-shot)."""

    def __init__(self):
        super().__init__()
        self._both_have_read = threading.Barrier(2, timeout=_GATE_TIMEOUT_S)
        self._gate_armed = True

    def get(self, key, default=None):
        if not self._gate_armed:
            return super().get(key, default)
        # Capture the value BEFORE parking: by the time the barrier releases
        # both readers, neither has written yet, so both hold the same stale
        # value — a guaranteed lost update against unsynchronized code.
        value = super().get(key, default)
        try:
            self._both_have_read.wait()
        except threading.BrokenBarrierError:
            pass  # serialized readers (atomic record_hit) time out here
        finally:
            self._gate_armed = False  # one-shot: later reads are never delayed
        return value


def test_record_hit_is_thread_safe():
    original_map = stats._category_hits
    stats._category_hits = _ForcedInterleaveDict()
    try:
        category = "forced-interleave"

        def record_once():
            stats.record_hit(category)

        threads = [threading.Thread(target=record_once) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        got = stats.hit_count(category)
        assert got == 2, (
            f"lost an increment under a forced read-read-write-write "
            f"interleaving: expected 2, got {got} — record_hit's "
            f"read-modify-write on the shared counter is not atomic"
        )
    finally:
        stats._category_hits = original_map
