"""
mixed.py — FDA's mixed model for average BE in replicate designs (plan D2).

FDA's statistics guidance and the replicate-design PSGs (e.g. progesterone, warfarin) give
the analysis as SAS PROC MIXED:

    PROC MIXED; CLASSES SEQ SUBJ PER TRT;
      MODEL Y = SEQ PER TRT / DDFM=SATTERTH;
      RANDOM TRT / TYPE=FA0(2) SUB=SUBJ G;
      REPEATED / GRP=TRT SUB=SUBJ;
      ESTIMATE 'T vs. R' TRT 1 -1 / CL ALPHA=0.1;

That is: fixed sequence, period and formulation; per subject a random (T, R) pair with an
unstructured 2x2 covariance G (FA0(2) is its Cholesky form, so G stays positive
semi-definite); a separate within-subject variance for T and for R; REML; Satterthwaite
degrees of freedom for the T - R estimate.

Here: REML by Fisher scoring on (G_TT, G_TR, G_RR, s2_WT, s2_WR), falling back to the
Cholesky form when G would not be positive semi-definite; the Satterthwaite df from the
gradient of var(T - R) and the inverse observed information at the optimum.

Answer keys (`eval/eval_be_calc_v1_0.py`): SPSS MIXED results for 30 public and generated
datasets as published in ReplicateBE.jl's validation table (EMA dataset I among them, which
Phoenix also gives: 1.0710-1.2489 on the BEBAC forum).
"""
from __future__ import annotations

import math

import numpy as np
from scipy import optimize, sparse, stats

from .abe import _clean
from .report import Result, geometric_means

ALPHA = 0.05
LIMITS = (0.80, 1.25)
MAX_VALUES = 5000           # dense REML; a BE study is far below this

REFERENCES = [
    "FDA, Statistical Approaches to Establishing Bioequivalence (guidance for industry, final May 2026), and the "
    "replicate-design PSGs (e.g. progesterone 019781): SAS PROC MIXED, RANDOM TRT/TYPE=FA0(2), "
    "REPEATED/GRP=TRT, DDFM=SATTERTH.",
    "Answer keys: SPSS MIXED results in the ReplicateBE.jl validation table (Arnautov, github.com/"
    "PharmCat/ReplicateBE.jl), incl. EMA dataset I; Phoenix/WinNonlin for EMA dataset I "
    "(forum.bebac.at entry 8245).",
]
FORMULAS = [
    ("model", "ln(y) = sequence + period + formulation + subject effect for that formulation + error"),
    ("random effects", "(b_T, b_R) per subject ~ N(0, G), G = [[G_TT, G_TR], [G_TR, G_RR]] (FA0(2): G = L L')"),
    ("within-subject", "error variance s2_WT for T values, s2_WR for R values"),
    ("V", "V_i = Z_i G Z_i' + diag(s2_W of each value), per subject i"),
    ("REML", "-2 l_R = (N - p) ln(2 pi) + ln|V| + ln|X'V^-1 X| + r'V^-1 r,  r = y - X b"),
    ("estimate", "b = (X'V^-1 X)^-1 X'V^-1 y;  d = T - R coefficient, var(d) = [(X'V^-1 X)^-1]_TT"),
    ("Satterthwaite df", "df = 2 var(d)^2 / (g' A g),  g = d var(d) / d theta,  A = inverse observed information"),
    ("90% CI", "exp(d -/+ t(1 - alpha, df) sqrt(var(d)))"),
    ("criterion", "ABE when lower >= 0.80 and upper <= 1.25"),
]
SAS = """
data be; infile 'data.csv' dsd firstobs=2; input subject $ sequence $ period $ treatment $ value;
  logval = log(value); run;
proc mixed data=be;
  class sequence subject period treatment;
  model logval = sequence period treatment / ddfm=satterth;
  random treatment / type=fa0(2) sub=subject g;
  repeated / grp=treatment sub=subject;
  estimate 'T vs. R' treatment -1 1 / cl alpha=0.1;   /* R before T in sort order */
run;
"""
R_CODE = """
# nlme cannot fit FA0(2) with GRP= residuals in one call; ReplicateBE.jl (Julia) does:
#   using ReplicateBE, CSV, DataFrames
#   be = rbe(CSV.File("data.csv") |> DataFrame, dvar = :logval, subject = :subject,
#            formulation = :treatment, period = :period, sequence = :sequence)
#   confint(be)[end]
"""


