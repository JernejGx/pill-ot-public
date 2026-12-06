"""
Pill-ot Stats — the web service (v0.1; owner's plan 2026-11-07, S1-S12).

A thin layer over `pillot/be_calc/service.py`; every number comes from the method library.

- Address: stats.pill-ot.com, its own systemd service and port (S1, S3). Knows' backend
  (`webapp/backend/app.py`) is a separate process and is not imported.
- Sign-in: Cloudflare Access in front (S2). It passes the signed-in email in the
  `Cf-Access-Authenticated-User-Email` header; the email keys the daily limit, kept in
  memory only. Locally there is no header and the key is "local".
- Data (K5, S7): arrives with each request, is used in memory and dropped. Nothing is
  written to disk, and nothing a user sends is logged: errors are logged by type only,
  never with their message (a message can quote a value). `eval/eval_stats_app_v1_0.py`
  checks both.

    uvicorn app:app --port 8792            (from webapp/stats/backend)
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import logging
import math
import os
import sys
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pillot"))

from be_calc import service  # noqa: E402

import access  # noqa: E402  (Cloudflare Access token check, webapp/stats/backend/access.py)

SAMPLES = ROOT / "eval" / "calc" / "samples"        # example datasets (published references)
DIST = ROOT / "webapp" / "stats" / "frontend" / "dist"  # the built page, served from "/"
MAX_BODY = 8_000_000           # a 5 MB file is about 6.7 MB as base64 (intake caps the file at 5 MB)
DAILY_CAP = int(os.getenv("STATS_DAILY_CAP", "300"))
log = logging.getLogger("pillot.stats")

app = FastAPI(title="Pill-ot Stats", docs_url=None, redoc_url=None, openapi_url=None)
_counts: dict = {}              # (day, hashed email) -> runs today; memory only, gone on restart


def _clean(v):
    """JSON without NaN or infinity (a limit can be infinite; JSON has no word for it)."""
    if isinstance(v, float):
        return v if math.isfinite(v) else str(v)
    if isinstance(v, dict):
        return {str(k): _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if hasattr(v, "item") and not isinstance(v, (str, bytes)):     # numpy scalars
        return _clean(v.item())
    return v


def _json(obj, status=200):
    return JSONResponse(_clean(obj), status_code=status)


@app.middleware("http")
async def _signed_in(request: Request, call_next):
    """With Access configured, every API call but /api/health needs Cloudflare's signed token;
    the email the daily limit counts is the one inside it (access.py)."""
    path = request.url.path
    if access.enabled() and path.startswith("/api/") and path != "/api/health":
        try:
            request.state.email = access.verify(request.headers.get("cf-access-jwt-assertion", ""))
        except Exception as e:                    # bad or missing token, or the keys unreachable
            log.warning("access refused: %s", type(e).__name__)
            return JSONResponse({"error": "Please sign in again at stats.pill-ot.com."}, status_code=401)
    return await call_next(request)


def _user(request: Request) -> str:
    if access.enabled():
        email = getattr(request.state, "email", "")
    else:
        email = request.headers.get("cf-access-authenticated-user-email", "")
    email = email.strip().lower()
    return hashlib.sha256(email.encode()).hexdigest()[:16] if email else "local"


def _over_cap(user: str) -> bool:
    day = _dt.date.today().isoformat()
    for k in [k for k in _counts if k[0] != day]:
        del _counts[k]
    n = _counts.get((day, user), 0)
    if n >= DAILY_CAP:
        return True
    _counts[(day, user)] = n + 1
    return False


async def _body(request: Request) -> dict:
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        raise _TooLarge()
    raw = await request.body()
    if len(raw) > MAX_BODY:
        raise _TooLarge()
    try:
        import json
        body = json.loads(raw or b"{}")
    except ValueError:
        raise ValueError("the request is not valid JSON") from None
    if not isinstance(body, dict):
        raise ValueError("the request must be a JSON object")
    return body


class _TooLarge(Exception):
    pass


def _call(route: str, fn):
    try:
        return _json(fn())
    except ValueError as e:                       # the user's input: say what to fix
        return _json({"error": str(e)}, 422)
    except Exception as e:                        # ours: log the type only, never the message
        log.error("%s failed: %s", route, type(e).__name__)
        return _json({"error": "The calculation failed on our side. Nothing was kept; please try again "
                               "or report the method and settings used."}, 500)


@app.get("/api/health")
def health():
    return {"ok": True, "version": service.STATS_VERSION}


@app.get("/api/methods")
def methods():
    return _json(service.catalogue())


@app.get("/api/example/{method}")
def example(method: str, variant: str | None = None):
    if method not in service.EXAMPLES:
        return _json({"error": f"unknown method {method!r}"}, 404)
    if variant:
        more = {e[0]: e for e in service.MORE_EXAMPLES.get(method, [])}
        if variant not in more:
            return _json({"error": f"unknown example {variant!r}"}, 404)
        _, _, fname, settings, title, url = more[variant]
    else:
        fname, settings, title, url = service.EXAMPLES[method]
    data = (SAMPLES / fname).read_text(encoding="utf-8") if fname else None
    return _json({"filename": fname, "data": data, "settings": settings, "title": title, "url": url})


# The PSG panel (S6). POST, so the product a user looks at never appears in a URL or a log.
# The names of every guidance: the search runs in the browser, so the words typed never come here.
@app.get("/api/psg/list")
def psg_list():
    return _call("psg_list", lambda: {"psgs": service.psg_list()})


@app.post("/api/psg/facts")
async def psg_facts(request: Request):
    try:
        body = await _body(request)
    except (_TooLarge, ValueError):
        return _json({"error": "send {\"key\": \"PSG key\"}"}, 422)
    def go():
        f = service.psg_facts(body.get("key", ""))
        if body.get("method"):
            f["note"] = service.psg_check(body["method"], f["key"])
        return f
    return _call("psg_facts", go)


# Parameter first (owner, 2026-11-09). POST for the same reason: the product stays out of URLs and logs.
@app.post("/api/catalogue/psg")
async def catalogue_psg(request: Request):
    try:
        body = await _body(request)
    except (_TooLarge, ValueError):
        return _json({"error": "send {\"key\": \"PSG key\"}"}, 422)
    return _call("catalogue_psg", lambda: service.psg_tests(body.get("key", "")))


@app.post("/api/card/{method}")
async def card(method: str, request: Request):
    try:
        body = await _body(request)
    except _TooLarge:
        return _json({"error": f"The upload is too large; the limit is {service.intake.MAX_BYTES:,} bytes."}, 413)
    except ValueError as e:
        return _json({"error": str(e)}, 422)
    return _call("card", lambda: service.card(method, body))


@app.post("/api/run/{method}")
async def run(method: str, request: Request):
    try:
        body = await _body(request)
    except _TooLarge:
        return _json({"error": f"The upload is too large; the limit is {service.intake.MAX_BYTES:,} bytes."}, 413)
    except ValueError as e:
        return _json({"error": str(e)}, 422)
    if _over_cap(_user(request)):
        return _json({"error": f"Today's limit of {DAILY_CAP} calculations is reached. It resets at midnight."}, 429)
    return _call("run", lambda: service.run(method, body))


# The page itself (built by `npm run build` in webapp/stats/frontend). Mounted last, so the
# /api routes above always win. Absent in a checkout that has not been built.
if DIST.exists():
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=str(DIST), html=True), name="page")
