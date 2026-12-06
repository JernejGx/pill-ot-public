// ResultTable.jsx — a list answer as a table: every member of the set, not the 30 the
// answer writes out, sortable by any column.
//
// A tester asked for answers as tables (2026-08-31). The rows come from the corpus payload
// the search panel already loads (byKey), never from the answer text: what the model wrote
// is prose about the set, the set itself is the server's result_set keys. A key the payload
// does not know is counted, not dropped silently.
import { useMemo, useState } from 'react'

const COLS = [
  { id: 'd', label: 'Product' },
  { id: 'k', label: 'RLD' },
  { id: 'r', label: 'Route' },
  { id: 'f', label: 'Dosage form' },
  { id: 't', label: 'Status' },
  { id: 'dt', label: 'Recommended' },
]

// `snippets` (optional, key -> sentence): where each guidance mentions the subject — the
// "mentioned in N PSGs" list (owner, 2026-10-17).
export default function ResultTable({ keys, byKey, snippets }) {
  const [sort, setSort] = useState({ col: 'd', dir: 1 })
  const { rows, missing } = useMemo(() => {
    const rs = [], miss = []
    for (const k of keys || []) {
      const p = byKey?.get(k)
      if (p) rs.push(p); else miss.push(k)
    }
    return { rows: rs, missing: miss }
  }, [keys, byKey])

  const sorted = useMemo(() => {
    const v = (p) => String(p[sort.col] ?? '').toLowerCase()
    return [...rows].sort((a, b) => v(a).localeCompare(v(b), undefined, { numeric: true }) * sort.dir)
  }, [rows, sort])

  if (!byKey?.size) {
    return <p className="rt-note">The table needs the corpus, which is still loading.</p>
  }
  const by = (col) => setSort(s => ({ col, dir: s.col === col ? -s.dir : 1 }))
  return (
    <div className="rt">
      <div className="rt-scroll">
        <table>
          <thead>
            <tr>
              {COLS.map(c => (
                <th key={c.id} aria-sort={sort.col === c.id ? (sort.dir > 0 ? 'ascending' : 'descending') : 'none'}>
                  <button onClick={() => by(c.id)}>
                    {c.label}<span className="rt-arrow" aria-hidden="true">
                      {sort.col === c.id ? (sort.dir > 0 ? '▲' : '▼') : ''}</span>
                  </button>
                </th>
              ))}
              {snippets && <th className="rt-snip-h">Where it is mentioned</th>}
            </tr>
          </thead>
          <tbody>
            {sorted.map(p => (
              <tr key={p.k}>
                <td>
                  <a href={p.u} target="_blank" rel="noreferrer">{p.d}</a>
                  {p.b && <span className="rt-brand">{p.b}</span>}
                </td>
                <td className="rt-num">{p.k.split('-')[0]}</td>
                <td>{p.r}</td>
                <td>{p.f}</td>
                <td>{p.t}</td>
                <td className="rt-num">{p.dt}</td>
                {snippets && <td className="rt-snip">{snippets[p.k] ? `…${snippets[p.k]}…` : ''}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="rt-note">
        {rows.length.toLocaleString()} guidance{rows.length === 1 ? '' : 's'} · the product links
        to its FDA PDF
        {missing.length > 0 && ` · ${missing.length} not in this page's copy of the corpus`}
      </p>
    </div>
  )
}
