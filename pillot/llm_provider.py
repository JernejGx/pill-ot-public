#!/usr/bin/env python3
"""
llm_provider.py — one switch between Claude and OpenAI for every Pill-ot model call.

    PILLOT_PROVIDER=anthropic      (default — the live site, unchanged)
    PILLOT_PROVIDER=openai
    PILLOT_OPENAI_FAST=gpt-5.6-luna       the Haiku jobs: QU, clarify, sufficiency, reads
    PILLOT_OPENAI_HEAVY=gpt-5.6-terra     the Sonnet jobs: comparisons, methodology, judge

WHY AN ADAPTER AND NOT A REWRITE OF THE CALL SITES. There are twelve of them across the
engine, the webapp, cited guidance and the eval harness, and every one speaks the
Anthropic shape: `client.messages.create(model=, max_tokens=, system=, messages=)` and
`client.messages.stream(...)`. `make_client()` returns an object with that same shape, so
the call sites keep one code path and the provider is decided in ONE place. A call site
rewritten per provider is the ARCH-01 shape again — the rule living in one copy and not
the other.

THE MODEL NAME IS A ROLE. Call sites name a Claude model; here a Haiku name means `fast`
and a Sonnet or Opus name means `heavy`, and the role picks the OpenAI model. That keeps
the hybrid routing (_gen_model) meaning exactly what it means today on either provider.

What the adapter translates, each one verified by eval/probe_openai_v1_0.py:
  - `system` -> `instructions` (a cached block list is flattened; OpenAI caches on its own)
  - `max_tokens` -> `max_output_tokens`
  - an Anthropic PDF document block -> an inline `input_file` (no upload)
  - streaming: `response.output_text.delta` -> a `content_block_delta` event, and the
    usage from `response.completed` -> `get_final_message().usage`
  - usage carries `billed_model`, so the $15/day breaker prices the model that actually
    ran, not the Claude name the call site asked for.
"""
from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
OPENAI_KEY_FILE = ROOT / "secrets" / "openAI_pillot_key.txt"

PROVIDER = os.getenv("PILLOT_PROVIDER", "anthropic").strip().lower()
OPENAI_FAST = os.getenv("PILLOT_OPENAI_FAST", "gpt-5.6-luna")
OPENAI_HEAVY = os.getenv("PILLOT_OPENAI_HEAVY", "gpt-5.6-terra")
# WHO READS THE QUESTION. Measured 2026-09-18 on the full suite: most of what OpenAI lost
# was lost BEFORE any answer was written - Luna left "budsonide" and "tiotropim"
# uncorrected so the clarify offered the wrong products, and it declined a penicillin
# comparison in one run that it answered in the other. So reading the question
# (QU, clarify replies, the vocabulary judge) stays on Claude unless set to "openai";
# only the answer moves. Ignored when PILLOT_PROVIDER is anthropic.
READER = os.getenv("PILLOT_OPENAI_READER", "claude").strip().lower()
# OpenAI counts hidden REASONING tokens against max_output_tokens; Claude's max_tokens is
# visible text only. Measured 2026-09-18: Luna spent ~100 reasoning tokens on a
# 130-token QU reply, so the 120-token clarify call would have come back cut off —
# invalid JSON, silently read as "no answer". The allowance restores the same visible
# budget the call site asked for. Unused allowance costs nothing.
REASONING_ALLOWANCE = int(os.getenv("PILLOT_OPENAI_REASONING_ALLOWANCE", "2000"))

