// productSearch.js — finding the product works as in Knows (owner, 2026-11-09), because it is Knows' search:
// `webapp/frontend/src/search.js`, imported and not copied, so the two cannot drift apart. It runs in the
// browser over the list of names, so what someone types never reaches the server.
//
// Knows also scans the guidance text. Stats picks one product, so its "text" is the row's own names and
// classes. That keeps Knows' all-the-words widening working for "mometasone furoate nasal".
import { searchCorpus } from '../../../frontend/src/search.js'

export const prepare = (rows) => rows.map((p) => ({ ...p, c: [{ x: [p.d, p.b, p.k, p.ac, p.ep, p.f, p.r].join(' ') }] }))

// Separators people type between names, and the prefixes they put on a number.
export const cleanQuery = (q) => (q || '')
  .replace(/\b(?:nda|anda|bla|rld|psg)[\s:#]*(?=\d)/gi, ' ')
  .replace(/\b[na](?=\d{5,}\b)/gi, '')
  .replace(/[,;/]+/g, ' ')
  .replace(/\s+/g, ' ')
  .trim()

export function findProducts(psgs, raw) {
  const q = cleanQuery(raw)
  const r = searchCorpus(psgs, q, q ? 'rel' : 'az', 'rel')
  // Knows widens to all the words only when the phrase found nothing, and its body text finds the rest. Here one
  // brand holding the phrase would hide every other product with those words, so they follow it.
  const terms = q.toLowerCase().split(' ')
  let rows = r.rows
  if (terms.length > 1 && !/["":]|(^| )-/.test(q)) {
    const have = new Set(rows.map((x) => x.psg.k))
    rows = [...rows, ...psgs.filter((p) => !have.has(p.k) && terms.every((t) => p.c[0].x.toLowerCase().includes(t)))
      .map((p) => ({ psg: p, hits: null, named: false, kinds: ['text'], rank: 99 }))]
  }
  // Knows' "no guidance contains the exact phrase" is about the guidance text, which is not searched here.
  return { ...r, rows, note: r.note.startsWith('No guidance contains') ? '' : r.note }
}
