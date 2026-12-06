---
name: release
description: Cut a Pill-ot release — pick the number, bump the two version fields, write the RELEASES.md entry, update README and the handoff, run the static tier and the gate, and commit. Use when the owner says "release", "cut 8.0.x", "make a release" or "bump the version". Does not deploy; /deploy does that.
---

# /release — cut a Pill-ot release

A release is a commit on `main` that names one version everywhere and records what changed.
It does **not** touch the server; `/deploy` ships it afterwards.

Optional argument: the version (e.g. `/release 8.0.6`). Without one, propose it in step 1.

## 1. Pick the number

Read the top entry of `RELEASES.md` for the current version and its "Previous live build".
List what changed since that release's commit (`git log --oneline <last release commit>..HEAD`).
Then apply the numbering in `RELEASES.md`:

- **x.y.Z** — fixes and interface improvements; no change to the corpus or to what the engine finds.
- **x.Y.0** — a feature or a data change users can notice (new field, class rebuild, FDA release).
- **X.0** — a big shift in what the product is.

Propose the number with a one-line reason and **wait for the owner to confirm it**.

## 2. Bump the two version fields — both, to the same number

- `pillot/rag_query.py`: `ENGINE_VERSION = "<new>"`. The trailing comment is a running log:
  prepend `<new> — <YYYY-MM-DD>: <one line>.` before the previous entry; do not delete older ones.
- `webapp/frontend/package.json`: `"version": "<new>"`.

`eval/eval_release_v1_0.py` fails if these two and the newest `RELEASES.md` heading disagree.

## 3. Write the RELEASES.md entry — at the top, before bundling

Insert under the numbering block (after the first `---`), following the existing entries:

```
## <new> — <YYYY-MM-DD>

Previous live build: <old version> (`<its commit>`). <One or two sentences: why this release.>

### For users
- **<What a user notices>**, with a concrete example question and what it now does.

### Under the hood
- <Files and mechanisms, with names in backticks.>

### Measured
- Gate (`eval/bench/runs/<run>`): <scores>.
- Static tier <n>/<n>.
```

Rules: write for the owner, plain words, examples over adjectives. **Never edit an older entry**
to describe a later build. Attribute owner decisions as "(owner, <date>)".

## 4. Update the other places that name the release

- `README.md` § Status: the `**Release**` row → `Pill-ot <major> (<new>), live`.
- `docs/SESSION_HANDOFF.md`: add a new top section `# <date> — <new> released (not yet deployed)`
  with 3–6 bullets: what is in it, what was measured, what is open. `/deploy` changes the
  heading to LIVE.
- Not `CLAUDE.md` — it holds no release numbers on purpose.

## 5. Gates — must pass before the commit

```
python deploy/build_included_v1_0.py          # keeps the "what's included" list current
python pipeline/review/build_corpus_viewer_v1_0.py --public --out webapp/frontend/public/corpus_data.json
                                              # the Search & lists panel; git-ignored, so only this
                                              # step refreshes it (8.2.0 shipped saying 88 guidances)
python eval/run_all.py --static                # must be fully green (eval_release is in it)
python eval/bench/run_bench_v1_0.py --pipelines app --set gate
python eval/bench/score_bench_v1_0.py eval/bench/runs/<the new run>
```

- Static tier: **any** failure stops the release. Fix it or report it; never skip a suite.
- Gate: a turn at 0, or a drop below ~2.5 average, is a reason to stop and show the owner.
  Record the run folder and scores in the entry's "Measured".
- These need the local `data/` folder and the `mewpdf` env — they cannot run in a cloud
  session. In a cloud session, stop after step 4 and tell the owner to run step 5 on the PC.

## 6. Commit

One commit, message `Release <new>: <short summary>`, body = the user-facing bullets in short
form plus the measured lines. Push to `main` only when the owner says so.

Then tell the owner: the number, the gate result, and "run /deploy to ship it".
