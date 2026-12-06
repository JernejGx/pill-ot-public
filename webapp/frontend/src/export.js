// Transcript export — testing instrumentation (BUILD_PLAN.md Step 0).
//
// Available to every visitor during the testing phase, so testers can send their own
// sessions back as feedback. It records WHICH MODEL served each turn — without that,
// feedback on the answer voice (D8) isn't attributable once the session is over.
//
// Everything here comes from React state that is already on screen, so the export
// discloses nothing a person couldn't copy out of the page by hand.

import { expandCiteRanges } from './Answer.jsx'

const MODEL_LABEL = (id) => {
  if (!id) return null
  if (id.includes('haiku')) return 'haiku'
  if (id.includes('sonnet')) return 'sonnet'
  if (id.includes('opus')) return 'opus'
  return id
}

function stamp(d = new Date()) {
  const p = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ` +
         `${p(d.getHours())}:${p(d.getMinutes())}`
}

function toGlobal(text, l2g) {
  if (!l2g) return text
  return expandCiteRanges(text).replace(/\[\s*(\d+(?:\s*,\s*\d+)*)\s*\]/g, (m, body) => {
    const out = body.split(',').map(s => l2g[s.trim()])
    return out.every(Boolean) ? `[${out.join(', ')}]` : m
  })
}

/** Build the Markdown transcript. Pure — takes state, returns a string. */
export function buildTranscript({ messages, cfg, modelPref, scopeSize, refs, extRefs }) {
  const L = []
  L.push(`# Pill-ot session — ${stamp()}`)

  const head = []
  // Keys as /config actually returns them — `version` and lower-case `corpus.fda_release`.
  // (CLAUDE.md documents the engine CONSTANT names, which are not the JSON keys.)
  if (cfg?.version) head.push(`engine ${cfg.version}`)
  if (cfg?.corpus?.fda_release) head.push(`corpus ${cfg.corpus.fda_release}`)
  head.push(`answering model: ${modelPref}`)
  // Selection is the scope and can span lists, so the count is the honest label.
  if (scopeSize) head.push(`scope: ${scopeSize} selected`)
  L.push(head.join(' · '))
  L.push('')

  let turn = 0
  for (const m of messages) {
    if (m.role === 'user') {
      turn += 1
      L.push(`## ${turn} · you`)
      L.push('')
      L.push(m.text)
      L.push('')
      continue
    }

    // Meta line: what the engine actually did. This is the part that makes the export a
    // test artifact rather than a chat log.
    const bits = []
    // A turn that failed must SAY so in the export. Before the bubble was kept, a failed
    // turn vanished from the transcript entirely and the export showed a question with no
    // answer after it — which reads as the tool ignoring the question rather than as an
    // error, and sent one tester's feedback to the wrong conclusion.
    if (m.failed) bits.push('FAILED')
    if (m.queryType) bits.push(m.queryType)
    const ml = MODEL_LABEL(m.model)
    if (ml) bits.push(ml)
    if (m.seconds != null) bits.push(`${m.seconds.toFixed(1)}s`)
    if (m.resultSet?.keys?.length) bits.push(`set of ${m.resultSet.keys.length}`)
    if (m.scopeSize != null) bits.push(`scope ${m.scopeSize}`)

    L.push(`## ${turn} · pill-ot${bits.length ? `  [${bits.join(' · ')}]` : ''}`)
    L.push('')
    // Citations as the screen shows them: the answer cites its own [1..n], the panel numbers
    // per chat. Exporting the raw text printed "Abametapir [1]" beside "[1] Clindamycin"
    // (2026-10-16 exports).
    L.push(m.text ? toGlobal(m.text, m.l2g) : '_(no answer)_')
    L.push('')
    // Item 4: the question box and the offer box are part of what the reader saw.
    if (m.ask?.questions?.length) {
      L.push(`**${m.ask.title}:**`)
      for (const q of m.ask.questions) L.push(`- ${q.text}${q.for ? ` (${q.for})` : ''}`)
      L.push('')
    }
    if (m.offer?.why) {
      L.push(`**Suggested next step:** ${m.offer.why}`)
      L.push('')
    }

    if (m.resultSet?.label) {
      L.push(`**carried set:** ${m.resultSet.label}` +
             (m.resultSet.terms?.length ? ` — terms: ${m.resultSet.terms.join(', ')}` : ''))
      L.push('')
    }
    // Cited guidances, by the number shown in the answer, so a claim can be traced back.
    const cited = (refs || []).filter(r => m.l2g && Object.values(m.l2g).includes(r.n))
    if (cited.length) {
      L.push('**sources:**')
      for (const r of cited) {
        L.push(`- [${r.n}] ${r.drug}${r.brand ? ` / ${r.brand}` : ''} — RLD ${r.rld}` +
               `${r.route ? `, ${r.route}` : ''}`)
      }
      L.push('')
    }
  }

  // The external marker must survive the export, which is the whole reason it is text
  // and not a colour — people paste this into submission documents.
  if (extRefs && extRefs.length) {
    L.push('## General FDA guidances')
    L.push('')
    L.push('_Lettered [a], [b] in the answers. Each line says whether it is in the corpus or ' +
           'external._')
    L.push('')
    extRefs.forEach((r) => {
      // The server assigns the letter and says whether the answer used it. Deriving
      // it from the array index here printed "[a]" next to a document that was never
      // read, which is exactly the claim the panel takes care not to make.
      const mark = (r.used !== false && r.letter) ? `[${r.letter}] ` : ''
      L.push(`- ${mark}${r.title}` +
             `${r.status ? ` (${r.status}${r.issue_date ? `, ${r.issue_date}` : ''})` : ''}` +
             ` — ${r.label} — ${r.url}`)
    })
    L.push('')
  }

  L.push('---')
  L.push('')
  L.push('_Exported from Pill-ot for testing. Model shown per turn is the model that ' +
         'produced that answer._')
  return L.join('\n')
}

/** Trigger a download of the transcript. Ordinary page, so a blob link is fine. */
export function downloadTranscript(state) {
  const md = buildTranscript(state)
  const name = `pillot-session-${new Date().toISOString().slice(0, 16).replace(/[:T]/g, '')}.md`
  const url = URL.createObjectURL(new Blob([md], { type: 'text/markdown;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url
  a.download = name
  document.body.appendChild(a)
  a.click()
  a.remove()
  // Revoke on the next tick — revoking synchronously can cancel the download in Safari.
  setTimeout(() => URL.revokeObjectURL(url), 0)
  return name
}
