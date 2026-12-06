"""
app.py — Pill-ot promotion backend (FastAPI).

- Loads the engine once at startup.
- /chat : SSE stream of one turn ({session, meta, token*, sources, done} events).
- Ephemeral in-memory sessions (idle TTL); NO database, NO content logging.
- Per-user cap: 50 messages/day (keyed on client token or IP).
- Global daily budget breaker: hard cap on real spend, $15/day. At the cap Pill-ot
  stops serving until the next day (SME decision, 2026-08-19).
- Privacy-safe aggregate counter (counts only, no content) persisted to stats.json.

Run (local):  uvicorn app:app --reload --port 8000   (from webapp/backend/)
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
import uuid
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from engine import Engine, R, fold_answer   # R = the rag_query module, for ENGINE_VERSION

# ---------------------------------------------------------------------------
# Config (env-overridable for deploy)
# ---------------------------------------------------------------------------
DAILY_USER_CAP    = int(os.getenv("PILLOT_USER_CAP", "50"))     # messages/user/day
# Budget breaker, in REAL DOLLARS. This used to be a message count (3000/day), which
# stopped meaning anything once the model became selectable per request: 3000 turns is
# ~$87 all-Haiku or ~$225 all-Sonnet, either of which exceeds the whole prepaid balance.
# Credits are prepaid with auto-reload off, so the balance is already a hard financial
# stop — this breaker exists to stop ONE bad day (a bug, a burst) from draining it and
# taking the service down until the next manual top-up. At expected testing traffic it
# should never fire.
GLOBAL_DAILY_USD  = float(os.getenv("PILLOT_DAILY_USD", "15.00"))
# Local testing: set PILLOT_NO_LIMIT=1 to disable both caps. The web deploy leaves it
# unset so the per-user and global limits apply.
LIMITS_ENABLED    = os.getenv("PILLOT_NO_LIMIT", "0").lower() not in ("1", "true", "yes")
# Owner bypass: a request whose user_token equals PILLOT_ADMIN_TOKEN skips BOTH caps and
# is not counted against the per-user or global budget. Everyone else stays capped. Set
# this secret on the server (/etc/pillot/pillot.env), then set your browser's stored token
# to the same value:  localStorage.setItem('pillot_token', '<the secret>').  Empty = off.
ADMIN_TOKEN       = os.getenv("PILLOT_ADMIN_TOKEN", "").strip()
SESSION_TTL       = int(os.getenv("PILLOT_SESSION_TTL", "1800"))  # 30 min idle
MAX_MESSAGE_CHARS = 2000
MAX_RESEARCH_CHARS = 8000   # a deficiency letter runs longer than a question (8.7.0)
ALLOWED_ORIGINS   = os.getenv(
    "PILLOT_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173").split(",")
STATS_FILE        = Path(__file__).resolve().parent / "stats.json"

# Which build is running. Written by deploy/bundle.sh at bundle time, so it describes the
# code that actually shipped and cannot drift from it. Absent when running from a checkout
# (nothing was bundled), which is itself the honest answer — say "dev", never guess a commit.
def _build_info() -> dict:
    try:
        return json.loads((Path(__file__).resolve().parent / "_build.json")
                          .read_text(encoding="utf-8"))
    except Exception:
        return {"commit": "dev", "branch": "", "dirty": True, "built": ""}


BUILD = _build_info()

# Each example teaches a question SHAPE, not just a query. The four shapes below are the
# ones the 2026-07-30 evaluation measured as reliable: single-product lookup, requirement
# enumeration, two-product comparison, and methodology. Showcasing what works is the point —
# see docs/design/MVP_PLAN.md §1b for the full pattern set and which shapes are still weak.
# The four shapes the start screen teaches (owner, 2026-10-17: four examples, no role tabs).
# `kind` colours the label: psg (product-specific), gen (general guidance), both.
# Owner 2026-11-21: a pool per shape, one drawn at random per slot (the app draws again on
# every new chat). Every prompt is in the regression or benchmark set (eval_reply_buttons).
# 8.18.1 (owner, 2026-11-28, UX review X1): the start screen names JOBS - look up, find every
# product, see what changed - and the app adds a fourth card, "Check a document", that opens the
# file picker. Methods, product+method and comparisons stay in the look-up slot.
EXAMPLE_POOL = [
    [{"label": "Look up a product", "kind": "psg",
      "prompt": "What does FDA recommend for a generic Restasis?"},
     {"label": "Look up a product", "kind": "psg",
      "prompt": "What does FDA recommend for mavacamten capsules?"},
     {"label": "Is there a guidance yet?", "kind": "psg",
      "prompt": "Is there a PSG for aficamten?"},
     {"label": "Look up a product", "kind": "psg",
      "prompt": "We are developing a generic methylphenidate hydrochloride extended-release tablet "
                "(reference Concerta). Which in vivo bioequivalence studies are needed?"},
     {"label": "Ask about a method", "kind": "gen",
      "prompt": "What is IVRT and how is the method validated?"},
     {"label": "Ask about a method", "kind": "gen",
      "prompt": "How is bioequivalence determined in an IVPT pivotal study?"},
     {"label": "Ask about a method", "kind": "gen",
      "prompt": "What dissolution criteria qualify BCS Class I and Class III drug products for a biowaiver?"},
     {"label": "Product and method", "kind": "both",
      "prompt": "Acyclovir cream needs an IVRT study. Which validation criteria apply?"},
     {"label": "Product and method", "kind": "both",
      "prompt": "How is bioequivalence judged in the IVPT study for acyclovir 5% cream?"},
     {"label": "Compare products", "kind": "psg",
      "prompt": "Compare the Q1/Q2 requirements for estradiol, fentanyl and nicotine transdermal systems"},
     {"label": "Compare products", "kind": "psg",
      "prompt": "Compare the recommended studies for Spiriva HandiHaler and Spiriva Respimat."}],
    [{"label": "Find every product", "kind": "psg",
      "prompt": "Which PSGs require a charcoal block PK study?"},
     {"label": "Find every product", "kind": "psg",
      "prompt": "Which PSGs use ABE?"},
     {"label": "Find every product in a class", "kind": "psg",
      "prompt": "Which PSGs are corticosteroids?"},
     {"label": "Find every product in a class", "kind": "psg",
      "prompt": "Which PSGs are for blood thinners?"}],
    # 8.18.0 (owner, 2026-11-28): "what changed" shown among the examples (bench H01, H07)
    [{"label": "See what changed", "kind": "psg",
      "prompt": "What changed in the warfarin sodium tablet PSG?"},
     {"label": "See what changed", "kind": "psg",
      "prompt": "How has the abacavir sulfate tablet PSG changed since its first version?"}],
]
EXAMPLES = [slot[0] for slot in EXAMPLE_POOL]      # an app without the pool shows these

# Role tabs retired with Pill-ot 8 (owner, 2026-10-17); the app falls back to EXAMPLES.
ROLES: list = []

# Short, practical, and grounded in measured behaviour: the resolver genuinely handles
# brands/RLDs/typos (8,750 aliases); naming the form avoids a clarification round-trip; and
# detail answers are most complete over one or two products at a time.
TIPS = [
    "Name the product however you like — brand, active ingredient, or RLD number. "
    "Spelling doesn't have to be perfect.",
    "Ask about a product, a method (IVRT, PBE, dissolution…) or both at once: “acyclovir "
    "cream needs IVRT — which validation criteria apply?” takes the requirement from the "
    "product's guidance and the criteria from FDA's general guidance.",
    # The one capability nobody discovers unaided, and it also answers the question a
    # capped list raises on its own ("what happened to the other 244?").
    "Ask for a list, then narrow it: “which guidances require a charcoal block study?” "
    "then “of these, which are dry powder inhalers?”. Each follow-up works on the whole "
    "set, not just the names shown.",
    # 8.2.0 (owner, 2026-11-04): nothing else tells a user the ICH codes work or the chips exist
    "Ask about an ICH guideline by its code — Q1A(R2), E9(R1), M13B — and use “Guidances "
    "from” to answer from FDA's own guidances, ICH guidelines, or both.",
    # 8.18.0 (owner, 2026-11-28: "provide instructions in ?")
    "Ask what FDA changed in a guidance: “what changed in the warfarin PSG?” compares the current "
    "version with the earlier ones, back to 2003 for most PSGs, and “what changed in the latest "
    "batch?” covers FDA's newest revisions. An old version FDA no longer publishes cannot be linked.",
    "Attach a document with the paper clip in the question box (PDF or Word, up to 32 MB) — a protocol, SAP, SOP, report or letter. "
    "Press Send to check it: Pill-ot says what the document is, asks only what it needs, and lists "
    "the points it will look at against the guidances; Start shows each guidance requirement beside "
    "what your document says. Or ask anything about it. The document stays only in this chat.",
]
DISCLAIMER = ("Pill-ot Knows is an independent tool, not affiliated with or endorsed by the FDA. "
              "Answers are AI-generated from FDA guidance and may contain errors — always "
              "verify against the official FDA source. Not legal or regulatory advice. "
              # owner-approved wording, 2026-10-17 (Voyage AI joined with setup A search)
              "Your questions are processed by AI services (OpenAI and Voyage AI) "
              "to search the guidances and write the answer, and a document you attach is read by "
              "OpenAI. Pill-ot does not store them.")
RATE_LIMIT_MSG = ("You've reached today's preview limit of "
                  f"{DAILY_USER_CAP} questions. Pill-ot is in early preview — "
                  "check back tomorrow, or get in touch if you'd like full access.")
BUSY_MSG = ("Pill-ot is at capacity for today's preview. Please try again tomorrow.")

# ---------------------------------------------------------------------------
# Ephemeral state (in-memory)
# ---------------------------------------------------------------------------
_sessions: dict[str, dict] = {}          # sid -> {"state": ..., "seen": ts}
_user_counts: dict[str, dict] = {}       # userkey -> {"date": iso, "count": int}
_global = {"date": "", "count": 0}
_stats = {"total": 0, "by_date": {}}     # counts only, no content


def _load_stats() -> None:
    global _stats
    if STATS_FILE.exists():
        try:
            _stats = json.loads(STATS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass


def _save_stats() -> None:
    try:
        STATS_FILE.write_text(json.dumps(_stats), encoding="utf-8")
    except Exception:
        pass


def _today() -> str:
    return date.today().isoformat()


def _evict_idle() -> None:
    now = time.time()
    for sid in [s for s, v in _sessions.items() if now - v["seen"] > SESSION_TTL]:
        _sessions.pop(sid, None)


def _user_key(request: Request, token: str | None) -> str:
    """Identify the caller for the daily cap.

    This used to prefer the token — which the BROWSER generates and stores in
    localStorage. Clearing it, or sending a fresh random one per request, made you a new
    user every time, so the per-user cap was decorative and the only real limit was the
    global breaker (i.e. someone could burn the whole daily budget). The IP is the one
    identifier the client cannot choose, so it is now what counts.

    CF-Connecting-IP is set by Cloudflare, which every real request passes through; it is
    only trustworthy because the origin should not be reachable directly (see the firewall
    step in deploy/MAINTENANCE.md). The token survives solely for the admin bypass.
    """
    ip = request.headers.get("CF-Connecting-IP") or (request.client.host if request.client else "unknown")
    return f"ip:{ip}"


def _over_user_cap(userkey: str) -> bool:
    if not LIMITS_ENABLED:
        return False
    rec = _user_counts.get(userkey)
    if not rec or rec["date"] != _today():
        return False
    return rec["count"] >= DAILY_USER_CAP


def _over_global_cap() -> bool:
    """Today's real spend against the dollar breaker. R.spend_today() is process-local,
    so it resets on restart — acceptable here because the breaker guards against a runaway
    burst within a day, and the prepaid balance is the real financial backstop."""
    if not LIMITS_ENABLED:
        return False
    return R.spend_today() >= GLOBAL_DAILY_USD


def _bump(userkey: str) -> None:
    t = _today()
    rec = _user_counts.get(userkey)
    if not rec or rec["date"] != t:
        _user_counts[userkey] = {"date": t, "count": 1}
    else:
        rec["count"] += 1
    if _global["date"] != t:
        _global["date"], _global["count"] = t, 0
    _global["count"] += 1
    _stats["total"] += 1
    _stats["by_date"][t] = _stats["by_date"].get(t, 0) + 1
    _save_stats()


def _bump_sufficiency(verdict: str) -> None:
    """Observe-only: COUNT how often the corpus answers, and never what was asked.

    This file's contract is "NO database, NO content logging", and it is not negotiable
    for a verdict — the question, the answer and the `missing` phrase are all user content,
    and `missing` is the most revealing of the three because it names the subject in a
    handful of words. So a verdict lands here as one of three counters and nothing else.

    What that buys is the RATE, which is the only production number worth having before
    the check is allowed to change an answer: if `partial` sits at a few percent it is
    plausible, and if it sits at forty the judge is miscalibrated and would have refused
    forty percent of correct answers. Which SPECIFIC questions come out partial is a
    question for eval_sufficiency_live_v1_0.py (archive/eval_pillot7/), on prompts we own.
    """
    if verdict not in ("answers", "partial", "absent"):
        return
    suf = _stats.setdefault("sufficiency", {})
    suf[verdict] = suf.get(verdict, 0) + 1
    _save_stats()


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(title="Pill-ot (preview)")
app.add_middleware(
    CORSMiddleware, allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"], allow_headers=["*"])

engine: Engine | None = None


@app.on_event("startup")
def _startup() -> None:
    global engine
    _load_stats()
    engine = Engine()


class ChatReq(BaseModel):
    message: str
    session_id: str | None = None
    user_token: str | None = None
    # Pathways explicit scope: PSG keys (rld, or rld-form_code for multi-form PSGs) the
    # answer must be confined to. Absent or empty -> today's behaviour, unchanged.
    scope: list[str] | None = None
    # Per-request generation model, for A/B testing the answer voice without a redeploy
    # ("haiku" / "sonnet"). Absent -> today's hybrid routing. Validated in _gen_model
    # against a fixed set, so this can never point the engine at an arbitrary model.
    model: str | None = None
    # The user's answering model: "standard" (Standard GPT, the default), "thorough"
    # (Thorough GPT) or "claude". Validated against llm_provider.OPTIONS and the keys
    # installed on this server; anything else falls back to the default option.
    option: str | None = None
    # Per-request toggle for the cited-guidance panel and read. The server flag
    # PILLOT_CITED_GUIDANCE decides whether the feature EXISTS; this decides
    # whether the user wants it on this turn. Both must be true.
    external: bool = False
    # What the chat answers from when no list is selected: "all" (default), "psg" or
    # "general" (owner, 2026-10-17). A selected list overrides it.
    corpus: str | None = None
    # Which general guidances: ["FDA"], ["ICH"] or both / None (owner, 2026-11-03, option B).
    issuers: list[str] | None = None
    # Research mode (8.7.0, RESEARCH_MODE_PLAN.md R2): research a long question point by point.
    research: bool = False
    # 8.18.0: the app holds an attached document (its name). When this chat's server copy is gone (idle
    # timeout, restart), the reply is a "document_missing" event and the app sends the file again (N7).
    document: str | None = None


class DocumentReq(BaseModel):
    session_id: str | None = None
    name: str
    data: str            # the file, base64; held in the chat's memory only, never on disk or in a log


# The cited-guidance feature is off unless the SERVER says otherwise; /config passes that
# through so the UI never offers a switch the backend will ignore.
try:
    from cited_guidance import ENABLED as CG_ENABLED
except Exception:       # the module is optional; absent means the feature cannot run
    CG_ENABLED = False


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@app.get("/health")
def health() -> dict:
    spent = R.spend_today()
    return {"ok": engine is not None, "sessions": len(_sessions),
            "today": _global if _global["date"] == _today() else {"date": _today(), "count": 0},
            # Real spend since this process started today — the number to watch daily.
            "spend_usd": round(spent, 4),
            "spend_cap_usd": GLOBAL_DAILY_USD,
            "spend_pct": round(100 * spent / GLOBAL_DAILY_USD, 1) if GLOBAL_DAILY_USD else None,
            # Observe-only verdict counts. Absent entirely when the check is off, so the
            # field itself says whether anything is being observed.
            **({"sufficiency": _stats.get("sufficiency", {})} if R.SUFFICIENCY_ON else {})}


@app.get("/stats")
def stats(request: Request):
    """The owner's dashboard: messages per day and in total. Counts only, as stats.json
    holds them (no content, nothing per user). Locked to PILLOT_ADMIN_TOKEN, sent as the
    X-Pillot-Admin header; off when no token is set (owner, 2026-10-24)."""
    if not ADMIN_TOKEN or request.headers.get("x-pillot-admin", "") != ADMIN_TOKEN:
        return JSONResponse({"error": "not found"}, status_code=404)
    return {"total": _stats.get("total", 0), "by_date": _stats.get("by_date", {}),
            "spend_today_usd": round(R.spend_today(), 4), "version": getattr(R, "ENGINE_VERSION", "")}


@app.get("/config")
def config() -> dict:
    return {"examples": EXAMPLES, "example_pool": EXAMPLE_POOL, "roles": ROLES, "tips": TIPS, "disclaimer": DISCLAIMER,
            "user_cap": DAILY_USER_CAP,
            "version": getattr(R, "ENGINE_VERSION", "unknown"),
            # ENGINE_VERSION answers "which release"; this answers "which build", which is
            # the question people actually ask after a deploy. See deploy/bundle.sh.
            "build": BUILD,
            # What the answers are drawn from. Surfaced in the UI so a user can tell how
            # current the guidance is without having to ask.
            "corpus": {
                "fda_release": getattr(R, "FDA_RELEASE", ""),
                "psgs":        getattr(R, "CORPUS_PSGS", 0),
                "chunks":      getattr(R, "CORPUS_CHUNKS", 0),
                "missing":     getattr(R, "CORPUS_MISSING", 0),
                "guidances":   getattr(R, "CORPUS_GUIDANCES", 0),
                # the "Guidances from" chips (owner, 2026-11-03): FDA's own and ICH
                "guidances_ich": getattr(R, "CORPUS_GUIDANCES_ICH", 0),
                "guidances_fda": getattr(R, "CORPUS_GUIDANCES", 0) - getattr(R, "CORPUS_GUIDANCES_ICH", 0),
            },
            # WHETHER THE SWITCH SHOULD EXIST AT ALL. The front end rendered the
            # cited-guidance switch unconditionally, so on a server with the flag unset a
            # user could turn it on, wait, and get nothing — a control that silently does
            # nothing is worse than no control. The UI hides it when this is false.
            "external_available": CG_ENABLED,
            # The answering-model switch: only options whose key this server holds, each
            # with the exact models behind it (the UI shows them on hover).
            "options": engine.options() if engine is not None else []}


def _observe_sufficiency(question: str, answer: str) -> None:
    """Score one finished turn on a daemon thread, and swallow everything.

    Observe-only has to mean it. The judge runs after the answer is delivered, off the
    request thread, and any fault — timeout, rate limit, bad JSON — is discarded: an
    observation that can break an answer is not an observation. The verdict becomes a
    counter and the question and answer are dropped on the floor.
    """
    def run():
        try:
            v = R._answer_sufficiency(question, answer, engine.claude)
            if v.get("verdict"):
                _bump_sufficiency(v["verdict"])
        except Exception:
            pass
    try:
        threading.Thread(target=run, daemon=True).start()
    except Exception:
        pass


@app.post("/document")
def document(req: DocumentReq):
    """Attach a document to the chat (8.18.0; PILLOT9_PLAN N7, U1). No model call here: the document is
    read when the user asks about it. Errors are the user's words, never the file's content."""
    import base64
    import binascii
    import documents as DOC
    try:
        data = base64.b64decode(req.data, validate=True)
    except (binascii.Error, ValueError):
        return JSONResponse({"error": "bad_file", "message": "The file did not arrive whole. Please attach it again."},
                            status_code=400)
    _evict_idle()
    sid = req.session_id or uuid.uuid4().hex
    entry = _sessions.get(sid)
    if entry is None:
        entry = {"state": engine.new_session(), "seen": time.time()}
        _sessions[sid] = entry
    entry["seen"] = time.time()
    name = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "_", (req.name or "document").strip())[:120] or "document"
    try:
        info = engine.attach(entry["state"], name, data)
    except DOC.DocumentError as e:
        return JSONResponse({"error": "unreadable", "message": str(e)}, status_code=422)
    return {"session_id": sid, **info}


class ClearReq(BaseModel):
    session_id: str


@app.post("/document_clear")
def document_clear(req: ClearReq):
    """The user removed the document: it leaves the chat's memory now (N7)."""
    entry = _sessions.get(req.session_id)
    if entry is not None:
        engine.detach(entry["state"])
    return {"ok": True}


