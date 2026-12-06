"""
access.py — check Cloudflare Access's signed login token on every API call (S2).

Cloudflare Access signs in the user (any email, one-time code) and then adds a JWT to each
request in the `Cf-Access-Jwt-Assertion` header. A request that reaches the server some other
way (the server's IP directly) has no valid token, and its `Cf-Access-Authenticated-User-Email`
header could say anything. So the app trusts only the email inside a token it has verified:

  - RS256 signature against Cloudflare's published keys for the team
    (https://<team>.cloudflareaccess.com/cdn-cgi/access/certs, cached for an hour);
  - `aud` contains the application's AUD tag, `iss` is the team's address, `exp` not passed.

On only when both settings are present in /etc/pillot/stats.env:
    STATS_ACCESS_TEAM=<team name>        (Zero Trust -> Settings -> Custom pages: <team>.cloudflareaccess.com)
    STATS_ACCESS_AUD=<application AUD>   (Zero Trust -> Access -> Applications -> the app -> Overview)
Off (no settings) locally and in the checks. Uses `cryptography` only (already installed).
"""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.request

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

TEAM = os.getenv("STATS_ACCESS_TEAM", "").strip()
AUD = os.getenv("STATS_ACCESS_AUD", "").strip()
_keys: dict = {"at": 0.0, "keys": {}}


def enabled() -> bool:
    return bool(TEAM and AUD)


def _b64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _fetch_keys() -> dict:
    """kid -> RSA public key, from the team's JWKS. Replaced in the checks."""
    url = f"https://{TEAM}.cloudflareaccess.com/cdn-cgi/access/certs"
    with urllib.request.urlopen(url, timeout=10) as r:
        jwks = json.loads(r.read())
    out = {}
    for k in jwks.get("keys", []):
        if k.get("kty") == "RSA":
            n, e = int.from_bytes(_b64(k["n"]), "big"), int.from_bytes(_b64(k["e"]), "big")
            out[k["kid"]] = rsa.RSAPublicNumbers(e, n).public_key()
    return out


def _key(kid: str):
    if time.time() - _keys["at"] > 3600 or kid not in _keys["keys"]:
        _keys["keys"], _keys["at"] = _fetch_keys(), time.time()
    return _keys["keys"].get(kid)


def verify(token: str, *, team: str | None = None, aud: str | None = None, now: float | None = None) -> str:
    """The verified email, or ValueError. `team`, `aud`, `now` are for the checks."""
    team, aud = team or TEAM, aud or AUD
    try:
        h64, p64, s64 = token.split(".")
        head, body = json.loads(_b64(h64)), json.loads(_b64(p64))
    except (ValueError, AttributeError):
        raise ValueError("malformed token") from None
    if head.get("alg") != "RS256":
        raise ValueError("unexpected algorithm")
    key = _key(head.get("kid", ""))
    if key is None:
        raise ValueError("unknown signing key")
    try:
        key.verify(_b64(s64), f"{h64}.{p64}".encode(), padding.PKCS1v15(), hashes.SHA256())
    except InvalidSignature:
        raise ValueError("bad signature") from None
    auds = body.get("aud") if isinstance(body.get("aud"), list) else [body.get("aud")]
    if aud not in auds:
        raise ValueError("wrong audience")
    if body.get("iss") != f"https://{team}.cloudflareaccess.com":
        raise ValueError("wrong issuer")
    if float(body.get("exp", 0)) < (now or time.time()):
        raise ValueError("expired")
    email = str(body.get("email", "")).strip().lower()
    if not email:
        raise ValueError("no email in token")
    return email