# $ per million tokens (in, out), standard tier: OpenAI's model page as the owner saw it on
# 2026-11-28 (GPT-6.2 Astra $8/$40, GPT-6.2 Sol $2/$10, GPT-6.1 Terra $1/$5, GPT-6 Luna $0.1/$0.5).
OPENAI_PRICES = {
    "gpt-5.6-luna":  (0.20, 1.20),
    "gpt-5.6-terra": (2.00, 12.00),
    "gpt-5.6-sol":   (4.00, 20.00),
    "gpt-6-luna":    (0.10, 0.50),
    "gpt-6-sol":     (2.00, 10.00),
    "gpt-6.1-sol":   (2.00, 10.00),
    "gpt-6.2-sol":   (2.00, 10.00),
    "gpt-6.1-terra": (1.00, 5.00),
    "gpt-6-astra":   (10.00, 50.00),
    "gpt-6.2-astra": (8.00, 40.00),
}
# OpenAI bills a long input as a prompt-cache WRITE, 1.25x the input price: on 2026-11-28,
# 1,818,473 of 1,818,530 input tokens were cache writes (OpenAI usage page). The spend meter
# counts every OpenAI input token at this rate, erring high as a safety breaker should; a
# cache READ (0.05-0.1x) is counted at it too. The project's "Fast" default tier (2x) was
# switched to Standard by the owner the same day; a per-call fast tier would need its own price.
OPENAI_INPUT_BILLED = 1.25


# System prompts whose reply is parsed as JSON. On OpenAI these calls use JSON mode, which
# guarantees a parseable object: on 2026-09-18 Luna returned broken JSON for the QU prompt
# three times in one full run, and each one silently degraded to the rule-based fallback.
# Registered by the modules that own the prompts (expect_json), so the adapter never has
# to guess from a prompt's wording. Claude calls are unaffected.
JSON_SYSTEMS: set[str] = set()


def expect_json(*systems: str) -> None:
    JSON_SYSTEMS.update(s for s in systems if s)


def role_of(model: str) -> str:
    m = (model or "").lower()
    return "heavy" if ("sonnet" in m or "opus" in m) else "fast"


def openai_model_for(model: str, fast: str | None = None, heavy: str | None = None) -> str:
    """A Claude model name, mapped to the OpenAI model that plays its role."""
    if model in OPENAI_PRICES:                 # already an OpenAI name
        return model
    return (heavy or OPENAI_HEAVY) if role_of(model) == "heavy" else (fast or OPENAI_FAST)


# ---------------------------------------------------------------------------
# ANSWERING OPTIONS — the user's switch in the web app (2026-09-24).
#
# Three named options, each a complete pair of clients: the WRITER and the READER of the
# question. Standard GPT is the default. Each option's OpenAI client carries its own
# fast/heavy mapping, so two users on different options at the same moment - and the
# streaming worker thread of each - can never see the other's models. The environment
# settings above still govern the CLI and the eval harness, unchanged.
#
# `models` is what a hover shows: the exact models, by job. Measured 2026-09-24 on the
# full suite (content read, max 186): Thorough GPT 186, Standard GPT 184, Claude 178.
# ---------------------------------------------------------------------------
OPTIONS = {
    # Only "offered" options appear in the app (owner, 2026-10-17: GPT Luna and GPT Sol on the
# Pill-ot 8 pipeline). The others stay defined for the eval harness and the CLI.
    "standard": {"label": "Standard GPT", "provider": "openai", "offered": False,
                 "fast": "gpt-6-luna", "heavy": "gpt-6-luna",
                 "blurb": "Fast and economical",
                 "models": "gpt-6-luna reads the question and writes every answer"},
    "thorough": {"label": "Thorough GPT", "provider": "openai", "offered": False,
                 "fast": "gpt-6-luna", "heavy": "gpt-6-sol",
                 "blurb": "Deeper comparisons and summaries",
                 "models": "gpt-6-luna reads the question and answers look-ups · "
                           "gpt-6-sol writes comparisons, summaries and full reads"},
    # A different PIPELINE on the Standard models: wide search + Pill-ot's data as advice
    # (pillot/hybrid.py; measured in eval/bench). Beta until it is the default.
    "hybrid":   {"label": "GPT Luna", "plain": "Standard", "provider": "openai",
                 "fast": "gpt-6-luna", "heavy": "gpt-6-luna", "pipeline": "hybrid",
                 "blurb": "Fast and economical",
                 "models": "Reads the question: GPT-6 Luna · Writes the answer: GPT-6 Luna"},
    "hybrid_sol": {"label": "GPT Sol", "plain": "Thorough", "provider": "openai",
                   "fast": "gpt-6-luna", "heavy": "gpt-6.1-sol", "pipeline": "hybrid",
                   "blurb": "Stronger writer for comparisons and summaries",
                   "models": "Reads the question: GPT-6 Luna · Writes the answer: GPT-6.1 Sol"},
    "claude":   {"label": "Claude", "provider": "anthropic", "offered": False,
                 "blurb": "Claude Haiku and Sonnet",
                 "models": "claude-haiku-4-5 reads the question and answers look-ups · "
                           "claude-sonnet-5 writes comparisons, summaries and full reads"},
}
DEFAULT_OPTION = os.getenv("PILLOT_DEFAULT_OPTION", "hybrid").strip().lower()