def _design(data, seqs):
    subj = sorted({d[0] for d in data})
    per = sorted({d[1] for d in data})
    sq = sorted(set(seqs.values()))
    cols = 1 + (len(sq) - 1) + (len(per) - 1) + 1
    X = np.zeros((len(data), cols))
    for i, (s, p, t, _) in enumerate(data):
        X[i, 0] = 1.0
        k = sq.index(seqs[s])
        if k:
            X[i, k] = 1.0
        k = per.index(p)
        if k:
            X[i, len(sq) - 1 + k] = 1.0
        X[i, -1] = 1.0 if t == "T" else 0.0
    y = np.array([d[3] for d in data])
    zt = np.array([1.0 if d[2] == "T" else 0.0 for d in data])
    zr = 1.0 - zt
    owner = np.array([subj.index(d[0]) for d in data])
    same = owner[:, None] == owner[None, :]
    # derivative matrices of V for theta = (G_TT, G_TR, G_RR, s2_WT, s2_WR): V is linear in theta
    dV = [sparse.csr_matrix(same * np.outer(zt, zt)),
          sparse.csr_matrix(same * (np.outer(zt, zr) + np.outer(zr, zt))),
          sparse.csr_matrix(same * np.outer(zr, zr)),
          sparse.diags(zt).tocsr(), sparse.diags(zr).tocsr()]
    return X, y, dV, len(subj), sq


def _parts(theta, X, y, dV):
    V = sum(t * d for t, d in zip(theta, dV)).toarray()
    try:
        Lc = np.linalg.cholesky(V)
    except np.linalg.LinAlgError:
        return None
    Vi = np.linalg.inv(V)
    XtVi = X.T @ Vi
    C = np.linalg.inv(XtVi @ X)
    P = Vi - XtVi.T @ C @ XtVi
    b = C @ XtVi @ y
    r = y - X @ b
    logdet = 2 * np.log(np.diag(Lc)).sum() + np.linalg.slogdet(XtVi @ X)[1]
    m2l = (len(y) - X.shape[1]) * math.log(2 * math.pi) + logdet + float(r @ Vi @ r)
    return {"P": P, "C": C, "b": b, "Vi": Vi, "XtVi": XtVi, "m2l": m2l}


def _score_info(pt, y, dV):
    P = pt["P"]
    PdV = [d.T.dot(P.T).T for d in dV]                  # P @ dV_k, dense
    Py = P @ y
    score = np.array([-0.5 * np.trace(A) + 0.5 * float(Py @ (d @ Py)) for A, d in zip(PdV, dV)])
    k = len(dV)
    exp_i = np.empty((k, k))
    obs_i = np.empty((k, k))
    for a in range(k):
        for c in range(a, k):
            tr = float(np.sum(PdV[a] * PdV[c].T))
            q = float(Py @ (dV[a] @ (P @ (dV[c] @ Py))))
            exp_i[a, c] = exp_i[c, a] = 0.5 * tr
            obs_i[a, c] = obs_i[c, a] = -0.5 * tr + q
    return score, exp_i, obs_i


def _psd(theta):
    g = np.array([[theta[0], theta[1]], [theta[1], theta[2]]])
    return np.linalg.eigvalsh(g).min() >= -1e-12 and theta[3] > 0 and theta[4] > 0


def _score(pt, y, dV):
    Py = pt["P"] @ y
    return np.array([-0.5 * float(d.multiply(pt["P"]).sum()) + 0.5 * float(Py @ (d @ Py)) for d in dV])


