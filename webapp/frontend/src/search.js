// search.js — corpus search, ported from the corpus-viewer prototype
// (`deploy/corpus_index.html`), where this behaviour was built, used by the SME and
// revised. The decisions below are measured or tested, not stylistic — read the comments
// before "simplifying" any of them.
//
// ONE BOX, NO MODES. The prototype had a metadata/full-text toggle. Scanning all 14,576
// passages (11.7 MB) was measured at 14–23 ms — well under a frame — so the toggle never
// had a cost justification; all it did was make the user classify their own query before
// asking it. Every query now matches names and body text in the same pass, ranked so a
// query's own product can never be buried under documents that merely mention it.
//
// Runs entirely in the browser against the payload `corpus.js` already loaded: free,
// exact, and incapable of hallucinating a match.
//
// THIS IS A FILTER, NOT A SEARCH ENGINE. Substring matching over a fixed set of fields
// plus the body text: no stemming, no synonyms, no relevance scoring. Its output is a SET
// you then act on — select it, put it in a list, scope a question to it. The chat is what
// answers questions. So the improvements that matter are filter improvements — say which
// field matched, let the user name the field, let them pin an exact phrase — not a second
// retrieval engine competing with the one in chat.
//
// WHY THE TIERS CHANGED (tester report, 2026-08-27). Searching "aggregation" put Cilostazol,
// Clopidogrel and Dipyridamole on top, each labelled "matched on the product name" — but
// none of those names contains the word. They matched their ATC class, "Platelet aggregation
// inhibitors excl. heparin", and the old rank collapsed EVERY metadata match into one tier,
// so 10 class matches buried all 41 documents whose text actually discusses aggregates.
// Two separate faults: the tier was too coarse, and the label named the wrong field.

// Salt and hydrate words distinguish a product but not the molecule anyone types.
// Stripping them lets "amlodipine" reach "Amlodipine Besylate" with no synonym table.
const SALTS = new RegExp('\\b(' + [
  'hcl', 'hbr', 'hydrochloride', 'hydrobromide', 'sodium', 'potassium', 'calcium', 'magnesium',
  'sulfate', 'sulphate', 'acetate', 'tartrate', 'bitartrate', 'maleate', 'mesylate', 'besylate',
  'citrate', 'phosphate', 'succinate', 'fumarate', 'bromide', 'chloride', 'nitrate', 'base',
  'monohydrate', 'dihydrate', 'anhydrous', 'micronized', 'micronised',
].join('|') + ')\\b', 'g')

const bare = x => (x || '').toLowerCase().replace(SALTS, ' ')
  .replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim()

/** The fields a query can match, most identifying first. A row can match several. */
export const KIND_LABEL = {
  drug:  'the product name',
  brand: 'the brand name',
  rld:   'the RLD number',
  route: 'the route',
  form:  'the dosage form',
  class: 'the drug class',
  text:  'the guidance text',
}

// Tier order per preset — earlier is ranked higher. Identity (drug/brand/RLD) leads in all
// of them: someone who types a drug name means that drug, and no ordering should bury it.
// What moves is everything below identity.
//
// `class` is LAST in the default because ATC and EPC are third-party classification
// vocabularies, not FDA's words — a word appearing there is much weaker evidence than the
// same word appearing in the guidance itself. Route and form stay above text because they
// are the corpus's own facets: someone typing "ophthalmic" wants the ophthalmic products,
// not every passage that says the word.
//
// No single order is right for every query — "corticosteroid" is the mirror case, where the
// class matches are the good ones. That is what the presets and the match-kind chips are
// for: a wrong default becomes recoverable instead of invisible.
export const PRESETS = {
  rel:    ['drug', 'brand', 'rld', 'route', 'form', 'text', 'class'],
  ptext:  ['drug', 'brand', 'rld', 'text', 'route', 'form', 'class'],
  pclass: ['drug', 'brand', 'rld', 'class', 'route', 'form', 'text'],
}

/** The text behind one field. `text` is not here — it lives in the chunks and is scanned
 *  separately so we can collect fragments while we go. */
