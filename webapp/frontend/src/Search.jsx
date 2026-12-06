// Search.jsx — the top half of the rail. Search is a TASK: begin, scan, add a few, done.
//
// Two rules from PATHWAYS_PLAN.md that shape what a result looks like:
//
//  * ALWAYS SEARCHES THE WHOLE CORPUS, never the active list. Narrowing inside a list is
//    a chat question; a search box with two meanings is a hidden mode.
//  * RESULTS ARE EXCERPTS, NOT CHUNKS. The matching passage is shown with the term
//    highlighted — never the chunk it came from, never a chunk index or count. Our
//    segmentation is our artifact, not FDA's.
//
// SELECTION FOLLOWS THE QUERY, NOT THE PAGE. PAGE is how much we render at once — an
// implementation detail of the list, and no business bounding what "select all" means.
// A user who searched "ophthalmic" and sees 110 asked for 110; offering to select 50 of
// them makes our render budget look like their result set.
//
// THE COUNT IS THE GUARDRAIL, not the character minimum. "sh" and "shear" are both short;
// one returns thousands of hits and one returns dozens. Showing the number as the user
// types makes the dead end visible before it is committed to.

import { useDeferredValue, useEffect, useMemo, useState } from 'react'
import { searchCorpus, fragParts, fragText, KIND_LABEL } from './search.js'
import { ListPicker } from './Lists.jsx'

// Browsing the whole corpus wants a bigger bite than reading search results does.
const PAGE = 50

// The three 'rel' entries are the same sort with a different TIER ORDER underneath — see
// PRESETS in search.js. They are here rather than in a settings panel because reordering
// six abstract tiers by hand is a lot of interface for a preference, and the chips below
// already let you jump straight to the kind of match you wanted.
const SORTS = [
  { k: 'az',  label: 'A–Z' },
  { k: 'new', label: 'Newest first' },
  { k: 'old', label: 'Oldest first' },
  { k: 'rel', label: 'Best match' },
  { k: 'rel_text',  label: 'Best match · text first' },
  { k: 'rel_class', label: 'Best match · class first' },
]
const PRESET_OF = { rel: 'rel', rel_text: 'ptext', rel_class: 'pclass' }
const CHIP_ORDER = ['drug', 'brand', 'rld', 'route', 'form', 'class', 'text']

