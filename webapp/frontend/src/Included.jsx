import { useEffect, useMemo, useRef, useState } from 'react'

// What Pill-ot answers from (owner, 2026-10-24): the PSGs as one date, the general
// guidances as a list. The data is /included.json, written at release time by
// deploy/build_included_v1_0.py from the guidances the app actually loads, so the list
// cannot name a document Pill-ot does not answer from.

let _cache = null
export function useIncluded() {
  const [data, setData] = useState(_cache)
  useEffect(() => {
    if (_cache) return
    fetch('/included.json', { cache: 'no-cache' })
      .then(r => (r.ok ? r.json() : null))
      .then(d => { if (d) { _cache = d; setData(d) } })
      .catch(() => {})
  }, [])
  return data
}

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December']
export function fmtDay(iso) {
  const [y, m, d] = (iso || '').split('-')
  if (!y || !m) return iso || ''
  return d ? `${Number(d)} ${MONTHS[Number(m) - 1]} ${y}` : `${MONTHS[Number(m) - 1]} ${y}`
}
// "EOBZIP_2026_09.zip" -> "September 2026"
function obMonth(file) {
  const m = /(\d{4})_(\d{2})/.exec(file || '')
  return m ? fmtDay(`${m[1]}-${m[2]}`) : ''
}

// The (?) beside "Answer from": a short note, and the way to the full list.
export function IncludedInfo({ corpus }) {
  const inc = useIncluded()
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  useEffect(() => {
    if (!open) return
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false) }
    const esc = (e) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('pointerdown', close)
    document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('pointerdown', close); document.removeEventListener('keydown', esc) }
  }, [open])
  const nPsg = inc?.psgs?.n || corpus?.psgs
  const nGen = inc?.guidances?.length || corpus?.guidances
  const nIch = inc?.guidances ? inc.guidances.filter(g => g.issuer === 'ICH').length : corpus?.guidances_ich
  const rel = inc?.psgs?.fda_release || corpus?.fda_release
  const missing = inc?.psgs?.missing?.length ?? corpus?.missing
  return (
    <span className="inc-wrap" ref={ref}>
      <button type="button" className="inc-q" aria-expanded={open} aria-haspopup="dialog"
        aria-label="What Pill-ot answers from" title="What Pill-ot answers from"
        onClick={() => setOpen(v => !v)}>?</button>
      {open && (
        <div className="inc-pop" role="dialog" aria-label="What Pill-ot answers from">
          <div className="inc-head">What Pill-ot answers from</div>
          <p><b className="psg-word">{nPsg?.toLocaleString()} FDA product-specific guidances</b>,
            current to FDA's {fmtDay(rel)} release.
            {missing ? ` FDA lists ${missing} more whose PDFs cannot be downloaded.` : ''}</p>
          <p><b className="gen-word">{nIch ? `${nGen - nIch} FDA general guidances and ${nIch} ICH guidelines` : `${nGen} FDA general guidances`}</b> for generic drugs.{' '}
            <a href="/sources" target="_blank" rel="noreferrer">See the list ↗</a></p>
          {inc?.orange_book?.file && (
            <p className="inc-minor">Product facts: FDA's Orange Book, {obMonth(inc.orange_book.file)} data file.
              {inc.upcoming?.as_of ? ` Planned guidances: FDA's upcoming list of ${fmtDay(inc.upcoming.as_of)}.` : ''}</p>
          )}
        </div>
      )}
    </span>
  )
}

// pill-ot.com/sources: the whole list, searchable and sortable.
export function SourcesPage() {
  const inc = useIncluded()
  const [q, setQ] = useState('')
  const [sort, setSort] = useState('title')
  useEffect(() => { document.title = 'Pill-ot — what it answers from' }, [])
  const rows = useMemo(() => {
    const all = inc?.guidances || []
    const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean)
    const hit = words.length ? all.filter(g => words.every(w => (g.title || '').toLowerCase().includes(w))) : all
    return [...hit].sort(sort === 'date'
      ? (a, b) => (b.date || '').localeCompare(a.date || '')
      : (a, b) => (a.title || '').localeCompare(b.title || ''))
  }, [inc, q, sort])
  return (
    <div className="src-page">
      <div className="src-inner">
        <a className="src-back" href="/">← Pill-ot</a>
        <h1>What Pill-ot answers from</h1>
        {!inc ? <p className="src-note">Loading the list…</p> : (
          <>
            <section>
              <h2>Product-specific guidances</h2>
              <p><b className="psg-word">{inc.psgs.n.toLocaleString()} PSGs</b>, current to FDA's{' '}
                {fmtDay(inc.psgs.fda_release)} release: every PSG FDA lists that can be downloaded.
                {' '}FDA's own index:{' '}
                <a href={inc.psgs.index_url} target="_blank" rel="noreferrer">Product-Specific Guidances ↗</a>.</p>
              {inc.psgs.missing?.length > 0 && (
                <p className="src-note">Not included: {inc.psgs.missing.length} PSGs FDA lists but whose PDF links
                  are broken (RLD {inc.psgs.missing.join(', ')}).</p>
              )}
            </section>
            <section>
              <h2>General guidances <span className="src-count">{inc.guidances.length}</span></h2>
              <p className="src-note">FDA guidances for generic drug development, and the ICH guidelines FDA has adopted as
                guidance: methods, statistics, quality, policy and procedure. Dates are FDA's issue or revision date.</p>
              <div className="src-tools">
                <input id="src-search" type="search" value={q} onChange={e => setQ(e.target.value)}
                  placeholder={`Search ${inc.guidances.length} titles`} aria-label="Search the general guidances" />
                <div className="src-sort" role="group" aria-label="Sort">
                  <button type="button" className={sort === 'title' ? 'on' : ''} onClick={() => setSort('title')}>A–Z</button>
                  <button type="button" className={sort === 'date' ? 'on' : ''} onClick={() => setSort('date')}>Newest</button>
                </div>
              </div>
              {q && <p className="src-note">{rows.length} of {inc.guidances.length}</p>}
              <ol className="src-list">
                {rows.map(g => (
                  <li key={g.id}>
                    <a href={g.page || g.url} target="_blank" rel="noreferrer">{g.title}</a>
                    <span className="src-meta">{g.issuer === 'ICH' ? `ICH${g.code ? ' ' + g.code : ''} · ` : ''}{g.status}{g.date ? ` · ${fmtDay(g.date)}` : ''}</span>
                  </li>
                ))}
              </ol>
              {inc.not_loaded?.length > 0 && (
                <>
                  <h3>In FDA's generic-drug catalogue but not included</h3>
                  <ul className="src-list minor">
                    {inc.not_loaded.map(g => (
                      <li key={g.url || g.title}>
                        <a href={g.url} target="_blank" rel="noreferrer">{g.title}</a>
                        <span className="src-meta">{g.date ? fmtDay(g.date) + ' · ' : ''}{g.why}</span>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </section>
            <section>
              <h2>Product facts</h2>
              <p>FDA's Orange Book, {obMonth(inc.orange_book.file)} data file: approval, reference standard,
                generics, patents and exclusivity counts per product.
                {inc.upcoming?.as_of ? ` Planned guidances come from FDA's upcoming-PSG list of ${fmtDay(inc.upcoming.as_of)}.` : ''}</p>
            </section>
            <p className="src-note">List built {fmtDay((inc.built || '').slice(0, 10))} from the documents Pill-ot loads.</p>
          </>
        )}
      </div>
    </div>
  )
}