function fieldText(p, kind) {
  switch (kind) {
    case 'drug':  return p.d || ''
    case 'brand': return p.b || ''
    case 'rld':   return p.k || ''
    case 'route': return p.r || ''
    case 'form':  return p.f || ''
    case 'class': return ((p.ac || '') + ' ' + (p.ep || ''))
    default:      return ''
  }
}

const META_KINDS = ['drug', 'brand', 'rld', 'route', 'form', 'class']

/** Does this field hold the query? Punctuation- and salt-insensitive, like the rest. */
function fieldHas(p, kind, q) {
  const hay = fieldText(p, kind).toLowerCase()
  if (!hay) return false
  if (hay.includes(q)) return true
  const bq = bare(q)
  return bq.length >= 3 && bare(hay).includes(bq)
}

/** Rank from the kinds a row matched: its best tier, refined by how precisely a name
 *  match names the product (so "budesonide" never sits under a combination product). */
function rankFrom(p, q, kinds, order) {
  let best = order.length * 4
  for (const k of kinds) {
    const tier = order.indexOf(k)
    if (tier < 0) continue
    const refine = (k === 'drug' || k === 'brand') ? Math.min(nameRank(p, q), 2) : 0
    best = Math.min(best, tier * 4 + refine)
  }
  return best
}

/** Name/metadata match: the drug, brand, RLD key, ATC class, EPC, form and route. */
function metaMatch(p, q) {
  if (!q) return true
  const hay = (p.d + ' ' + p.b + ' ' + p.k + ' ' + p.ac + ' ' + p.ep + ' ' + p.f + ' ' + p.r).toLowerCase()
  if (hay.includes(q)) return true
  const bq = bare(q)
  return bq.length >= 3 && bare(hay).includes(bq)
}

/** How precisely the query names THIS product — 0 is best. Added over the prototype,
 * which ranked all name matches equally and so answered "budesonide" with
 * "Budesonide; Formoterol Fumarate" first: alphabetical among equals put a combination
 * product above the single-ingredient product the user actually typed. Someone searching
 * a drug name means that drug; combinations containing it come after. */
function nameRank(p, q) {
  const bq = bare(q)
  if (!bq) return 3
  const drug = bare(p.d), brand = bare(p.b)
  if (drug === bq || brand === bq) return 0                    // exactly this product
  if (drug.startsWith(bq) || brand.startsWith(bq)) return 1    // "budesonide" -> "budesonide inhalation"
  return 2                                                     // named, but as one ingredient among several
}

// Bounded edit distance — bails as soon as the row minimum exceeds the budget, so the
// corpus-wide sweep stays cheap. It only ever runs when a query matched nothing at all.
function editDist(a, b, max) {
  if (Math.abs(a.length - b.length) > max) return max + 1
  let prev = Array.from({ length: b.length + 1 }, (_, i) => i)
  for (let i = 1; i <= a.length; i++) {
    const cur = [i]
    let best = i
    for (let j = 1; j <= b.length; j++) {
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1,
                        prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1))
      if (cur[j] < best) best = cur[j]
    }
    if (best > max) return max + 1
    prev = cur
  }
  return prev[b.length]
}

/** Nearest drug or brand name, for the "did you mean" rescue. NAMES ONLY, deliberately:
 * fuzzy matching across 11.7 MB of body text would be slow and meaningless — "shear"
 * misspelled inside FDA prose is not a thing that happens, but "budesonode" is. */
function nearestName(psgs, q) {
  const qq = bare(q)
  if (qq.length < 4 || qq.includes(' ')) return null
  const budget = qq.length <= 6 ? 1 : 2
  let best = null, bestD = budget + 1
  for (const p of psgs) {
    for (const cand of [p.d, p.b]) {
      if (!cand) continue
      for (const w of bare(cand).split(' ')) {
        if (w.length < 4 || Math.abs(w.length - qq.length) > budget) continue
        const d = editDist(qq, w, budget)
        if (d < bestD) { bestD = d; best = { word: w, doc: p.d || p.k } }
      }
    }
  }
  return best
}

