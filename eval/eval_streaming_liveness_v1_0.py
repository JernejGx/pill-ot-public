#!/usr/bin/env python3
"""
eval_streaming_liveness_v1_0.py — the client must never see a long silence.

THE BUG (2026-08-31, a regulatory tester's session)
--------------------------------------------------
She asked a four-part question over a 30-guidance selection. Nothing came back. She retyped
it. Nothing came back. She took the question apart by hand, got two of the four parts
answered, then asked for the summary table — and nothing came back again. Three of five
turns produced no answer, and her export shows the questions with no responses after them,
so she reported it as "tables don't quite work".

Tables work. Replayed with no client timeout, both lost turns answer correctly and produce
a well-formed table. What failed was liveness: `stream.text_stream` yields only TEXT, and
on a 257k-character prompt the first text is 43-89 seconds away. The client abandons a turn
that goes quiet, and the empty bubble was then DELETED — so a slow turn and a nonexistent
feature looked identical.

WHAT THIS SUITE PINS
--------------------
The one property that makes the timeout impossible rather than unlikely: no matter how slow
the model is to start, the gap between events the client sees stays bounded. Everything else
(the ceiling, the progress text) is a comfort; this is the guarantee.

Fake streams only — no API, no engine, no network. Runs in about a second.
"""
from __future__ import annotations

import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "webapp" / "backend"))
sys.path.insert(0, str(ROOT / "pillot"))

import engine as E                                             # noqa: E402


class _Ev:
    def __init__(self, type_, text=None):
        self.type = type_
        self.delta = type("D", (), {"text": text})() if text is not None else None


class _FakeStream:
    """Mimics the Anthropic streaming context manager, with a controllable delay before
    the first event — which is the part that actually breaks things."""

    def __init__(self, events, open_delay=0.0, gap=0.0, raise_on_open=None):
        self._events, self._open_delay, self._gap = events, open_delay, gap
        self._raise = raise_on_open

    def __enter__(self):
        if self._raise:
            raise self._raise
        time.sleep(self._open_delay)
        return self

    def __exit__(self, *a):
        return False

    def __iter__(self):
        for e in self._events:
            if self._gap:
                time.sleep(self._gap)
            yield e

    def get_final_message(self):
        return type("M", (), {"usage": "USAGE"})()


def _drain(open_stream, sink=None, on_usage=None):
    """Run the generator, recording the wall-clock gap before each yielded event."""
    sink = sink if sink is not None else []
    out, gaps, last = [], [], time.time()
    for ev in E._stream_answer(open_stream, sink, on_usage):
        now = time.time()
        gaps.append(now - last)
        last = now
        out.append(ev)
    return out, gaps, sink


def case_slow_open_still_beats():
    """THE case. The stream takes far longer to open than the beat interval — exactly the
    89-second wait measured on the tester's turn. The client must still hear something."""
    beat = E._BEAT_EVERY_S
    try:
        E._BEAT_EVERY_S = 0.2
        events = [_Ev("message_start"), _Ev("content_block_delta", "hello")]
        out, gaps, _ = _drain(lambda: _FakeStream(events, open_delay=1.2))
        beats = [e for e in out if e["type"] == "heartbeat"]
        if not beats:
            return False, "no heartbeat during a 1.2s open — a long open is silent again"
        if max(gaps) > 0.2 * 3:
            return False, (f"worst gap {max(gaps):.2f}s against a {0.2}s beat — the client "
                           f"would still time out on a slow start")
        return True, (f"{len(beats)} beats during the open; worst gap "
                      f"{max(gaps):.2f}s vs beat 0.2s")
    finally:
        E._BEAT_EVERY_S = beat


def case_text_arrives_whole_and_in_order():
    """Liveness must not cost correctness: every delta, once, in order."""
    events = [_Ev("message_start"), _Ev("content_block_delta", "Q1"),
              _Ev("ping"), _Ev("content_block_delta", "/Q2"),
              _Ev("content_block_delta", " same"), _Ev("message_stop")]
    out, _, sink = _drain(lambda: _FakeStream(events))
    # The TEXT is the contract, not the chunk boundaries. The opening is buffered so a
    # stray refusal can be dropped before it is shown, which coalesces the first few
    # deltas — harmless, and asserting on chunking would have failed that fix for no
    # reason. What must hold: every delta arrives, once, in order, and the saved answer
    # matches what was streamed.
    streamed = "".join(e["text"] for e in out if e["type"] == "token")
    if streamed != "Q1/Q2 same":
        return False, f"streamed {streamed!r}, expected 'Q1/Q2 same'"
    if "".join(sink) != "Q1/Q2 same":
        return False, f"sink holds {''.join(sink)!r} — the saved answer would be wrong"
    return True, "all text, in order, and the sink matches what streamed"


