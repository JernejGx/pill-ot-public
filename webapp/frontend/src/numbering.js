// How the PSG panel numbers its sources (8.0.3). Pure, so a static check can run it in Node.
//
// A number goes only to a guidance the answer CITES. The rest it was given to read stay in
// the panel greyed and unnumbered, as general guidances already were (owner, 2026-10-22: a
// PenG chat numbered eight PSGs and cited one). Cited later in the chat, a greyed one takes
// the next free number.
//
// map:     rld -> global number, or 0 = read but never cited (kept across the chat; mutated)
// sources: this answer's sources, each { n: its local number, rld, ... }
// text:    the answer, with citation ranges already written out (expandCiteRanges)
// returns  l2g (local -> global, cited only), added (new panel entries), promoted (rld -> n)
export function numberSources(map, sources, text) {
  const cited = new Set()
  for (const m of (text || '').matchAll(/\[\s*(\d+(?:\s*,\s*\d+)*)\s*\]/g))
    for (const k of m[1].split(',')) cited.add(k.trim())
  let next = [...map.values()].filter(Boolean).length + 1
  const l2g = {}
  const added = []
  const promoted = new Map()
  for (const s of sources) {
    const isCited = cited.has(String(s.n))
    let g = map.get(s.rld)
    if (g === undefined) {
      g = isCited ? next++ : 0
      map.set(s.rld, g)
      added.push({ ...s, n: g || null, used: isCited })
    } else if (g === 0 && isCited) {
      g = next++
      map.set(s.rld, g)
      promoted.set(s.rld, g)
    }
    if (g) l2g[s.n] = g
  }
  return { l2g, added, promoted }
}