// ---------------------------------------------------------------------------
// FILTER OPERATORS
//
// Additive by design: a query with no operator in it takes exactly the path it took
// before, so the behaviour that was built and tested against the SME is untouched. Only a
// query that actually uses an operator goes down the structured path.
//
//   "exact phrase"   punctuation and spacing preserved — the one thing bare() destroys,
//                    which is why searching "(sec)" silently became "sec"
//   route:ophthalmic restrict to one field
//   class:corticoster  ATC + EPC
//   -term            exclude
//
const FIELD_ALIAS = {
  drug: 'drug', ingredient: 'drug', name: 'drug', api: 'drug',
  brand: 'brand', proprietary: 'brand',
  rld: 'rld', nda: 'rld',
  route: 'route',
  form: 'form', dosage: 'form', dosageform: 'form',
  class: 'class', atc: 'class', epc: 'class',
  text: 'text', body: 'text', guidance: 'text',
}

/** Split a raw query into operators plus leftover free words.
 *  Returns { ops, terms, phrases, fields, negs } — `ops` false means "nothing special
 *  here, use the original path". */
export function parseQuery(raw) {
  const out = { ops: false, terms: [], phrases: [], fields: [], negs: [] }
  const re = /(-?)(?:([a-zA-Z]+):)?(?:"([^"]*)"|(\S+))/g
  let m
  while ((m = re.exec(raw || '')) !== null) {
    const neg = m[1] === '-'
    const rawField = (m[2] || '').toLowerCase()
    const field = FIELD_ALIAS[rawField]
    const quoted = m[3] !== undefined
    const value = (quoted ? m[3] : m[4] || '').trim()
    if (!value) continue
    // An unknown prefix is not an operator — "ratio:1" is a thing FDA writes, and
    // swallowing it as a field would silently return nothing.
    if (rawField && !field) { out.terms.push((rawField + ':' + value).toLowerCase()); continue }
    if (neg) { out.ops = true; out.negs.push({ field: field || null, value: value.toLowerCase(), quoted }); continue }
    if (field) { out.ops = true; out.fields.push({ field, value: value.toLowerCase(), quoted }); continue }
    if (quoted) { out.ops = true; out.phrases.push(value.toLowerCase()); continue }
    out.terms.push(value.toLowerCase())
  }
  return out
}

/** Literal presence of `v` — quoted values keep their punctuation and spacing, which is
 *  the entire point of quoting them. */
function holds(p, field, v, quoted) {
  if (field === 'text') return p.c.some(c => (c.x || '').toLowerCase().includes(v))
  if (field) {
    const hay = fieldText(p, field).toLowerCase()
    if (quoted) return hay.includes(v)
    return fieldHas(p, field, v)
  }
  // no field: anywhere at all
  if (META_KINDS.some(k => fieldText(p, k).toLowerCase().includes(v))) return true
  return p.c.some(c => (c.x || '').toLowerCase().includes(v))
}

/** The structured path: every positive constraint must hold, no negative one may. */
function buildWithOps(psgs, parsed, order) {
  const rows = []
  for (const p of psgs) {
    if (parsed.fields.some(f => !holds(p, f.field, f.value, f.quoted))) continue
    if (parsed.phrases.some(v => !holds(p, null, v, true))) continue
    if (parsed.terms.some(v => !holds(p, null, v, false))) continue
    if (parsed.negs.some(n => holds(p, n.field, n.value, n.quoted))) continue

    // What did it match on? Used for the label and the chips, so it has to be the truth
    // rather than a guess.
    const probe = [...parsed.fields.map(f => f.value), ...parsed.phrases, ...parsed.terms]
    const kinds = new Set(parsed.fields.map(f => f.field))
    for (const v of probe) {
      for (const k of META_KINDS) if (fieldHas(p, k, v)) kinds.add(k)
    }
    // Fragments come from the first value that appears in the body.
    let hits = null
    for (const v of probe) {
      const h = textHits(p, v, [v], 'phrase')
      if (h.length) { hits = h; kinds.add('text'); break }
    }
    const kindArr = [...kinds]
    rows.push({ psg: p, hits, named: kindArr.some(k => k !== 'text'), kinds: kindArr,
                rank: rankFrom(p, probe[0] || '', kindArr, order) })
  }
  return rows
}

