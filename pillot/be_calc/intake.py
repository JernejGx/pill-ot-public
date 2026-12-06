"""
intake.py — turn what a user pastes or uploads into the rows a method takes (C1 step 3).

    table = read(data, filename)            # paste (str), CSV / TSV / text, or .xlsx (bytes)
    card  = propose(table, "abe")            # which column is which, codes, open questions
    rows  = apply(table, card["columns"], card["codes"], value="AUC")   # after the user confirms

Nothing is stored: the table lives in the caller's session memory only (plan, "Uploads live
in the session's memory only"). Nothing is guessed silently: every reading choice (delimiter,
decimal comma, header row, sheet, skipped comment lines) is a note on the table, and every
column role and treatment code is a proposal the user confirms on the card. A code the user
has not confirmed stops `apply()`.

The proposal here is deterministic (names, then content). The model may refine it in the
chat; it never edits the values.

Excel: openpyxl reads cell values only (no macros, no formulas evaluated: the value Excel
saved is the value used). Old .xls is refused with "save as .xlsx or CSV". openpyxl is
installed on the server by hand (plan D6).
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
from dataclasses import dataclass, field

MAX_BYTES = 5_000_000
MAX_ROWS = 50_000
MISSING = {"", "NA", "NAN", ".", "N/A", "-", "NULL", "BLQ"}

_NUM = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")
_DEC_COMMA = re.compile(r"^[+-]?\d*,\d+$")

# Column roles each method needs, in the order the card shows them.
ROLES = {
    "abe": ["subject", "period", "sequence", "treatment", "value"],
    "pbe": ["product", "batch", "container", "stage", "distance", "value"],
    "f2": ["product", "unit", "time", "value"],
}
ROLES["mixed"] = ROLES["rsabe"] = ROLES["nti"] = ROLES["abe"]
ROLES["ratio"] = ["product", "batch", "container", "value"]     # units are pooled: batch and unit only identify them
# Equilibrium binding (owner, 2026-11-14): one row per product, replicate set and concentration; the value is the
# amount bound per amount of binder (x/m); a condition column (pH, acid pre-treatment) gives one analysis each.
ROLES["langmuir"] = ["product", "replicate", "conc", "ceq", "condition", "value"]
# Size distribution profiles (owner, 2026-11-14): one row per product, batch, sample, replicate measurement and size bin.
ROLES["emd"] = ["product", "batch", "container", "stage", "size", "value"]
# IVRT (owner, 2026-11-15): one row per diffusion cell (its slope), or per cell and sampling time (amount released per area).
ROLES["ivrt"] = ["product", "cell", "stage", "time", "value"]
OPTIONAL_BY_METHOD = {"ratio": {"batch", "container"}, "langmuir": {"conc"}, "ivrt": {"time"}}
OPTIONAL = {"sequence", "stage", "distance", "condition"}   # no life stage column: one stage; no distance or condition column: one analysis
CODED = {"treatment", "product"}        # roles whose values are mapped to T / R

_NAMES = {
    "subject": r"subj(ect)?s?|subject ?(id|no|number)|id|vol(unteer)?|patient|pat|pt|sub",
    "period": r"per(iod)?|p|visit",
    "sequence": r"seq(uence)?|grp|group|sequence ?group",
    "treatment": r"tr(ea)?t(ment)?|trt|tmt|tr|form(ulation)?|prod(uct)?|drug",
    "product": r"prod(uct)?|form(ulation)?|tr(ea)?t(ment)?|trt|drug",
    "batch": r"batch|lot|batch ?(no|id|number)|lot ?(no|id|number)",
    "container": r"container|can(ister)?|bottle|device|container ?(no|id)|unit|unit ?(no|id)|actuator|sample|sample ?(no|id)",
    "stage": r"stage|life ?stage|stage of life|life",
    "distance": r"dist(ance)?( ?\(?cm\)?)?|cm|mouth ?throat( model)?|model|breathing ?profile|profile|combination",
    "unit": r"unit|vessel|tablet|capsule|tab|cap|unit ?(no|id)",
    "time": r"time( ?(h|hr|hrs|hours?|min|mins|minutes?|s|sec))?|t|min(ute)?s?|h(our)?s?|hr|hrs|time ?point|sampling ?time",
    "cell": r"cell|cells|diffusion ?cell|vdc|cell ?(no|id|number)|franz ?cell",
    "replicate": r"rep(licate)?s?|set|replicate ?set|run|exp(eriment)?|series|repeat|rep ?(no|id)",
    "conc": r"(initial|start(ing)?|nominal|target|added) ?(conc(entration)?)?( ?m?mm| ?ppm)?|c ?0|c0|level",
    "ceq": r"c ?eq|unbound( ?conc(entration)?)?( ?m?mm| ?ppm)?|free( ?conc(entration)?)?|equilibrium( ?conc(entration)?)?|"
           r"filtrate( ?conc(entration)?)?|remaining",
    "condition": r"cond(ition)?s?|ph|medium|media|pre ?treat(ment)?|acid( ?pre ?treat(ment)?)?",
    "size": r"size( ?um| ?nm| ?micron(s)?)?|bin|bin ?size|diameter|particle ?size|globule ?size|droplet ?size|size ?class|"
            r"um|µm|nm|micron(s)?|d ?um",
    "value": r"var|value|val|y|response|result|pk|auc.*|cmax|c ?max|tmax|dissolved|% ?dissolved|"
             r"percent ?dissolved|conc.*|dv50|d50|d10|d90|span|dose|bound|x ?/ ?m|amount ?bound|bound ?per ?g(ram)?|"
             r"vol(ume)?( ?pct| ?%| ?percent)?|freq(uency)?( ?pct| ?%)?|intensity|number( ?pct| ?%)?|q ?3|density|amount|fraction|slope|release ?rate|rate|"
             r"amount ?released|released|q|cumulative( amount)?",
}
_CODES = {"T": "T", "TEST": "T", "R": "R", "REF": "R", "REFERENCE": "R", "RLD": "R"}


@dataclass
class Table:
    columns: list
    rows: list                  # list of lists of str, one per data row
    source: str                 # "paste", "CSV file x.csv", "Excel file x.xlsx, sheet S"
    sha256: str                 # of what was received, before any reading choice
    notes: list = field(default_factory=list)

    def column(self, name):
        i = self.columns.index(name)
        return [r[i] for r in self.rows]

    def describe(self) -> str:
        return (f"{self.source}; {len(self.rows)} rows x {len(self.columns)} columns "
                f"({', '.join(self.columns)}); received SHA-256 {self.sha256}"
                + ("; " + "; ".join(self.notes) if self.notes else ""))


def _is_num(s: str) -> bool:
    return bool(_NUM.match(s.strip()))


def _norm(name: str) -> str:
    n = re.sub(r"\(.*?\)|\[.*?\]", "", str(name)).strip().lower()
    return re.sub(r"[\s_.\-]+", " ", n).strip()


def _finish(grid, source, digest, notes) -> Table:
    grid = [[c.strip() for c in r] for r in grid]
    grid = [r for r in grid if any(r)]
    if not grid:
        raise ValueError("no data found")
    for i, r in enumerate(grid):
        while r and len(r) > len(grid[0]) and not r[-1]:
            r.pop()                                  # trailing empty cells from Excel or a stray delimiter
        if len(r) != len(grid[0]):
            raise ValueError(f"row {i + 1} has {len(r)} cells, the first row has {len(grid[0])}: "
                             "every row needs the same columns")
    first, rest = grid[0], grid[1:]
    if not any(_is_num(c) for r in grid for c in r):
        raise ValueError("no numbers found: only text, or only a header row")
    if not any(_is_num(c) for c in first) and any(_is_num(c) for r in rest for c in r):
        header = first
        body = rest
        notes.append("first row read as column names")
    else:
        header = [f"column {i + 1}" for i in range(len(first))]
        body = grid
        notes.append("no header row found: columns are numbered")
    seen = {}
    cols = []
    for h in header:
        h = h or "unnamed"
        seen[h] = seen.get(h, 0) + 1
        cols.append(h if seen[h] == 1 else f"{h} ({seen[h]})")
    if len(body) > MAX_ROWS:
        raise ValueError(f"{len(body)} rows; the limit is {MAX_ROWS}")
    if not body:
        raise ValueError("only a header row, no data")
    return Table(cols, body, source, digest, notes)


def _read_text(text: str, source: str, digest: str, notes: list) -> Table:
    lines = text.splitlines()
    comments = [ln for ln in lines if ln.lstrip().startswith("#")]
    lines = [ln for ln in lines if ln.strip() and not ln.lstrip().startswith("#")]
    if comments:
        notes.append(f"{len(comments)} comment line(s) starting with # skipped")
    if not lines:
        raise ValueError("no data found")
    head = lines[0]
    if "\t" in head:
        delim, label = "\t", "tab"
    elif ";" in head:
        delim, label = ";", "semicolon"
    elif "," in head:
        delim, label = ",", "comma"
    elif "|" in head:
        delim, label = "|", "bar"
    else:
        delim, label = None, "space"
    notes.append(f"{label}-separated")
    if delim is None:
        grid = [ln.split() for ln in lines]
    else:
        grid = list(csv.reader(lines, delimiter=delim))
    if delim != ",":
        hits = sum(1 for r in grid for c in r if _DEC_COMMA.match(c.strip()))
        if hits:
            grid = [[c.replace(",", ".") if _DEC_COMMA.match(c.strip()) else c for c in r] for r in grid]
            notes.append(f"decimal commas read as decimal points ({hits} values)")
    return _finish(grid, source, digest, notes)


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v).upper()
    if isinstance(v, float):
        return repr(v)
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return str(v)


def _read_xlsx(data: bytes, filename: str, sheet, digest: str, notes: list) -> Table:
    try:
        import openpyxl
    except ImportError as e:                         # the server needs it installed by hand (D6)
        raise ValueError("Excel files cannot be read here yet: please paste the data or save it as CSV") from e
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        names = wb.sheetnames
        if sheet is None:
            sheet = names[0]
        elif sheet not in names:
            raise ValueError(f"no sheet {sheet!r}; the sheets are {', '.join(names)}")
        grid = [[_cell(v) for v in row] for row in wb[sheet].iter_rows(values_only=True)]
    finally:
        wb.close()
    if len(names) > 1:
        notes.append(f"sheet {sheet!r} read; the file also has {', '.join(n for n in names if n != sheet)}")
    return _finish(grid, f"Excel file {filename}, sheet {sheet}", digest, notes)


def read(data, filename: str | None = None, *, sheet: str | None = None) -> Table:
    """data: pasted text (str) or a file's bytes. Raises ValueError with a plain message."""
    raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    if len(raw) > MAX_BYTES:
        raise ValueError(f"{len(raw):,} bytes; the limit is {MAX_BYTES:,}")
    digest = hashlib.sha256(raw).hexdigest()
    notes = []
    name = filename or ""
    if raw[:4] == b"\xd0\xcf\x11\xe0" or name.lower().endswith(".xls"):
        raise ValueError("old Excel format (.xls): please save it as .xlsx or CSV")
    if raw[:4] == b"PK\x03\x04" or name.lower().endswith((".xlsx", ".xlsm")):
        return _read_xlsx(raw, name or "upload.xlsx", sheet, digest, notes)
    if isinstance(data, str):
        text, source = data, "pasted text"
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
            notes.append("not UTF-8: read as Windows-1252")
        source = f"file {name}" if name else "uploaded file"
    return _read_text(text, source, digest, notes)


