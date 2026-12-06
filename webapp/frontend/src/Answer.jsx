import { useEffect, useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import remarkMath from 'remark-math'
import rehypeKatex from 'rehype-katex'
import { useSmoothText } from './useSmoothText.js'

// The model sometimes cites a RANGE: "[1, 3–8]" (7.1.0 full run, 2026-09-30). That was
// dead text - the chip pattern knew only single numbers and comma groups. Written out as
// the group it means, it becomes chips like any other. Hyphen, en dash and em dash; a range
// longer than 40 is left alone (not a citation).
const CITE_SHOW = 4      // chips shown in a long citation run before "+N"

export function expandCiteRanges(text) {
  return (text || '').replace(/\[\s*(\d+(?:\s*[-–—]\s*\d+|\s*,\s*\d+)*(?:\s*[-–—]\s*\d+)?)\s*\]/g,
    (m, body) => {
      if (!/[-–—]/.test(body)) return m
      const nums = []
      for (const part of body.split(',')) {
        const r = part.trim().match(/^(\d+)\s*[-–—]\s*(\d+)$/)
        if (r) {
          const a = +r[1], b = +r[2]
          if (b < a || b - a > 40) return m
          for (let i = a; i <= b; i++) nums.push(i)
        } else nums.push(+part.trim())
      }
      return `[${nums.join(', ')}]`
    })
}

// The model writes LaTeX in either convention; remark-math reads only $…$ and $$…$$. An
// answer with `\(r^2 \geq 0.97\)` showed the code itself (owner's IVRT chat, 2026-10-16).
// Display maths gets its own lines, which remark-math needs to typeset it as a block.
export function mathDelims(text) {
  return (text || '')
    .replace(/\\\[([\s\S]+?)\\\]/g, (m, body) => `\n$$\n${body.trim()}\n$$\n`)
    .replace(/\\\(([\s\S]+?)\\\)/g, (m, body) => `$${body.trim()}$`)
    .replace(/([^\n])\s*\$\$([^$]+?)\$\$\s*(?=[^\n]|$)/g,
      (m, before, body) => `${before}\n\n$$\n${body.trim()}\n$$\n\n`)
}

// A Markdown table cell cannot hold a line break, so FDA's tables carry "<br>" in their
// cells ("25°C ± 2°C/60% RH<br>or<br>30°C ± 2°C/65% RH", ICH Q1A) and the answer repeats
// it. Raw HTML is never rendered, so the tag showed as text (8.2.0, owner's phone,
// 2026-11-04). On a table row only, it becomes a marker the cell renders as a break.
const CELL_BREAK = '⁣'
export function cellBreaks(text) {
  return (text || '').replace(/^(\s*\|.*)$/gm,
    row => row.replace(/(?:<|&lt;)br\s*\/?(?:>|&gt;)/gi, CELL_BREAK))
}
// The plain text under a rendered Markdown node (hast), for telling marked blocks apart.
function hastText(node) {
  if (!node) return ''
  if (node.type === 'text') return node.value || ''
  return (node.children || []).map(hastText).join('')
}

function withBreaks(children) {
  const out = []
  ;[].concat(children).forEach((c, i) => {
    if (typeof c !== 'string' || !c.includes(CELL_BREAK)) { out.push(c); return }
    c.split(CELL_BREAK).forEach((part, j) => {
      if (j) out.push(<br key={`b${i}-${j}`} />)
      out.push(part)
    })
  })
  return out
}

// 8.18.1 (X10): a table can open across the whole window - comparison tables carry paragraphs in
// their cells and were squeezed to the answer column, narrower still with Sources open.
function WideTable({ children, ...props }) {
  const [wide, setWide] = useState(false)
  useEffect(() => {
    if (!wide) return undefined
    const esc = (e) => { if (e.key === 'Escape') setWide(false) }
    document.addEventListener('keydown', esc)
    return () => document.removeEventListener('keydown', esc)
  }, [wide])
  const table = <table {...props}>{children}</table>
  return (
    <>
      <div className="table-wrap">
        <button type="button" className="table-expand" onClick={() => setWide(true)}
          title="Show this table across the whole window">Expand ⤢</button>
        <div className="table-scroll">{table}</div>
      </div>
      {wide && (
        <div className="table-overlay" role="dialog" aria-label="Table">
          <button type="button" className="table-close" onClick={() => setWide(false)}
            aria-label="Close the table">Close ×</button>
          <div className="table-overlay-body markdown">{table}</div>
        </div>
      )}
    </>
  )
}

// Renders an answer as Markdown + math, and turns the model's inline [n] citations
// into clickable chips that map to GLOBAL reference numbers and scroll to the card.
// `streaming`: the text is still arriving, so show it as a steady flow (useSmoothText).
// `children` (Copy, Add to list, reply buttons) appear once the flow has caught up, so
// nothing below the answer lands before the answer does.
export default function Answer({ text, l2g, extLetters, streaming = false, animate = streaming,
                                children }) {
  const flow = useSmoothText(text || '', streaming, animate)
  // The model cites either one source ("[3]") or several at once ("[1, 2, 3, 4, 7, 8]").
  // Both are handled: a group becomes adjacent chips, one per source, so every number in
  // it is clickable. Handling only the single form left grouped markers as dead text.
  const remapped = expandCiteRanges(flow.text).replace(/\[\s*(\d+(?:\s*,\s*\d+)*)\s*\]/g, (m, body) => {
    const out = body.split(',').map(s => s.trim()).map(k => {
      const g = l2g?.[k]
      return g ? `[${g}](#ref-${g})` : null
    })
    // All-or-nothing: if any number in the group has no reference, leave the marker
    // exactly as written rather than emitting a half-linked group.
    if (!out.every(Boolean)) return m
    // A long run ("[1, 2, 3, … 18]" in a report's summary, owner 2026-11-20) shows its first
    // few chips and "+N": the rest are one tap away in Sources, and listed on hover.
    if (out.length > CITE_SHOW + 1) {
      const hidden = body.split(',').slice(CITE_SHOW).map(s => l2g[s.trim()])
      return out.slice(0, CITE_SHOW).join('') + `[+${hidden.length}](#ref-${hidden[0]} "also ${hidden.join(', ')}")`
    }
    return out.join('')
  })

  // External guidances are cited [a], [b]. They were left as dead text while [1]
  // was a chip, which is the worst of both: the reader is shown a marker that looks
  // like a reference and does nothing. Only letters the answer ACTUALLY has a
  // document for are linked — an [a] in ordinary prose stays prose.
  const have = new Set(extLetters || [])
  const withLetters = cellBreaks(mathDelims(remapped.replace(/(?<![A-Za-z])\[\s*([a-z]{1,2})\s*\]/g,
    (m, c) => (have.has(c) ? `[${c}](#extref-${c})` : m))))

  function onCite(e, n, prefix = 'ref-') {
    e.preventDefault()
    // The app opens Sources on the right tab first (a phone shows one kind at a time),
    // then the card is scrolled to once it is on screen.
    window.dispatchEvent(new CustomEvent('pillot-cite',
      { detail: { kind: prefix === 'extref-' ? 'gen' : 'psg' } }))
    setTimeout(() => {
      const el = document.getElementById(prefix + n)
      if (!el) return
      el.scrollIntoView({ behavior: 'smooth', block: 'center' })
      el.classList.add('flash')
      setTimeout(() => el.classList.remove('flash'), 1200)
    }, 80)
  }

  return (
    <>
    <div className={`markdown${flow.live ? ' live' : ''}`}>
      <Markdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[rehypeKatex]}
        components={{
          a({ href, children, ...props }) {
            if (href && href.startsWith('#extref-')) {
              const c = href.slice(8)
              return (
                <a className="cite ext" href={href} onClick={(e) => onCite(e, c, 'extref-')}
                  title="General guidance — listed in the lower references panel">
                  {children}
                </a>
              )
            }
            if (href && href.startsWith('#ref-')) {
              const n = href.slice(5)
              return (
                <a className="cite" href={href} title={props.title} onClick={(e) => onCite(e, n)}>
                  {children}
                </a>
              )
            }
            return <a href={href} target="_blank" rel="noreferrer" {...props}>{children}</a>
          },
          // R16 (8.7.0): a block quote is a marked block. "Beyond the guidances" and
          // "Assessment" (judgement, not FDA guidance) look different from Reasoning.
          blockquote({ node, children, ...props }) {
            const kind = /^\s*(beyond the guidances|assessment)/i.test(hastText(node)) ? 'beyond' : 'reasoning'
            return <blockquote className={`marked ${kind}`} {...props}>{children}</blockquote>
          },
          table({ node, children, ...props }) { return <WideTable {...props}>{children}</WideTable> },
          td({ node, children, ...props }) { return <td {...props}>{withBreaks(children)}</td> },
          th({ node, children, ...props }) { return <th {...props}>{withBreaks(children)}</th> },
        }}
      >
        {withLetters}
      </Markdown>
    </div>
    {flow.caughtUp && !streaming && children}
    </>
  )
}