export default function Search({ psgs, lists, listsHolding, height, collapsed, onToggleZone,
                                picked, togglePick, pickMany, clearPicked, onAddMany,
                                onAdd, onRemove, onCreate, corpusError, onRetryCorpus }) {
  const [q, setQ] = useState('')
  const [sort, setSort] = useState(() => localStorage.getItem('pillot_sort') || 'az')
  const [shown, setShown] = useState(PAGE)
  const [pickerFor, setPickerFor] = useState(null)   // "psgKey|hitIdx|fragIdx"
  const [kindFilter, setKindFilter] = useState(null)  // show only rows matching this field
  // PSGs and general guidances are searched together; this narrows what is SHOWN (and what
  // "select all" takes), so one list can hold either kind or both (owner, 2026-10-17).
  const [docType, setDocType] = useState('all')       // all | psg | gen
  // The scan is fast (14–23 ms over the whole corpus) but React still has to render the
  // result; deferring keeps the keystroke itself instant on a slower machine.
  const dq = useDeferredValue(q)

  const result = useMemo(() => {
    if (!psgs?.length) return { rows: [], note: '', nDocs: 0, nPassages: 0, browsing: true }
    return searchCorpus(psgs, dq, sort.startsWith('rel') ? 'rel' : sort, PRESET_OF[sort] || 'rel')
  }, [psgs, dq, sort])

  // A filter on a filter. Dropped as soon as the query changes — keeping it would silently
  // narrow the next search to a field the user picked for the previous one.
  const typed = useMemo(() => ({
    all: result.rows,
    psg: result.rows.filter(r => !r.psg.g),
    gen: result.rows.filter(r => r.psg.g),
  }), [result])
  const rows = useMemo(() => {
    const base = typed[docType] || result.rows
    return kindFilter ? base.filter(r => (r.kinds || []).includes(kindFilter)) : base
  }, [typed, docType, result, kindFilter])
  useEffect(() => { setKindFilter(null) }, [dq])

  useEffect(() => { try { localStorage.setItem('pillot_sort', sort) } catch {} }, [sort])
  // Typing switches to relevance on its own: sorting a search alphabetically buries the
  // thing you searched for. An explicit choice afterwards still wins.
  const [autoRel, setAutoRel] = useState(false)
  useEffect(() => {
    if (dq.trim() && sort === 'az' && !autoRel) { setAutoRel(true); setSort('rel') }
    if (!dq.trim() && autoRel) { setAutoRel(false); setSort('az') }
  }, [dq, sort, autoRel])

  function reset(v) { setQ(v); setShown(PAGE); setPickerFor(null); setKindFilter(null) }

  return (
    <div className={`rail-zone search ${collapsed ? 'is-collapsed' : ''} ${pickerFor === '__bulk__' ? 'picking' : ''}`}
      style={collapsed || !height ? undefined : { flex: `0 0 ${height}px` }}>
      <div className="zone-head">
        {/* The title IS the control: tap it to give this half's space to the other one.
            On a phone the drag splitter is hidden, so without this the ratio is fixed. */}
        <button className="zone-title" onClick={onToggleZone} aria-expanded={!collapsed}>
          <span className="zone-caret">{collapsed ? '▸' : '▾'}</span> Search
        </button>
        {q && !collapsed && <button className="zone-action" onClick={() => reset('')}>clear</button>}
      </div>

      {collapsed ? null : <>
      <div className="search-box">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="11" cy="11" r="7" /><path d="M20 20l-4.4-4.4" />
        </svg>
        {/* Counted from the payload this box actually searches, never typed. The literal
            said 2,426 for a month after the corpus reached 2,450, sitting inches from a
            footer that read the real number from /config. psgs is the loaded corpus, so
            the placeholder cannot claim a scope the search does not have. */}
        <input value={q} onChange={e => reset(e.target.value)}
          placeholder={psgs?.length
            ? `Search ${psgs.length.toLocaleString()} PSGs and general guidances…`
            : 'Search the guidances…'}
          aria-label="Search the corpus" />
      </div>

      {/* Three distinct states, because "still coming" and "never coming" used to look
          the same. Chat is unaffected either way — say so, so the failure reads as a
          missing panel rather than a broken product. */}
      {!psgs?.length && !corpusError && (
        <p className="rail-empty small">Loading the corpus… (3.6 MB, first visit only)</p>
      )}
      {!psgs?.length && corpusError && (
        <p className="rail-empty small">
          Search and lists couldn’t load — {corpusError.message || 'network error'}.
          Chat still works.{' '}
          <button className="linklike" onClick={onRetryCorpus}>Retry</button>
        </p>
      )}

      {psgs?.length > 0 && (
        <div className="search-count">
          {/* The headline count follows the chip filter. Leaving it at the unfiltered
              total would contradict the list directly underneath it. */}
          <span>
            <b>{rows.length.toLocaleString()}</b> guidance{rows.length === 1 ? '' : 's'}
            {kindFilter
              ? <> matching {KIND_LABEL[kindFilter]} · of <b>{result.nDocs.toLocaleString()}</b></>
              : result.nPassages > 0 && <> · <b>{result.nPassages.toLocaleString()}</b> passage{result.nPassages === 1 ? '' : 's'}</>}
          </span>
          <select className="sort-select" value={sort} aria-label="Sort results"
            onChange={e => { setSort(e.target.value); setShown(PAGE) }}>
            {SORTS.map(o => (
              <option key={o.k} value={o.k}>
                {/* Relevance means nothing without a query, so say what it resolves to
                    rather than leaving an option that appears to do nothing. */}
                {o.k === 'rel' && !dq.trim() ? 'Best match (A–Z)' : o.label}
              </option>
            ))}
          </select>
        </div>
      )}
      {result.note && <p className="search-note">{result.note}</p>}

      {psgs?.length > 0 && typed.gen.length > 0 && (
        <div className="doc-type-seg" role="radiogroup" aria-label="Show">
          {[['all', 'All', typed.all.length], ['psg', 'PSGs', typed.psg.length],
            ['gen', 'General guidances', typed.gen.length]].map(([v, l, n]) => (
            <button key={v} type="button" role="radio" aria-checked={docType === v}
              className={`seg ${docType === v ? 'on' : ''}`}
              onClick={() => { setDocType(v); setShown(PAGE) }}>
              {l} <b>{n.toLocaleString()}</b>
            </button>
          ))}
        </div>
      )}

      {/* Bulk selection. Eight results should not mean eight interactions. */}
      {/* Which field each result matched on, with counts — the answer to "why is
          Cilostazol in my results for 'aggregation'". Clicking one narrows to it, which is
          what the tester actually wanted: a way to REACH the 39 text matches sitting under
          10 class matches. Counts overlap because one document can match both. */}
      {!result.browsing && Object.keys(result.kindCounts || {}).length > 1 && (
        <div className="kind-chips">
          {CHIP_ORDER.filter(k => result.kindCounts[k]).map(k => (
            <button key={k}
              className={`kind-chip ${kindFilter === k ? 'on' : ''}`}
              aria-pressed={kindFilter === k}
              onClick={() => { setKindFilter(kindFilter === k ? null : k); setShown(PAGE) }}>
              {KIND_LABEL[k].replace(/^the /, '')} <b>{result.kindCounts[k]}</b>
            </button>
          ))}
        </div>
      )}

      {rows.length > 0 && (() => {
        const allKeys = rows.map(r => r.psg.k)
        const nPicked = allKeys.filter(k => picked?.has(k)).length
        const allPicked = nPicked === allKeys.length && allKeys.length > 0
        return (
          <div className="bulk-bar">
            <label className="bulk-all">
              <input type="checkbox" checked={allPicked}
                ref={el => { if (el) el.indeterminate = nPicked > 0 && !allPicked }}
                onChange={e => pickMany(allKeys, e.target.checked)} />
              {allPicked ? 'Deselect all' : `Select all ${allKeys.length.toLocaleString()}`}
            </label>
            {nPicked > 0 && (
              <button className="bulk-add" onClick={() => setPickerFor('__bulk__')}>
                Add {nPicked} to a list
              </button>
            )}
          </div>
        )
      })()}
      {pickerFor === '__bulk__' && (
        <div className="bulk-picker">
          {/* The tray empties once the documents are in a list. Leaving it ticked meant
              the next, unrelated search inherited the previous one's selection and
              quietly carried it into the next list. */}
          <ListPicker psgKey="" lists={lists} listsHolding={() => []}
            onAdd={(id) => { onAddMany(id, [...picked]); clearPicked?.(); setPickerFor(null) }}
            onRemove={() => {}}
            onCreate={(n, p) => { const id = onCreate(n, p); onAddMany(id, [...picked]); return id }}
            onClose={() => setPickerFor(null)} />
        </div>
      )}

      {!result.browsing && rows.length === 0 && (
        <p className="rail-empty small">Nothing matches “{q.trim()}”.</p>
      )}

      {rows.length > shown && (
        <div className="page-bar">
          <span>Showing <b>{shown}</b> of <b>{rows.length.toLocaleString()}</b></span>
          <button className="page-all" onClick={() => setShown(rows.length)}>Show all</button>
        </div>
      )}

      <div className="hit-list">
        {rows.slice(0, shown).map(row => (
          <Hit key={row.psg.k} row={row} q={dq}
            picked={picked?.has(row.psg.k)} onPick={() => togglePick(row.psg.k)}
            lists={lists} listsHolding={listsHolding}
            pickerFor={pickerFor} setPickerFor={setPickerFor}
            onAdd={onAdd} onRemove={onRemove} onCreate={onCreate} />
        ))}
        {rows.length > shown && (
          <div className="more-row">
            <button className="show-more" onClick={() => setShown(s => s + PAGE)}>
              Show {Math.min(PAGE, rows.length - shown)} more
            </button>
            <button className="show-more alt" onClick={() => setShown(rows.length)}>
              Show all {rows.length.toLocaleString()}
            </button>
          </div>
        )}
      </div>
      </>}
    </div>
  )
}