# ---- the column card -------------------------------------------------------------------

def _by_name(col: str, role: str) -> bool:
    return bool(re.fullmatch(_NAMES[role], _norm(col)))


def _values(table, col):
    return [v for v in table.column(col) if v.strip().upper() not in MISSING]


def _numeric(table, col) -> bool:
    vals = _values(table, col)
    return bool(vals) and all(_is_num(v) for v in vals)


def _looks_sequence(table, col) -> bool:
    vals = set(_values(table, col))
    return bool(vals) and all(re.fullmatch(r"[TRAB]{2,6}", v.upper()) for v in vals)


def _looks_coded(table, col) -> bool:
    return len({v.upper() for v in _values(table, col)}) == 2


def propose(table: Table, method: str) -> dict:
    """The column card: {"columns": {role: column | [columns] for value}, "codes": {raw: "T"/"R"/None},
    "questions": [...], "notes": [...]}. A role left None or a code left None is a question."""
    if method not in ROLES:
        raise ValueError(f"method is one of {', '.join(ROLES)}")
    roles = ROLES[method]
    cols = {r: None for r in roles}
    free = list(table.columns)
    notes, questions = [], []
    for role in [r for r in roles if r != "value"]:           # by name first
        for c in free:
            if _by_name(c, role):
                cols[role] = c
                free.remove(c)
                break
    if "sequence" in roles and cols["sequence"] is None:      # then by content
        for c in free:
            if _looks_sequence(table, c):
                cols["sequence"] = c
                free.remove(c)
                break
    coded = next((r for r in roles if r in CODED), None)
    if coded and cols[coded] is None:
        for c in free:
            if not _numeric(table, c) and _looks_coded(table, c) and not _looks_sequence(table, c):
                cols[coded] = c
                free.remove(c)
                break
    logged = [c for c in free if re.match(r"^(log|ln)", _norm(c))]
    for c in logged:
        free.remove(c)
        notes.append(f"column {c!r} looks already log-transformed: not used (the method takes the logs)")
    values = [c for c in free if _numeric(table, c)]
    named = [c for c in values if _by_name(c, "value")]
    cols["value"] = values if method in ("pbe", "ratio") else (named or values)     # often several endpoints
    if method == "emd" and cols.get("stage") is None:                  # a replicate measurement is the level within a sample
        for c in list(free):
            if re.fullmatch(_NAMES["replicate"] + r"|meas(urement)?|rep(eat)?", _norm(c)):
                cols["stage"] = c
                free.remove(c)
                values = [v for v in values if v != c]
                cols["value"] = [v for v in cols["value"] if v != c]
                break
    if method == "langmuir" and len(cols["value"]) > 1:
        bound = [c for c in cols["value"] if re.search(r"bound|x ?/ ?m", _norm(c))]
        cols["value"] = bound[:1] or cols["value"]
    if not cols["value"]:
        questions.append("Which column holds the measured values?")
    elif len(cols["value"]) > 1:
        notes.append(f"{len(cols['value'])} value columns ({', '.join(cols['value'])}): "
                     "each is analysed on its own")
    for role in roles:
        if role != "value" and cols[role] is None and role not in OPTIONAL and role not in OPTIONAL_BY_METHOD.get(method, ()):
            questions.append(f"Which column is the {role}?")
    codes = {}
    if coded and cols[coded]:
        for v in sorted({v for v in _values(table, cols[coded])}):
            codes[v] = _CODES.get(v.upper())
        if len(codes) != 2:
            questions.append(f"The {coded} column has {len(codes)} different values "
                             f"({', '.join(codes)}); a test and a reference are needed.")
        elif None in codes.values() or len(set(codes.values())) != 2:
            codes = {k: None for k in codes}
            questions.append(f"Which of {' / '.join(codes)} is the test product, and which the reference?")
    return {"method": method, "columns": cols, "codes": codes, "questions": questions, "notes": notes}