def _fit(X, y, dV, start):
    """Fisher scoring in theta; if a step is cut by G >= 0 or scoring does not settle, the
    optimum is on (or near) the boundary and is finished in FA0(2)'s Cholesky form."""
    theta = np.array(start, dtype=float)
    pt = _parts(theta, X, y, dV)
    blocked, settled = False, False
    for _ in range(100):
        score, exp_i, _ = _score_info(pt, y, dV)
        step = np.linalg.lstsq(exp_i, score, rcond=None)[0]
        lam = 1.0
        while lam > 1e-6:
            cand = theta + lam * step
            if _psd(cand):
                pc = _parts(cand, X, y, dV)
                if pc is not None and pc["m2l"] <= pt["m2l"] + 1e-10:
                    break
            else:
                blocked = True
            lam /= 2
        else:
            break
        settled = abs(pt["m2l"] - pc["m2l"]) < 1e-12 and np.max(np.abs(cand - theta)) < 1e-10
        theta, pt = cand, pc
        if settled:
            break
    if blocked or not settled:
        chol = _fit_cholesky(X, y, dV, theta)
        if chol is not None and chol[1]["m2l"] < pt["m2l"]:
            theta, pt = chol
    return theta, pt


def _fit_cholesky(X, y, dV, theta):
    """REML over x = (a, b, c, ln s2_WT, ln s2_WR), G = [[a, 0], [b, c]] [[a, 0], [b, c]]'."""
    g = np.array([[theta[0], theta[1]], [theta[1], theta[2]]])
    w, v = np.linalg.eigh(g)
    g = v @ np.diag(np.clip(w, 1e-6 * max(w.max(), 1e-12), None)) @ v.T
    L = np.linalg.cholesky(g)
    x0 = np.array([L[0, 0], L[1, 0], L[1, 1], math.log(theta[3]), math.log(theta[4])])

    def th(x):
        return np.array([x[0] ** 2, x[0] * x[1], x[1] ** 2 + x[2] ** 2, math.exp(x[3]), math.exp(x[4])])

    def f(x):
        pt = _parts(th(x), X, y, dV)
        if pt is None:
            return 1e300, np.zeros(5)
        s = _score(pt, y, dV)
        a, b, c = x[:3]
        J = np.array([[2 * a, 0, 0, 0, 0], [b, a, 0, 0, 0], [0, 2 * b, 2 * c, 0, 0],
                      [0, 0, 0, math.exp(x[3]), 0], [0, 0, 0, 0, math.exp(x[4])]])
        return pt["m2l"], -2 * J.T @ s

    res = optimize.minimize(f, x0, jac=True, method="BFGS", options={"gtol": 1e-9, "maxiter": 2000})
    t = th(res.x)
    pt = _parts(t, X, y, dV)
    return None if pt is None else (t, pt)


def _start(data):
    """Method-of-moments start: within variances from repeated values, G from subject means."""
    by = {}
    for s, _, t, v in data:
        by.setdefault((s, t), []).append(v)
    w = {}
    for t in "TR":
        reps = [vals for (s, tt), vals in by.items() if tt == t and len(vals) > 1]
        ss = sum(sum((x - np.mean(v)) ** 2 for x in v) for v in reps)
        dfw = sum(len(v) - 1 for v in reps)
        w[t] = ss / dfw if dfw else None
    if w["T"] is None:
        w["T"] = w["R"]
    if w["R"] is None:
        w["R"] = w["T"]
    if w["R"] is None:
        raise ValueError("no subject has a formulation twice: this is not a replicate design")
    mt = {s: np.mean(v) for (s, t), v in by.items() if t == "T"}
    mr = {s: np.mean(v) for (s, t), v in by.items() if t == "R"}
    gt = max(np.var(list(mt.values()), ddof=1) - w["T"] / 2, 1e-3)
    gr = max(np.var(list(mr.values()), ddof=1) - w["R"] / 2, 1e-3)
    return [gt, 0.9 * math.sqrt(gt * gr), gr, w["T"], w["R"]]


def _period_key(p):
    return (0, float(p), p) if p.replace(".", "", 1).isdigit() else (1, 0.0, p)


