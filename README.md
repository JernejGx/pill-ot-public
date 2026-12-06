# Pill-ot

**AI assistance for generic drug development, grounded in FDA guidance. The expert stays in the lead.**

**[pill-ot.com](https://pill-ot.com)** (live, open access) · **[How it works](https://pill-ot.com/showcase/index.html)** (animated walkthrough, 5 minutes)

Pill-ot Knows answers regulatory questions from **2,465 FDA product-specific guidances (PSGs)**
and **407 general guidances** (292 FDA, 115 ICH), and nothing else. Every statement cites the
guidance it came from. Lists are built from labelled metadata, not by a model. Quotes from a
user's own document are checked word for word. Pill-ot Stats runs the bioequivalence
statistics the guidances call for and writes a report a reviewer can redo by hand.

> **This is the public build.** It shows how Pill-ot is engineered: the web apps, the server,
> Pill-ot Stats with its tests, the deployment and the development workflow. What makes the
> answers right is held back: the corpus and its expert-reviewed labels, the extraction and
> correction pipeline, the search and reading engine, the prompts and the answer benchmark.
> The server runs here with a stand-in engine. **The full code is available on request.**

---

## What it does

**Answers.** A question is read twice in parallel: a planner splits it into search topics, and
Pill-ot's own reading resolves drug names, brands, drug classes and terms. The answer cites
every statement, PSGs as [1], [2] and general guidances as [a], [b], each linked to FDA's PDF.

**Lists across the corpus.** "Which inhalation PSGs mention a charcoal block study?" returns the
count, ten names in the text, the full list as a table and how many guidances mention it. Drug
classes and study types are labelled fields, so a list is complete and the same every time.

**Research mode.** A long question with several points is researched point by point, each
answered from its own sources.

**Document check.** Attach a protocol or SOP (PDF or Word). Pill-ot works through the
guidance's recommendations one by one and sets the document's words beside the guidance's.
Every quote it shows is verified against the document; a changed number or lot code fails.

**What changed.** How a PSG changed between versions, section by section, cited to both.

**Pill-ot Stats** (in this repository): average BE, reference-scaled ABE, population BE, f2
and bootstrap f2, Langmuir binding, size-distribution profiles (EMD, then PBE), IVRT
(USP <1724>) and power. Each result comes with a report: method, references, data,
formulas, intermediate values and result. No language model is involved.

## Human in the lead

- **Every fact is traceable** to a cited guidance, in two separate panels.
- **Absence is stated as a fact, never guessed.** "The PSG does not address X" is checked
  against the guidance before it is said.
- **The document check gives no verdict.** It sets the two texts side by side and leaves the
  judgement to the user.
- **The corpus was reviewed by a subject-matter expert**, and every correction is recorded
  with its reason.

## How it is built

An overview at the depth of the walkthrough: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
The walkthrough itself is in [`docs/showcase/`](docs/showcase/index.html) (open `index.html`
in a browser).

## What is in this repository

```
webapp/frontend/   Pill-ot Knows: React (Vite) app — chat, two citation panels, list tables,
                   document upload, Research mode, phone layout
webapp/backend/    FastAPI server: sessions, daily limits and a cost breaker, server-sent
                   events with heartbeats; engine.py is the interface to the (held back) engine
webapp/stats/      Pill-ot Stats: FastAPI + React, behind an access check
pillot/be_calc/    the Stats methods and their reports
pillot/llm_provider.py   one interface over OpenAI and Anthropic models, with cost tracking
eval/              the Stats test suites against published reference data, the streaming
                   liveness test, the release check and the runner
deploy/            systemd services, Caddy (HTTPS behind Cloudflare), bundle and setup scripts
.claude/           the AI-assisted workflow: a commit hook (secrets, release record, tests)
                   and the release and deploy procedures
docs/              architecture overview and the animated walkthrough
```

## Running it

```bash
conda env create -f environment.yml
conda activate mewpdf
python eval/run_all.py --static                      # the tests in this repository
python -m uvicorn app:app --port 8000 --app-dir webapp/backend
npm install --prefix webapp/frontend && npm run --prefix webapp/frontend dev
python -m uvicorn app:app --port 8792 --app-dir webapp/stats/backend   # Pill-ot Stats
```

The Knows app runs with the stand-in engine: every question gets one short message saying so.
Pill-ot Stats runs in full.

## How it was built

Pill-ot is designed and built by one person: a pharmaceutical scientist with 19 years in generic
drug development, in vitro bioequivalence and laboratory informatics. The code is written with
[Claude Code](https://claude.com/claude-code); the domain model, the data model, the review of
every label and the evaluation are the author's. Idea December 2024, work from February 2026,
first live July 2026, more than 50 releases since September 2026 ([`RELEASES.md`](RELEASES.md)).

Three habits run through the work:

- **Measure before changing.** Every design choice was measured on a benchmark before it was
  adopted or dropped, including the ones that looked right.
- **Write the test before the fix**, so "improved" is a number.
- **Fix on sight, everywhere.** A defect found in one guidance is searched for across the whole
  corpus and fixed in every instance.

## Licence

[PolyForm Noncommercial 1.0.0](LICENSE.md): free for any noncommercial use; commercial use by
agreement. FDA guidance text is a US government work and is not covered.

## Not affiliated with the FDA

Pill-ot is an independent tool. Answers may contain errors; always verify against the official
source. Not legal or regulatory advice.