def option_available(name: str, anthropic_key_loader=None) -> bool:
    """An option is offered only when its key is installed on this server."""
    opt = OPTIONS.get(name)
    if not opt:
        return False
    try:
        if opt["provider"] == "openai":
            return bool(_openai_key())
        return bool(anthropic_key_loader and anthropic_key_loader())
    except Exception:
        return False


def make_option_clients(name: str, anthropic_key_loader=None):
    """(writer, reader) for one answering option. The reader is the same client:
    independence was the point of making OpenAI read its own questions (2026-09-23)."""
    opt = OPTIONS[name]
    if opt["provider"] == "openai":
        c = OpenAICompat(fast=opt["fast"], heavy=opt["heavy"])
        return c, c
    import anthropic
    c = anthropic.Anthropic(api_key=anthropic_key_loader())
    return c, c


def served_model(client, model: str) -> str:
    """The model a call to `client` with a Claude model name actually runs on."""
    return client.model_for(model) if isinstance(client, OpenAICompat) else model


def describe() -> str:
    if PROVIDER == "openai":
        reader = "claude" if READER == "claude" else OPENAI_FAST
        return f"openai (reader={reader}, fast={OPENAI_FAST}, heavy={OPENAI_HEAVY})"
    return "anthropic"


def rate_limit_errors() -> tuple:
    errs = []
    try:
        import anthropic
        errs.append(anthropic.RateLimitError)
    except Exception:
        pass
    try:
        import openai
        errs.append(openai.RateLimitError)
    except Exception:
        pass
    return tuple(errs)


def _openai_key() -> str:
    env = os.getenv("OPENAI_API_KEY")
    if env and env.strip():
        return env.strip()
    return OPENAI_KEY_FILE.read_text(encoding="utf-8").strip()


def make_client(anthropic_key_loader=None):
    """The client every call site uses. Anthropic unless PILLOT_PROVIDER=openai."""
    if PROVIDER == "openai":
        return OpenAICompat()
    import anthropic
    return anthropic.Anthropic(api_key=anthropic_key_loader())


def make_reader(anthropic_key_loader=None):
    """The client that reads the QUESTION: _parse_query_llm and _resolve_intent.

    The same client as make_client() except in one case - PILLOT_PROVIDER=openai with
    PILLOT_OPENAI_READER=claude (the default) - where it stays on Claude."""
    if PROVIDER == "openai" and READER == "claude":
        import anthropic
        return anthropic.Anthropic(api_key=anthropic_key_loader())
    return make_client(anthropic_key_loader)


# ---------------------------------------------------------------------------
# Translation
# ---------------------------------------------------------------------------
def _system_text(system) -> str | None:
    if system is None:
        return None
    if isinstance(system, str):
        return system
    return "\n\n".join(b.get("text", "") for b in system if isinstance(b, dict))


def _block(b: dict, role: str) -> dict | None:
    t = b.get("type")
    if t == "text":
        return {"type": "output_text" if role == "assistant" else "input_text",
                "text": b.get("text", "")}
    if t == "document":
        src = b.get("source") or {}
        if src.get("type") == "base64":
            mt = src.get("media_type", "application/pdf")
            return {"type": "input_file", "filename": "document.pdf",
                    "file_data": f"data:{mt};base64,{src.get('data', '')}"}
    raise ValueError(f"llm_provider: no OpenAI translation for a '{t}' block")


def _input(messages: list) -> list:
    out = []
    for m in messages:
        role, content = m["role"], m["content"]
        if isinstance(content, str):
            out.append({"role": role, "content": content})
        else:
            out.append({"role": role,
                        "content": [x for x in (_block(b, role) for b in content) if x]})
    return out