def sequences(rows, data):
    """{subject: sequence}: the sequence column when given. Else each subject's treatment order;
    a subject with a missing value is assigned the one complete sequence that agrees with the
    periods it has (a missing value can come from a missing-value marker in a row)."""
    given = {str(r["subject"]).strip(): str(r["sequence"]).strip() for r in rows if r.get("sequence")}
    if given:
        return given, []
    seen = {}
    for r in rows:
        t = str(r["treatment"]).strip().upper()
        seen.setdefault(str(r["subject"]).strip(), {})[str(r["period"]).strip()] = t
    obs = {}
    for s, p, t, _ in data:
        obs.setdefault(s, {})[p] = t
    periods = sorted({p for d in seen.values() for p in d}, key=_period_key)
    full = {"".join(d[p] for p in periods) for d in seen.values() if len(d) == len(periods)}
    seqs, odd = {}, []
    for s, d in obs.items():
        fits = [q for q in full if all(q[periods.index(p)] == t for p, t in d.items())]
        if len(fits) == 1:
            seqs[s] = fits[0]
        else:
            seqs[s] = "".join(d[p] for p in sorted(d, key=_period_key))
            odd.append(s)
    notes = ["No sequence column: sequences taken from each subject's treatment order by period."]
    if odd:
        notes.append(f"Subject(s) {', '.join(sorted(odd, key=_period_key))}: no single complete sequence "
                     "fits their data, so each counts as a sequence of its own. Add a sequence column.")
    return seqs, notes