function Hit({ row, q, picked, onPick, lists, listsHolding, pickerFor, setPickerFor,
              onAdd, onRemove, onCreate }) {
  const { psg, hits } = row
  const holding = listsHolding(psg.k)
  // One excerpt per document in the rail: the first match is what the ranking already
  // judged most relevant, and a wall of near-identical passages (FDA repeats a sentence
  // inside one document) is noise, not choice.
  const first = hits?.[0]
  const frag = first?.frags?.[0]
  const parts = frag ? fragParts(first.ch.x, frag) : null
  const pickerKey = psg.k
  const open = pickerFor === pickerKey

  return (
    <div className={`hit ${picked ? 'is-picked' : ''} ${psg.g ? 'is-gen' : ''}`}>
      <div className="hit-top">
        <label className="hit-pick">
          <input type="checkbox" checked={!!picked} onChange={onPick}
            aria-label={`Select ${psg.d}`} />
        </label>
        {/* The name is the way out to FDA. Requested by a tester who could reach the PDF
            from a chat reference but not from a search hit — the same document, two
            screens apart, one of them a dead end. */}
        <span className={`doc-badge ${psg.g ? 'gen' : 'psg'}`}>{psg.g ? 'General guidance' : 'PSG'}</span>
        {!psg.g && <span className="hit-rld">RLD {psg.k.split('-')[0]}</span>}
      </div>
      <a className="hit-name" href={psg.u} target="_blank" rel="noreferrer"
         title="Open this guidance on fda.gov">
        {psg.d}{psg.b ? ` · ${psg.b}` : ''} <span className="hit-ext">↗</span>
      </a>
      {/* The date is here so "Newest first" is verifiable rather than a claim — sorting
          by a value the row never shows looks broken even when it is right. */}
      <div className="hit-meta">
        {psg.g ? (psg.f || 'FDA guidance') : psg.r}{!psg.g && psg.f ? ` · ${psg.f}` : ''}{psg.dt ? ` · ${psg.dt}` : ''}
      </div>
      {parts && (
        <div className="hit-excerpt">
          {parts.before}<mark>{parts.match}</mark>{parts.after}
        </div>
      )}
      {/* Say which field actually matched. This line used to read "matched on the product
          name" for EVERY fragment-less row, so a document whose ATC class contained the
          word was reported as a name match — the tester who caught it was right that the
          name contained no such word. */}
      {!parts && q.trim() && (
        <div className="hit-excerpt matched-name">
          matched on {(row.kinds || []).filter(k => k !== 'text')
            .map(k => KIND_LABEL[k]).join(' and ') || 'this guidance'}
        </div>
      )}
      <div className="hit-actions">
        <button className="add-btn" onClick={() => setPickerFor(open ? null : pickerKey)}>
          Add to list
        </button>
        {holding.length > 0 && (
          <span className="member-of">✓ {holding.map(l => l.name).join(', ')}</span>
        )}
      </div>
      {open && (
        <ListPicker psgKey={psg.k} lists={lists} listsHolding={listsHolding}
          // The excerpt the user actually saw and judged travels with the document as its
          // provenance — never the query string they typed, which may be half-finished
          // ("shea") and would become a permanent, meaningless label.
          onAdd={(id) => onAdd(id, psg.k, frag ? fragText(first.ch.x, frag) : '')}
          onRemove={(id) => onRemove(id, psg.k)}
          onCreate={onCreate}
          onClose={() => setPickerFor(null)} />
      )}
    </div>
  )
}
