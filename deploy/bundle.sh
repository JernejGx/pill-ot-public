#!/usr/bin/env bash
# Build the deploy bundle (code + prebuilt ChromaDB + built frontend) for scp to the
# server. Run from the repo root:  bash deploy/bundle.sh
set -euo pipefail
cd "$(dirname "$0")/.."

OUT=deploy/pillot_deploy.tgz

# WHICH BUILD IS LIVE — stamped here because nothing else could answer it.
#
# /config reports ENGINE_VERSION, which moves only on a release bump, so between bumps it
# cannot tell one build from another: on 2026-09-09 it said 6.3.0 for a server running
# 0abc51d and for a working tree three commits ahead. Answering the question meant ssh,
# md5sum, and a script to match the hash against every commit — and even that was nearly
# defeated by CRLF, since git stores LF and the tarball ships CRLF.
#
# The stamp is written at bundle time, so it describes the code in THIS archive and cannot
# drift from it. `dirty` is recorded rather than refused: shipping an uncommitted build is
# sometimes right, but not knowing you did is never right.
STAMP=webapp/backend/_build.json
COMMIT=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo unknown)
# Dirty means uncommitted changes IN WHAT SHIPS. The whole-repo check called 7.0.0 dirty
# over slide-deck drafts in docs/, which never leave this machine.
SHIPPED="pillot data/index data/general_guidances data/sources webapp/backend webapp/frontend/src webapp/frontend/package.json webapp/stats/backend webapp/stats/frontend/src webapp/stats/frontend/package.json eval/calc/samples deploy"
DIRTY=$(test -z "$(git status --porcelain -- $SHIPPED 2>/dev/null)" && echo false || echo true)
BUILT=$(date -u +%Y-%m-%dT%H:%M:%SZ)
printf '{"commit":"%s","branch":"%s","dirty":%s,"built":"%s"}\n' \
  "$COMMIT" "$BRANCH" "$DIRTY" "$BUILT" > "$STAMP"
echo "Stamp: $COMMIT ($BRANCH)$([ "$DIRTY" = true ] && echo ' — DIRTY TREE') built $BUILT"

echo "Bundling -> $OUT"
# --exclude: the archive is written INTO deploy/, which is itself archived below. Without
# this, tar reads the file it is writing and aborts with "file changed as we read it".
#
# Ship the WHOLE pillot/ package, never the engine file alone. This listed one file, and the
# 6.3 deploy therefore shipped an engine whose `from vocabulary import Vocabulary` had
# nothing to import. Because that import is lazy — inside a function — the app started
# cleanly and answered /config, so the deploy looked healthy while every /chat died with
# ModuleNotFoundError. Naming the directory means the next module added is shipped without
# anyone having to remember this file exists.
# `data/general_guidances` is named as a DIRECTORY for the same reason `pillot` is —
# the cited-guidance map reads two files from it today and will read more, and a
# list of filenames is a bug with a delay. The raw FDA index cache is excluded:
# 3.2 MB that only the catalogue builder reads, never the server.
# Pill-ot 8 (setup A search, 2026-10-17) reads three more things: the PSG search pieces,
# the two vector stores (OpenAI and Voyage, about 100 MB each; their per-batch shards are
# build leftovers) and the general-guidance chunks — data/general_guidances/corpus without
# the downloaded PDFs and extracted text (only the chunker reads those).
# `data/sources` (Orange Book facts, upcoming PSGs; read by pillot/sources.py) ships without
# raw/ and measure/: the raw FDA downloads and step-0 measurements are local working files.
# Pill-ot Stats (2026-11-07): its service (webapp/stats/backend), its built page
# (webapp/stats/frontend/dist) and the published example datasets it offers
# (eval/calc/samples). The method library and its sheets ship inside pillot/.
tar --exclude="pillot_deploy.tgz" --exclude="__pycache__" \
    --exclude="_fda_guidance_index.json" \
    --exclude="data/sources/raw" --exclude="data/sources/measure" \
    --exclude="data/general_guidances/corpus/files" --exclude="data/general_guidances/corpus/text" \
    --exclude="data/general_guidances/cache" --exclude="shards" -czf "$OUT" \
  pillot \
  data/chroma_v6_3 \
  data/index \
  data/general_guidances \
  data/sources \
  data/pieces_v1/pieces.jsonl \
  data/emb_cmp/openai/ids.json data/emb_cmp/openai/vecs.npy \
  data/emb_cmp/voyage/ids.json data/emb_cmp/voyage/vecs.npy \
  data/chunks_v3_6_clean/chunks.jsonl \
  webapp/backend/app.py \
  webapp/backend/engine.py \
  webapp/backend/_build.json \
  webapp/backend/requirements.txt \
  webapp/frontend/dist \
  webapp/stats/backend/app.py \
  webapp/stats/backend/access.py \
  webapp/stats/frontend/dist \
  eval/calc/samples \
  deploy
echo "Done: $(du -h "$OUT" | cut -f1)  $OUT"
echo "Next: scp $OUT root@SERVER_IP:/root/"
