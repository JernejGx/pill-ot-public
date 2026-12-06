"""
engine.py — the interface between the web server (app.py) and Pill-ot's answer engine.

THE ENGINE IS NOT IN THIS REPOSITORY. Pill-ot's search, reading and answering code, its
prompts, its corpus and the rules behind them are held back; this file keeps the contract
the server relies on, plus the streaming plumbing, so the app runs end to end and shows
how a turn travels from the engine to the browser. A stand-in engine answers every
question with one short message.

How Pill-ot works, at the depth that is public: docs/ARCHITECTURE.md and the animated
walkthrough in docs/showcase/. The full code is available on request.

THE CONTRACT. `Engine.stream_turn()` is a generator of events, sent to the browser as
server-sent events:

    {"type": "meta",     "behavior": ..., "query_type": ...}   once, first
    {"type": "progress", "text": "..."}                        any number: what is being done
    {"type": "heartbeat"}                                      any number: still alive
    {"type": "token",    "text": "..."}                        many: the answer, as it is written
    {"type": "replace",  "text": "..."}                        rare: the answer written again
    {"type": "choices",  "options": [...]}                     optional: reply buttons
    {"type": "sources",  "sources": [{n, drug, rld, url, ...}]} once, after the answer
    {"type": "done",     "behavior": "answer" | ...}          once, last

Session state (the conversation so far) is held by the server per chat and passed in; the
engine keeps no per-user state.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from types import SimpleNamespace

_ENGINE_DIR = Path(__file__).resolve().parents[2] / "pillot"
sys.path.insert(0, str(_ENGINE_DIR))

import llm_provider as LP  # noqa: E402

_BEAT_EVERY_S = 10.0

ENGINE_VERSION: str = "8.20.2"   # the release this build was made from

# What app.py reads from the engine module. The real values come from the corpus.
R = SimpleNamespace(
    ENGINE_VERSION=ENGINE_VERSION,
    FDA_RELEASE="2026-11-19",
    CORPUS_PSGS=2465,
    CORPUS_CHUNKS=0,
    CORPUS_MISSING=0,
    CORPUS_GUIDANCES=407,
    CORPUS_GUIDANCES_ICH=115,
    SUFFICIENCY_ON=False,
    spend_today=lambda: 0.0,
    _answer_sufficiency=lambda question, answer, client: "n/a",
    # The real engine removes a stray refusal from the opening of an answer that goes on
    # to answer after all. The stand-in passes the text through.
    _strip_stray_refusal=lambda text: text,
)


def fold_answer(parts: list, ev: dict) -> None:
    """THE rule for the answer a turn's events add up to: tokens append; a `replace` (the
    answer written again after a check) supersedes everything before it. Every consumer of
    the stream (app, command line, tests) folds through here."""
    t = ev.get("type")
    if t == "token":
        parts.append(ev.get("text") or "")
    elif t == "replace":
        parts[:] = [ev.get("text") or ""]


def answer_text(events) -> str:
    parts: list[str] = []
    for ev in events:
        fold_answer(parts, ev)
    return "".join(parts)


def _stream_answer(open_stream, sink: list, on_usage=None):
    """Yield events for one model generation: `token` for text, `heartbeat` otherwise.

    `open_stream` is a zero-argument callable returning the provider's streaming context
    manager; text is appended to `sink`, and `on_usage` (if given) receives the final usage
    for the daily cost breaker.

    THE PROBLEM THIS SOLVES. A long prompt can take a minute before the first word, and a
    browser abandons a connection that goes quiet. The stream is therefore drained on a
    worker thread, and this generator emits a heartbeat every `_BEAT_EVERY_S` while nothing
    arrives, so the client's stall clock measures whether the SERVER is alive. The opening
    is held back until there is enough of it to judge, because a stray refusal can only be
    removed before it is shown.
    """
    import queue
    import threading

    q: "queue.Queue" = queue.Queue()

    def worker():
        try:
            with open_stream() as stream:
                for ev in stream:
                    q.put(("ev", ev))
                q.put(("usage", stream.get_final_message().usage))
        except BaseException as exc:                      # noqa: BLE001 — re-raised below
            q.put(("err", exc))
        finally:
            q.put(("end", None))

    threading.Thread(target=worker, daemon=True).start()
    head, head_open = "", True

    def _flush_head():
        nonlocal head, head_open
        head_open = False
        out = R._strip_stray_refusal(head) if head else ""
        head = ""
        return out

    while True:
        try:
            kind, payload = q.get(timeout=_BEAT_EVERY_S)
        except queue.Empty:
            yield {"type": "heartbeat"}
            continue
        if kind == "end":
            if head_open and head:
                out = _flush_head()
                if out:
                    sink.append(out)
                    yield {"type": "token", "text": out}
            return
        if kind == "err":
            raise payload
        if kind == "usage":
            if on_usage:
                on_usage(payload)
            continue
        ev = payload
        if getattr(ev, "type", "") == "content_block_delta":
            text = getattr(getattr(ev, "delta", None), "text", None)
            if text:
                if head_open:
                    head += text
                    if len(head) < 260:
                        yield {"type": "heartbeat"}
                        continue
                    out = _flush_head()
                    if out:
                        sink.append(out)
                        yield {"type": "token", "text": out}
                    continue
                sink.append(text)
                yield {"type": "token", "text": text}
                continue
        yield {"type": "heartbeat"}


_STAND_IN = ("This is the public build of Pill-ot. The answer engine is not part of this "
             "repository; try the live app at https://pill-ot.com, or see "
             "docs/ARCHITECTURE.md for how it works.")


class Engine:
    """The stand-in engine: same methods and events as the real one, no answers."""

    def __init__(self) -> None:
        self.claude = None

    def options(self) -> list[dict]:
        """The answering-model switch: every option whose API key is installed."""
        out = []
        for name, o in LP.OPTIONS.items():
            if o.get("offered", True):
                out.append({"id": name, "label": o["label"], "blurb": o["blurb"],
                            "plain": o.get("plain", ""), "models": o["models"],
                            "default": name == LP.DEFAULT_OPTION})
        return out

    def new_session(self) -> dict:
        return {"history": [], "prev_intent": None}

    def stream_turn(self, session: dict, message: str, scope: list[str] | None = None,
                    model: str | None = None, external: bool = False, option: str = "default",
                    corpus: str | None = None, issuers: list[str] | None = None,
                    research: bool = False):
        yield {"type": "meta", "behavior": "answer", "query_type": "stand_in"}
        yield {"type": "progress", "text": "Reading the question…"}
        time.sleep(0.3)
        for i in range(0, len(_STAND_IN), 24):
            yield {"type": "token", "text": _STAND_IN[i:i + 24]}
        session["history"].append({"q": message, "a": _STAND_IN})
        yield {"type": "sources", "sources": []}
        yield {"type": "done", "behavior": "answer"}

    @staticmethod
    def research_followup(session: dict, message: str, research: bool = False) -> bool:
        """True when this message continues a research run already counted."""
        return False

    def attach(self, session: dict, name: str, data: bytes) -> dict:
        """A user's document, held in the chat's memory only, never on disk."""
        session["doc"] = {"name": name, "bytes": len(data)}
        return {"name": name, "pages": 0, "note": "The document check is not part of this build."}

    @staticmethod
    def detach(session: dict) -> None:
        session.pop("doc", None)
