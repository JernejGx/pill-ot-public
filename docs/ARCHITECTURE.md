# How Pill-ot is built

An overview at the depth of the animated walkthrough ([`showcase/index.html`](showcase/index.html)).
The parts marked *held back* are not in this repository; the full code is available on request.

```mermaid
flowchart LR
  subgraph Build["Building the corpus, each FDA release"]
    A[FDA PDFs] --> B[Extraction to structured text]
    B --> C[Cut at natural seams]
    C --> D[Corrective layer]
    D --> E[Labelled fields<br/>expert-reviewed]
    E --> F[(Word index<br/>two embedding indexes<br/>metadata index)]
  end
  subgraph Answer["Answering a question"]
    Q[Question] --> P[Planner]
    Q --> R[Pill-ot's reading<br/>names, classes, terms]
    P --> S[Search three ways<br/>fused into one ranking]
    R --> L[List engine<br/>metadata + full scan, no model]
    S --> SEL[An AI model keeps<br/>the passages that answer]
    SEL --> W[Cited answer]
    L --> W
  end
  F --> S
  F --> L
```

## Building the corpus (*held back*)

1. **Collect.** FDA's catalogue is read and new or revised PDFs are downloaded. A weekly check
   catches revisions.
2. **Extract.** PDFs become structured text; tables and equations are kept whole.
3. **Cut and correct.** Each guidance is cut at its natural seams (one study, one option, one
   dissolution method). The cutter is frozen; what it gets wrong is fixed by a separate
   corrective layer, so every fix is replayable and has a written reason.
4. **Label.** Every passage gets 32 fields (study type, statistical method, waivers, Q1/Q2
   sameness, device, drug class, dates). Rules set them; a subject-matter expert reviewed them.
5. **Index.** A word index and two embedding models from different providers, over the same
   passages. Labels never enter a vector: they stay outside as exact filters.

## Answering (*held back*)

- **Read the question twice, in parallel.** A planner splits it into search topics; Pill-ot's
  reading resolves products, classes and terms and passes them along.
- **Search three ways and fuse.** Each index ranks candidates per topic; the rankings are fused
  into one, and PSGs and general guidances each get a guaranteed share.
- **Choose and cite.** An AI model keeps the passages that answer the question; neighbouring
  passages of the same study come with them. The answer streams with its sources.
- **Lists are not search.** A list reads every passage of the guidances the labels select, so
  it finds every match rather than the best few.
- **Checks after writing.** A claim that a guidance "does not state" something is checked
  against the whole guidance before it is shown.

## Serving (*in this repository*)

- `webapp/backend/app.py`: FastAPI. Chats live in memory only and expire when idle; nothing is
  stored. A per-user daily limit and a daily dollar breaker protect the budget. Answers stream
  as server-sent events with heartbeats, so a slow first token never looks like a dead
  connection.
- `webapp/backend/engine.py`: the contract between server and engine (event types, session
  state), with a stand-in engine.
- `pillot/llm_provider.py`: one interface over OpenAI and Anthropic models; the user picks an
  answering option, the server offers only options whose key is installed.
- `webapp/frontend/`: React. Two citation panels, list tables, Research mode, document upload,
  a phone layout. The bundle carries its own version, so a stale cached copy can recognise
  itself against the server's.

## Pill-ot Stats (*in this repository*)

`pillot/be_calc/` implements the statistical methods FDA and EMA guidances recommend, each
with a report a reviewer can redo by hand. `eval/eval_be_calc_v1_0.py` checks every method
against published reference data and independent implementations; `eval/eval_stats_app_v1_0.py`
checks the app, its access control and its reports.

## Testing

| Layer | What it checks | In this repository |
|---|---|---|
| Static checks | 688 checks in 39 suites, run on every change, no AI involved | the runner and the Stats, streaming and release suites |
| Benchmark | 237 questions with expert answer keys, scored by an AI judge that was calibrated against expert scores | held back |
| Release gate | 31 of those questions, run before every deploy | held back |
| Regression | 40 conversations from real users, read by a person | held back |

## Releases and deployment

Every release gets its entry in `RELEASES.md` before it is bundled; the version numbers in the
engine and the app must match it, and a check fails otherwise. A deploy is one bundle unpacked
on the server, the previous build kept for rollback (`deploy/`, `.claude/skills/deploy/`).
A commit hook blocks secrets, a release without its record, and a change that breaks the
static checks (`.claude/hooks/pre_commit_check.py`).