def apply(table: Table, columns: dict, codes: dict | None = None, *, value: str | None = None) -> list:
    """Rows as the method takes them, after the user confirmed the card. `value` picks one
    value column when the card has several."""
    vcols = columns.get("value")
    if isinstance(vcols, list):
        if value is None:
            if len(vcols) != 1:
                raise ValueError(f"choose one value column: {', '.join(vcols)}")
            value = vcols[0]
        elif value not in vcols:
            raise ValueError(f"{value!r} is not one of the value columns")
    else:
        value = value or vcols
    roles = {r: c for r, c in columns.items() if r != "value" and c}
    roles["value"] = value
    for r, c in roles.items():
        if c not in table.columns:
            raise ValueError(f"no column {c!r}")
    idx = {r: table.columns.index(c) for r, c in roles.items()}
    out = []
    for row in table.rows:
        d = {r: row[i] for r, i in idx.items()}
        for r in CODED & d.keys():
            raw = d[r]
            mapped = (codes or {}).get(raw)
            if mapped not in ("T", "R"):
                raise ValueError(f"{r} code {raw!r} is not confirmed as test or reference")
            d[r] = mapped
        out.append(d)
    return out


def from_wide(table: Table, product: str, time_column: str | None = None) -> list:
    """A dissolution table with one row per time point and one column per unit (the usual
    lab export) -> long rows (product, unit, time, value) for one product."""
    if product not in ("T", "R"):
        raise ValueError("product is 'T' or 'R'")
    tc = time_column or next((c for c in table.columns if _by_name(c, "time")), table.columns[0])
    units = [c for c in table.columns if c != tc]
    out = []
    for row in table.rows:
        t = row[table.columns.index(tc)]
        for u in units:
            out.append({"product": product, "unit": u, "time": t, "value": row[table.columns.index(u)]})
    return out


def f2_profiles(rows: list):
    """Long f2 rows -> (times, test {unit: [values by time]}, ref {...}) for `f2.f2()`."""
    times = sorted({float(r["time"]) for r in rows})
    prof = {"T": {}, "R": {}}
    for r in rows:
        if str(r["value"]).strip().upper() in MISSING:
            raise ValueError(f"unit {r['unit']} has no value at time {r['time']}: f2 needs every point")
        prof[r["product"]].setdefault(r["unit"], {})[float(r["time"])] = float(r["value"])
    out = []
    for p in ("T", "R"):
        if not prof[p]:
            raise ValueError(f"no {'test' if p == 'T' else 'reference'} units")
        units = {}
        for u, by_t in prof[p].items():
            if set(by_t) != set(times):
                raise ValueError(f"unit {u} does not have a value at every time point")
            units[u] = [by_t[t] for t in times]
        out.append(units)
    return times, out[0], out[1]
