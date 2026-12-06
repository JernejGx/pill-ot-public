"""
read_rda.py — a minimal reader for R's .rda files (XDR serialization, version 2).

Only what the BE calculator's reference data needs: lists and data frames of numbers,
integers and strings, with their attributes. No R, no extra package. Used by
`eval_be_calc_v1_0.py` to read `data/f2_shah1998/shah1998.rda` (bootf2's copy of
Shah et al. 1998). Raises on anything else rather than guessing.
"""
from __future__ import annotations

import bz2
import gzip
import lzma
import math
import struct

NILVALUE, SYMSXP, LISTSXP, CHARSXP = 254, 1, 2, 9
LGLSXP, INTSXP, REALSXP, STRSXP, VECSXP = 10, 13, 14, 16, 19
NA_INT = -2147483648


class _R:
    def __init__(self, b):
        self.b, self.i, self.refs = b, 0, []

    def int(self):
        v = struct.unpack(">i", self.b[self.i:self.i + 4])[0]
        self.i += 4
        return v

    def item(self):
        flags = self.int()
        typ, has_attr, has_tag = flags & 0xFF, bool(flags & (1 << 9)), bool(flags & (1 << 10))
        if typ == NILVALUE:
            return None
        if typ == 255:                                   # REFSXP
            return self.refs[(flags >> 8) - 1]
        if typ == SYMSXP:
            s = self.item()
            self.refs.append(s)
            return s
        if typ == LISTSXP:                               # pairlist: attributes
            out = {}
            while True:
                attr = self.item() if has_attr else None
                tag = self.item() if has_tag else None
                out[tag] = self.item()
                nxt = self.int()
                if (nxt & 0xFF) == NILVALUE:
                    return out
                has_attr, has_tag = bool(nxt & (1 << 9)), bool(nxt & (1 << 10))
                if (nxt & 0xFF) != LISTSXP:
                    raise ValueError("unexpected pairlist tail")
        if typ == CHARSXP:
            n = self.int()
            if n == -1:
                return None
            s = self.b[self.i:self.i + n].decode("utf-8")
            self.i += n
            return s
        if typ in (LGLSXP, INTSXP):
            n = self.int()
            v = [self.int() for _ in range(n)]
            val = [None if x == NA_INT else x for x in v]
        elif typ == REALSXP:
            n = self.int()
            val = list(struct.unpack(f">{n}d", self.b[self.i:self.i + 8 * n]))
            self.i += 8 * n
            val = [None if math.isnan(x) else x for x in val]
        elif typ == STRSXP:
            n = self.int()
            val = [self.item() for _ in range(n)]
        elif typ == VECSXP:
            n = self.int()
            val = [self.item() for _ in range(n)]
        else:
            raise ValueError(f"R type {typ} is not supported")
        attrs = self.item() if has_attr else {}
        names = (attrs or {}).get("names")
        if typ == VECSXP and names:
            return dict(zip(names, val))
        return val


def read_rda(path) -> dict:
    raw = open(path, "rb").read()
    for f in (bz2.decompress, gzip.decompress, lzma.decompress):
        try:
            raw = f(raw)
            break
        except Exception:
            continue
    if not raw.startswith(b"RDX2\nX\n"):
        raise ValueError("not an R version-2 XDR .rda file")
    r = _R(raw[7:])
    if r.int() != 2:
        raise ValueError("only serialization version 2 is supported")
    r.int(), r.int()                                     # R version, minimal version
    top = r.item()                                       # pairlist {name: object}
    return top