@app.post("/chat")
def chat(req: ChatReq, request: Request):
    msg = (req.message or "").strip()
    if not msg:
        return JSONResponse({"error": "empty"}, status_code=400)
    msg = msg[:MAX_RESEARCH_CHARS if req.research else MAX_MESSAGE_CHARS]

    userkey = _user_key(request, req.user_token)
    is_admin = bool(ADMIN_TOKEN) and req.user_token == ADMIN_TOKEN
    _evict_idle()
    sid = req.session_id or uuid.uuid4().hex
    entry = _sessions.get(sid)
    # R11 (8.7.0): a research run counts once, when it starts; its replies (Start, a fact,
    # Continue) are part of the same run and are neither counted nor stopped half way.
    followup = entry is not None and engine.research_followup(entry["state"], msg, req.research)
    if not is_admin and not followup:
        if _over_global_cap():
            return JSONResponse({"error": "busy", "message": BUSY_MSG}, status_code=503)
        if _over_user_cap(userkey):
            return JSONResponse({"error": "rate_limited", "message": RATE_LIMIT_MSG}, status_code=429)

    if entry is None:
        entry = {"state": engine.new_session(), "seen": time.time()}
        _sessions[sid] = entry
    entry["seen"] = time.time()
    if req.document and not entry["state"].get("doc"):
        # the app holds a document this chat no longer has (N7): it sends the file again, then this
        # message; nothing is counted (the turn never ran)
        def missing():
            yield _sse({"type": "session", "session_id": sid})
            yield _sse({"type": "document_missing", "name": req.document})
            yield _sse({"type": "done", "behavior": "document_missing"})
        return StreamingResponse(missing(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
    if not is_admin and not followup:    # owner traffic doesn't consume the public budget
        _bump(userkey)

    def gen():
        yield _sse({"type": "session", "session_id": sid})
        parts: list[str] = []
        behavior = None
        try:
            for ev in engine.stream_turn(entry["state"], msg, req.scope, req.model,
                                         external=req.external,
                                         option=req.option or "default",
                                         corpus=req.corpus, issuers=req.issuers,
                                         research=req.research):
                if ev.get("type") in ("token", "replace"):
                    fold_answer(parts, ev)
                elif ev.get("type") == "done":
                    behavior = ev.get("behavior")
                yield _sse(ev)
        except Exception as exc:  # never leak internals; keep the stream well-formed
            yield _sse({"type": "error",
                        "message": "Something went wrong generating that answer. Please try again."})
            yield _sse({"type": "done", "behavior": "error"})
            print(f"stream error: {type(exc).__name__}: {exc}", flush=True)
            return
        # Observe-only. AFTER the user has their answer, on a background thread, so the
        # judge cannot add a millisecond to the turn they waited for or take the answer
        # down with it if it fails. Counts only — see _bump_sufficiency.
        if R.SUFFICIENCY_ON and behavior == "answer":
            _observe_sufficiency(msg, "".join(parts))

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