def _usage(u, model: str):
    """OpenAI usage in the Anthropic field names record_usage reads."""
    return SimpleNamespace(
        input_tokens=getattr(u, "input_tokens", 0) or 0,
        output_tokens=getattr(u, "output_tokens", 0) or 0,
        cache_read_input_tokens=0, cache_creation_input_tokens=0,
        billed_model=model)


def _kwargs(model, max_tokens, system, messages, fast=None, heavy=None, **extra) -> dict:
    extra.pop("temperature", None)            # not accepted by reasoning models
    # "none" | "low" | "medium" | "high". The hybrid's internal steps (planner, selection)
    # run at "none": measured 2026-10-17, a Luna call at "low" took 6.0 s vs 10.4 s default.
    effort = extra.pop("reasoning_effort", None)
    if extra:
        raise ValueError(f"llm_provider: unhandled arguments {sorted(extra)}")
    kw = {"model": openai_model_for(model, fast, heavy), "input": _input(messages),
          "max_output_tokens": max_tokens + REASONING_ALLOWANCE,
          # OpenAI keeps every Responses call by default and shows it in the platform
          # logs - users' questions and answers included. app.py promises "NO content
          # logging", so nothing is stored (owner decision, 2026-09-28). The calls are
          # stateless anyway: history is sent each turn, nothing refers back by id.
          "store": False}
    if effort:
        kw["reasoning"] = {"effort": effort}
    ins = _system_text(system)
    if ins:
        kw["instructions"] = ins
    if ins in JSON_SYSTEMS:
        # OpenAI requires the word "json" in the MESSAGES, not just the instructions.
        kw["input"] = [{"role": "developer", "content": "Return valid JSON."}] + kw["input"]
        kw["text"] = {"format": {"type": "json_object"}}
    return kw


class _Stream:
    """The context manager `client.messages.stream(...)` returns, OpenAI underneath."""

    def __init__(self, client, kw):
        self._client, self._kw, self._usage = client, kw, None

    def __enter__(self):
        self._events = self._client.responses.create(stream=True, **self._kw)
        return self

    def __exit__(self, *a):
        close = getattr(self._events, "close", None)
        if close:
            close()
        return False

    def __iter__(self):
        for ev in self._events:
            t = getattr(ev, "type", "")
            if t == "response.output_text.delta":
                yield SimpleNamespace(type="content_block_delta",
                                      delta=SimpleNamespace(text=ev.delta))
            elif t in ("response.completed", "response.incomplete"):
                # `incomplete` is the length cap: the text so far stands, and the tokens
                # were still billed, so the breaker must still see them.
                self._usage = _usage(ev.response.usage, self._kw["model"])
                yield SimpleNamespace(type="message_stop")
            elif t in ("error", "response.failed"):
                raise RuntimeError(f"OpenAI stream failed: {getattr(ev, 'message', '') or t}")
            else:
                yield SimpleNamespace(type=t)          # a heartbeat to _stream_answer

    def get_final_message(self):
        return SimpleNamespace(usage=self._usage)


class _Messages:
    def __init__(self, client, fast=None, heavy=None):
        self._client, self._fast, self._heavy = client, fast, heavy

    def create(self, model, max_tokens, messages, system=None, **extra):
        kw = _kwargs(model, max_tokens, system, messages, self._fast, self._heavy, **extra)
        r = self._client.responses.create(**kw)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=r.output_text)],
                               usage=_usage(r.usage, kw["model"]),
                               model=kw["model"], stop_reason=getattr(r, "status", None))

    def stream(self, model, max_tokens, messages, system=None, **extra):
        return _Stream(self._client, _kwargs(model, max_tokens, system, messages,
                                             self._fast, self._heavy, **extra))


class OpenAICompat:
    """Anthropic-shaped client over the OpenAI Responses API."""

    def __init__(self, fast: str | None = None, heavy: str | None = None):
        from openai import OpenAI
        self.fast, self.heavy = fast or OPENAI_FAST, heavy or OPENAI_HEAVY
        self._client = OpenAI(api_key=_openai_key())
        self.messages = _Messages(self._client, self.fast, self.heavy)

    def model_for(self, model: str) -> str:
        return openai_model_for(model, self.fast, self.heavy)