def mixed_abe(rows, *, log=True, alpha=ALPHA, limits=LIMITS) -> Result:
    """rows: subject, period, treatment ('T'/'R'), value, and sequence (derived from each
    subject's treatment order when absent). log=False: the values are already natural logs."""
    data, used, excluded = _clean(rows, log)
    if len(data) > MAX_VALUES:
        raise ValueError(f"{len(data)} values; this analysis takes up to {MAX_VALUES}")
    seqs, notes = sequences(rows, data)
    X, y, dV, n, sq = _design(data, seqs)
    if np.linalg.matrix_rank(X) < X.shape[1]:
        raise ValueError("sequence, period and treatment cannot be separated in this data")
    theta, pt = _fit(X, y, dV, _start(data))
    score, _, obs_i = _score_info(pt, y, dV)
    k = X.shape[1] - 1
    d, var = float(pt["b"][k]), float(pt["C"][k, k])
    CX = pt["C"] @ pt["XtVi"]                       # (X'V^-1X)^-1 X'V^-1
    g = np.array([float(CX[k] @ (dv @ CX[k])) for dv in dV])
    G = np.array([[theta[0], theta[1]], [theta[1], theta[2]]])
    boundary = np.linalg.eigvalsh(G).min() < 1e-6 * max(1e-12, abs(G).max())
    if boundary:
        # G has rank 1: FA0(2)'s second Cholesky element sits at 0 and SAS holds it fixed.
        # Information and gradient in the remaining parameters x = (l1, l2, s2_WT, s2_WR),
        # G = l l': I_x = J' I J - sum_a score_a * d2 theta_a / dx2 (the score is not 0 at a
        # boundary in theta), g_x = J' g.
        i = 0 if theta[0] >= theta[2] else 2
        l1 = math.sqrt(max(G[i // 2, i // 2], 0.0))
        l2 = theta[1] / l1 if l1 else 0.0
        if i == 0:                                   # theta = (l1^2, l1 l2, l2^2, ...)
            J = np.array([[2 * l1, 0], [l2, l1], [0, 2 * l2]])
            H2 = [np.array([[2, 0], [0, 0]]), np.array([[0, 1], [1, 0]]), np.array([[0, 0], [0, 2]])]
        else:                                        # theta = (l2^2, l1 l2, l1^2, ...)
            J = np.array([[0, 2 * l2], [l2, l1], [2 * l1, 0]])
            H2 = [np.array([[0, 0], [0, 2]]), np.array([[0, 1], [1, 0]]), np.array([[2, 0], [0, 0]])]
        Jf = np.zeros((5, 4))
        Jf[:3, :2] = J
        Jf[3, 2] = Jf[4, 3] = 1.0
        info = Jf.T @ obs_i @ Jf
        info[:2, :2] -= sum(score[a] * H2[a] for a in range(3))
        g, A = Jf.T @ g, np.linalg.pinv(info)
        notes.append("The between-subject covariance G is at its boundary (rank 1); as in SAS, the "
                     "boundary parameter is held fixed for the Satterthwaite degrees of freedom.")
    else:
        A = np.linalg.pinv(obs_i)
    gag = float(g @ A @ g)
    df = 2 * var ** 2 / gag if gag > 0 else float("nan")
    if not df > 0:
        raise ValueError("the Satterthwaite degrees of freedom cannot be computed for this data")
    se = math.sqrt(var)
    tq = stats.t.ppf(1 - alpha, df)
    lo, hi = d - tq * se, d + tq * se
    pe, ci = math.exp(d), (math.exp(lo), math.exp(hi))
    if any(len(s) < 4 or s.count("T") < 2 for s in sq):
        notes.append("Partial replicate: T is given once per subject, so s2_WT and G_TT are not "
                     "separately estimable; the T - R estimate and its CI are, as in SAS.")
    s2wt, s2wr = float(theta[3]), float(theta[4])
    ws = [("subjects", n, ""), ("values", len(data), "after removing missing"),
          ("sequences", ", ".join(sq), ""),
          ("G_TT", theta[0], "between-subject variance, T"), ("G_TR", theta[1], "covariance"),
          ("G_RR", theta[2], "between-subject variance, R"),
          ("s2_WT", s2wt, "within-subject variance, T"), ("s2_WR", s2wr, "within-subject variance, R"),
          ("-2 REML log-likelihood", pt["m2l"], "incl. (N - p) ln(2 pi)"),
          ("treatment difference", d, "T - R on the log scale"), ("SE", se, "sqrt(var(d))"),
          ("df", df, "Satterthwaite"), ("t", tq, f"t(1-{alpha:g}, df)"),
          ("lower (log scale)", lo, ""), ("upper (log scale)", hi, ""),
          ("point estimate", pe, "exp(d)"), ("lower 90% CI", ci[0], ""), ("upper 90% CI", ci[1], "")]
    steps = ["Take the natural log of each value; drop missing values (the subject keeps its other periods).",
             "Fit the mixed model by REML: fixed sequence, period, formulation; a random (T, R) effect "
             "per subject with unstructured covariance G; separate within-subject variances for T and R.",
             "Take the T - R estimate and its variance from the generalized least squares fit.",
             "Satterthwaite degrees of freedom from the variance's sensitivity to the variance parameters.",
             f"Build the {100 * (1 - 2 * alpha):g}% confidence interval and back-transform.",
             f"ABE when the interval lies within {100 * limits[0]:.2f}-{100 * limits[1]:.2f}%."]
    return Result(method="Average bioequivalence (ABE), replicate design, FDA mixed model (SAS PROC MIXED FA0(2))",
                  passed=limits[0] <= ci[0] and ci[1] <= limits[1],
                  summary={**geometric_means(data), "point_estimate": pe, "ci_lower": ci[0], "ci_upper": ci[1], "df": df,
                           "s2_wt": s2wt, "s2_wr": s2wr, "m2reml": pt["m2l"], "subjects": n},
                  worksheet=ws, notes=notes,
                  criterion=(f"ABE when the 90% CI of the T/R ratio lies within {100 * limits[0]:.2f}-"
                             f"{100 * limits[1]:.2f}% (here {100 * ci[0]:.2f}-{100 * ci[1]:.2f}%, PE {100 * pe:.2f}%)."),
                  references=REFERENCES,
                  settings={"log-transform": log, "alpha": alpha, "limits": f"{limits[0]:g}-{limits[1]:g}",
                            "covariance": "FA0(2) / unstructured G, residual by formulation",
                            "estimation": "REML", "df": "Satterthwaite"},
                  procedure=steps, formulas=FORMULAS,
                  data=[dict(u, sequence=seqs[u["subject"]]) for u in used], excluded=excluded,
                  reproduce={"SAS (PROC MIXED, FDA)": SAS, "Julia (ReplicateBE.jl)": R_CODE},
                  module="pillot/be_calc/mixed.py")
