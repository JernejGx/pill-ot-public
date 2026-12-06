// corpus.js — loads the whole corpus payload client-side, once.
//
// Same generator, same shape as the private admin viewer's data (deploy/corpus_data.json,
// built by scripts/DEV/build_corpus_viewer_v1_0.py). This is a second copy in public/ so
// the public app can fetch it same-origin with no auth — the admin viewer stays behind its
// own HTTP Basic Auth at pill-ot.com/corpus, this is the public Pathways copy.
//
// Field names are short by design (see the builder script's own comment on why: 14,576
// chunks makes even a 10-character key name cost real payload).
//
// PSG record:   { k, d, b, r, f, t, dt, u, ac, ep, rc, c: [chunk, ...] }
//   k  rld[-form_code] (the scope key)   d  active ingredient   b  brand (first)
//   r  route                             f  dosage form         t  Draft / Final
//   dt date_recommended                  u  FDA PDF url          ac ATC class
//   ep FDA EPC                           rc release_class (immediate/extended/delayed/depot)
// Chunk record: { s, n, a, o, st, w, ol, rl, x }
//   s  section_type   n  study_number       a  study_approach   o  class_of_study
//   st statistical_approach   w  has_strength_waiver (0/1)   ol option_label
//   rl split_rule (corrective-layer provenance, if any)   x  chunk text
//
// Chunks are transport, not UI — per PATHWAYS_PLAN.md's "chunks are never shown" rule,
// nothing downstream should render `s`/`n`/`ol` as visible structure. They exist so the
// client can extract an excerpt and a study-approach chip; they never become a "chunk 3
// of 7" label.

// VERSIONED, and it has to be. The fetch below uses `force-cache`, which means "use the
// cached copy regardless of freshness, do not even ask the server" — it overrides any
// Cache-Control the server sends. That is deliberate for a 2.6 MB file that changes a few
// times a year, and it is also how the 2026-08-24 release broke: the corpus went to 2,450,
// Caddy was serving the new payload, and browsers holding the 2,426 entry kept using it.
// No refresh could reach it, because force-cache never revalidates and the URL never moved.
//
// The version turns a release into a new cache key, the same trick Vite plays on the
// bundles: within a release, repeat visits are instant; across one, a fresh fetch is
// guaranteed. __BUILD_VERSION__ comes from package.json at build time (vite.config.js).
const CORPUS_URL = `/corpus_data.json?v=${__BUILD_VERSION__}`

let _promise = null

function fetchCorpus(mode) {
  return fetch(CORPUS_URL, { cache: mode }).then(r => {
    if (!r.ok) throw new Error('HTTP ' + r.status)
    // Both Caddy and Vite fall back to index.html for an unknown path, so a MISSING
    // payload arrives as 200 with HTML. Without this check it would be reported as a
    // truncated download — telling the user to retry something that can never succeed.
    const ct = r.headers.get('content-type') || ''
    if (!ct.includes('json')) throw new Error('the server did not return the corpus file')
    // .json() on a truncated body throws a SyntaxError whose message is a wall of JSON.
    // Keep it short — this string is shown to the user.
    return r.json().catch(() => { throw new Error('the download was incomplete') })
  })
}

/** Fetch + parse the corpus payload once; every caller shares the same in-flight/settled
 * promise. Resolves to { psgs, n_psg, n_chunk, chars, fda_release }.
 *
 * `force-cache` is right for a 2.6 MB payload that changes a few times a year — but it
 * will happily reuse a BAD entry forever, and a truncated download is cacheable. That is
 * the shape of "works on two machines, permanently broken on the third": nothing wrong
 * with the network or the server, one poisoned cache entry on one browser profile.
 *
 * So a failure is retried ONCE with `reload`, which bypasses the cache and overwrites the
 * entry. Self-heals without the user knowing there was anything to heal. Costs a second
 * request only when the first actually failed, never on a merely slow connection.
 */
export function loadCorpus({ fresh = false } = {}) {
  if (fresh) _promise = null
  if (!_promise) {
    _promise = (fresh ? Promise.reject(new Error('forced')) : fetchCorpus('force-cache'))
      .catch(() => fetchCorpus('reload'))
      // Drop the memo on failure, or every retry replays the same rejection and the
      // Retry button is decorative. Success stays memoised — it is a 2.6 MB parse.
      .catch(err => { _promise = null; throw err })
  }
  return _promise
}