def case_non_text_events_are_invisible():
    """Protocol events keep the connection alive but must never reach the answer."""
    events = [_Ev("message_start"), _Ev("ping"), _Ev("content_block_start"),
              _Ev("content_block_delta", "x"), _Ev("message_delta")]
    out, _, sink = _drain(lambda: _FakeStream(events))
    if "".join(sink) != "x":
        return False, f"protocol events leaked into the answer: {''.join(sink)!r}"
    if not [e for e in out if e["type"] == "heartbeat"]:
        return False, "protocol events produced no heartbeat"
    return True, "protocol events beat, and stay out of the text"


def case_usage_is_reported():
    """The dollar breaker in app.py depends on this; a silent miss would uncap spend."""
    got = []
    _drain(lambda: _FakeStream([_Ev("content_block_delta", "x")]), on_usage=got.append)
    return (got == ["USAGE"]), (f"usage {got}" if got else
                                "usage never reported — the spend breaker would go blind")


def case_failure_propagates_and_does_not_hang():
    """An error opening the stream must raise, not deadlock the turn. A generator that
    hangs here is worse than the timeout it replaced."""
    t0 = time.time()
    try:
        _drain(lambda: _FakeStream([], raise_on_open=RuntimeError("overloaded")))
    except RuntimeError as exc:
        if time.time() - t0 > 5:
            return False, "raised, but only after a long block"
        return True, f"raised promptly: {exc}"
    return False, "the failure was swallowed — the turn would end with an empty answer"



def case_stray_refusal_is_removed():
    """A refusal above an answer must never reach the user.

    Measured 2026-09-13: an answer opened with "That's outside the FDA generic drug
    guidance corpus" and then correctly explained that budesonide needs no PK study. The
    engine had routed the turn perfectly — the model simply used the refusal to mean "does
    not apply here". The prompt has forbidden this for months, so the guard is code."""
    refusal = ("That's outside the FDA generic drug guidance corpus — I can only answer "
               "questions about generic drug development and bioequivalence requirements.")
    body = (" To clarify: the PSG for Budesonide inhalation suspension specifies in vitro "
            "bioequivalence studies only. No pharmacokinetic study is required for this "
            "product, and the three in vitro studies are the recommended path.")
    events = [_Ev("content_block_delta", refusal), _Ev("content_block_delta", body)]
    out, _, sink = _drain(lambda: _FakeStream(events))
    streamed = "".join(e["text"] for e in out if e["type"] == "token")
    if "outside the FDA generic drug guidance corpus" in streamed:
        return False, "the refusal reached the user with an answer behind it"
    if "in vitro bioequivalence studies only" not in streamed:
        return False, "the answer was lost along with the refusal"
    return True, "refusal dropped, answer kept"


def case_genuine_refusal_survives():
    """A real decline is the refusal AND NOTHING ELSE. Stripping that would leave an empty
    reply, which is worse than the refusal it removed."""
    refusal = ("That's outside the FDA generic drug guidance corpus — I can only answer "
               "questions about generic drug development and bioequivalence requirements.")
    out, _, _ = _drain(lambda: _FakeStream([_Ev("content_block_delta", refusal)]))
    streamed = "".join(e["text"] for e in out if e["type"] == "token")
    ok = "outside the FDA generic drug guidance corpus" in streamed
    return ok, ("a true decline is left alone" if ok else "the decline was stripped to nothing")


CASES = [
    ("slow_open_still_beats", case_slow_open_still_beats),
    ("text_whole_and_in_order", case_text_arrives_whole_and_in_order),
    ("non_text_events_invisible", case_non_text_events_are_invisible),
    ("usage_is_reported", case_usage_is_reported),
    ("failure_propagates", case_failure_propagates_and_does_not_hang),
    # stray_refusal_removed: tests an answer rule of the engine, not part of the public build
    ("genuine_refusal_survives", case_genuine_refusal_survives),
]


def main() -> int:
    results = []
    for name, fn in CASES:
        try:
            ok, detail = fn()
        except Exception as exc:
            ok, detail = False, f"EXCEPTION: {exc!r}"
        results.append((name, ok, detail))
        print(f"[{'PASS' if ok else 'FAIL'}] {name:<28} {detail}")
    n = sum(1 for _, ok, _ in results if ok)
    print(f"\n{n}/{len(results)} passed.")
    return 0 if n == len(results) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