// mode 'phrase' = the query as typed; mode 'all' = every word somewhere in the same passage.
// EVERY matching passage is collected, not a capped sample: the count is reported to the
// user as the guardrail, and the number of matching passages is also the relevance
// tiebreak — capping it per document made "budesonide" rank a combination product above
// Budesonide itself, and undercounted the total (154 vs the true 169).
function textHits(p, q, terms, mode) {
  const out = []
  for (let i = 0; i < p.c.length; i++) {
    const t = p.c[i].x, lc = t.toLowerCase()
    const frags = []
    let hits = 0
    if (mode === 'phrase') {
      // Count EVERY occurrence but keep only the first few fragments. The public payload
      // ships one text blob per document instead of separate chunks, so "number of
      // matching chunks" is always 1 — the occurrence count is what the passage total and
      // the relevance tiebreak actually need.
      let at = lc.indexOf(q)
      while (at >= 0) {
        if (frags.length < 3) {
          frags.push([Math.max(0, at - 90), at, at + q.length, Math.min(t.length, at + q.length + 120)])
        }
        hits += 1
        at = lc.indexOf(q, at + q.length)
      }
    } else {
      if (!terms.every(w => lc.includes(w))) continue
      for (const w of terms) {
        const at = lc.indexOf(w)
        if (at < 0) continue
        frags.push([Math.max(0, at - 70), at, at + w.length, Math.min(t.length, at + w.length + 95)])
        if (frags.length >= 3) break
      }
    }
    if (frags.length) out.push({ i, ch: p.c[i], frags, n: hits || frags.length })
  }
  return out
}

const az = (a, b) => (a.psg.d || a.psg.k).localeCompare(b.psg.d || b.psg.k)

// date_recommended is "YYYY/MM/DD" or empty. An undated guidance sorts LAST in both
// directions rather than pretending to be the oldest document in the corpus.
const byDate = dir => (a, b) => {
  const x = a.psg.dt || '', y = b.psg.dt || ''
  if (!x !== !y) return x ? -1 : 1
  return x === y ? az(a, b) : (dir === 'new' ? (x < y ? 1 : -1) : (x < y ? -1 : 1))
}

/** Relevance is only meaningful with a query; with an empty box it resolves to A–Z (and
 * the control says so, rather than offering an option that appears to do nothing). */
export function sortRows(rows, mode, hasQuery) {
  const m = mode === 'rel' && !hasQuery ? 'az' : mode
  if (m === 'az') return rows.sort(az)
  if (m === 'new' || m === 'old') return rows.sort(byDate(m))
  const occ = r => (r.hits ? r.hits.reduce((a, h) => a + (h.n || 1), 0) : 0)
  return rows.sort((a, b) => a.rank - b.rank || occ(b) - occ(a) || az(a, b))
}

/** Search the whole corpus. Returns { rows, note, nDocs, nPassages }.
 * Each row: { psg, hits: [...]|null, named: bool }.
 * An EMPTY query is not an empty result: it lists the whole corpus, because the panel's
 * resting state should show what is in there rather than an invitation to guess. */
export function searchCorpus(psgs, rawQuery, sort = 'az', preset = 'rel') {
  const q = (rawQuery || '').trim().toLowerCase()
  const order = PRESETS[preset] || PRESETS.rel
  if (!q) {
    const rows = psgs.map(p => ({ psg: p, hits: null, named: false, kinds: [], rank: 0 }))
    sortRows(rows, sort, false)
    return { rows, note: '', nDocs: rows.length, nPassages: 0, browsing: true, kindCounts: {} }
  }

  // Operators take the structured path; everything else keeps the original one.
  const parsed = parseQuery(rawQuery)
  if (parsed.ops) {
    const rows = buildWithOps(psgs, parsed, order)
    sortRows(rows, sort, true)
    const nPassages = rows.reduce(
      (n, r) => n + (r.hits ? r.hits.reduce((a, h) => a + (h.n || 1), 0) : 0), 0)
    return { rows, note: '', nDocs: rows.length, nPassages, browsing: false,
             kindCounts: countKinds(rows) }
  }

  const terms = q.split(/\s+/).filter(Boolean)
  const build = (query, queryTerms, mode) => {
    const rows = []
    for (const p of psgs) {
      // WHICH fields matched, not merely whether one did. The old code kept a single
      // `named` boolean and then told the user it was the product name.
      const kinds = META_KINDS.filter(k => fieldHas(p, k, query))
      const hits = query.length >= 3 ? textHits(p, query, queryTerms, mode) : []
      if (hits.length) kinds.push('text')
      if (kinds.length) {
        rows.push({ psg: p, hits: hits.length ? hits : null, named: kinds.some(k => k !== 'text'),
                    kinds, rank: rankFrom(p, query, kinds, order) })
      }
    }
    return rows
  }

  let rows = build(q, terms, 'phrase')
  let note = ''
  // Widen ONLY when the phrase found nothing. In this corpus the multi-word queries that
  // matter ("charcoal block", "in vitro release") are terms of art — diluting them into a
  // word bag while they are still matching would be wrong.
  if (!rows.length && terms.length > 1) {
    rows = build(q, terms, 'all')
    if (rows.length) note = `No guidance contains the exact phrase “${rawQuery.trim()}” — showing those where all of these words appear.`
  }
  if (!rows.length) {
    const near = nearestName(psgs, q)
    if (near) {
      rows = build(near.word, [near.word], 'phrase')
      if (rows.length) note = `Nothing matches “${rawQuery.trim()}” — showing results for “${near.word}” instead.`
    }
  }

  // Default 'rel': how precisely the query names the product (so searching a drug never
  // buries that drug under combinations containing it, or under documents that merely
  // cite it), then most matching passages, then alphabetical.
  sortRows(rows, sort, true)

  const nPassages = rows.reduce(
    (n, r) => n + (r.hits ? r.hits.reduce((a, h) => a + (h.n || 1), 0) : 0), 0)
  return { rows, note, nDocs: rows.length, nPassages, browsing: false,
           kindCounts: countKinds(rows) }
}

/** How many results matched on each field. The counts overlap on purpose — one document
 *  can match a drug class AND carry the word in its text, and pretending otherwise would
 *  mean picking one to hide. */
function countKinds(rows) {
  const c = {}
  for (const r of rows) for (const k of r.kinds || []) c[k] = (c[k] || 0) + 1
  return c
}

/** Split a fragment into { before, match, after } for highlighting, from the [s,ms,me,e]
 * offsets textHits produced. The excerpt is what the user reads and judges — and, when
 * they add the document, what travels with it as provenance. */
// The guidance text keeps its Markdown emphasis (**bold**, _italic_); an excerpt showed it as
// "**ICH Q1 STABILITY STUDIES**" (8.2.1, owner's phone pass, 2026-11-04). Shown, never stored
// differently: an underscore inside a word ("C_max") stays.
// A table read as one line (8.16.1, owner's screenshot, M4E(R2) and M12, 2026-11-27): FDA's tables
// carry "<br>" in their cells (723 general-guidance and 195 PSG passages) and "|" between cells,
// and the excerpt showed "|CL/kg<br>|Cmax<br>|AUC". A cell break is a space, a cell border " · ",
// a "|---|" rule nothing. Offsets are not touched: only the shown text changes.
const cells = t => t.replace(/<br\s*\/?>/gi, ' ').replace(/^b?r\s*\/?>/i, ' ').replace(/<br?$/i, ' ')
  .replace(/\|?(?:\s*:?-{3,}:?\s*\|)+/g, '|')
  .replace(/\s*\|[\s|]*/g, ' · ')
// ...and a heading's "## " ("## Draft Guidance on Warfarin Sodium ## May 2026", same review)
const plain = t => cells(t).replace(/(^|\s)#{1,6}\s+/g, '$1').replace(/\*\*|__/g, '').replace(/(?<![A-Za-z0-9])_|_(?![A-Za-z0-9])/g, '')

export function fragParts(text, frag) {
  const [s, ms, me, e] = frag
  return {
    before: (s > 0 ? '…' : '') + plain(text.slice(s, ms)).replace(/\s+/g, ' '),
    match: text.slice(ms, me),
    after: plain(text.slice(me, e)).replace(/\s+/g, ' ') + (e < text.length ? '…' : ''),
  }
}

/** The excerpt as a plain string — stored as the member's provenance when a hit is added. */
export function fragText(text, frag) {
  const p = fragParts(text, frag)
  return (p.before + p.match + p.after).trim()
}
