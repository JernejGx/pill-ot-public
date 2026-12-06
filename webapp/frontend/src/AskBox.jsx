import { useState } from 'react'

// Item 4 of the owner's tester review (2026-11-20, all six cards "build as shown"):
// when Pill-ot needs something, it asks in ONE box — each question once, with the points
// that need it, its likely answers as chips ("I don't know" is always one) and a field to
// type; the actions start or continue. The answers go back as one message the server reads
// (research.parse_answers): the action's reply, then "Answers:" and "- question → answer".
// Typing in the chat instead does the same (the server reads a typed reply as the answer).
// `past`: a later message exists, so the box has been acted on (8.18.1, X7): it says so instead of
// still reading "Ready to start"; `cancelled`: its document was removed (X13).
export function AskBox({ ask, active, past = false, cancelled = '', onSend, onEdit }) {
  const [shown, setShown] = useState({})    // what the field shows, per question
  const [sent, setSent] = useState({})      // what goes to the server (a pick's full reply)
  if (!ask) return null
  const qs = ask.questions || []
  if (cancelled || past) {
    const title = cancelled || (ask.stage === 'confirm' ? 'Started' : 'Answered')
    return (
      <div className="askbox past" role="group" aria-label="Pill-ot asked">
        <div className="askbox-head"><span className="ask-mark" aria-hidden="true">{cancelled ? '×' : '✓'}</span>{title}</div>
      </div>
    )
  }

  const set = (id, show, value) => {
    setShown(s => ({ ...s, [id]: show }))
    setSent(s => ({ ...s, [id]: value }))
  }
  const lines = qs.filter(q => (sent[q.id] || '').trim())
                  .map(q => `- ${q.text} → ${sent[q.id].trim()}`)
  const shownText = qs.filter(q => (shown[q.id] || '').trim())
                      .map(q => (shown[q.id] || '').trim()).join(' · ')

  function act(a) {
    if (a.answers && lines.length) {
      const msg = (a.reply ? a.reply + '\n' : '') + 'Answers:\n' + lines.join('\n')
      onSend(msg, a.reply ? `${a.label} — ${shownText}` : shownText)
    } else if (a.reply) {
      onSend(a.reply, a.label)
    }
  }

  return (
    <div className="askbox" role="group" aria-label="Pill-ot asks">
      <div className="askbox-head"><span className="ask-mark" aria-hidden="true">{qs.length ? '?' : '→'}</span>{ask.title}</div>
      {qs.map(q => (
        <div className="ask-q" key={q.id}>
          <b>{q.text}</b>
          {q.for && <span className="ask-for">{q.for}</span>}
          {active && (
            <>
              <div className="ask-chips">
                {(q.options || []).map((o, k) => (
                  <button key={k} type="button"
                    className={`ask-chip ${shown[q.id] === o.label ? 'on' : ''}`}
                    aria-pressed={shown[q.id] === o.label}
                    onClick={() => set(q.id, o.label, o.reply || o.label)}>{o.label}</button>
                ))}
              </div>
              <input className="ask-field" id={`ask-${q.id}`} aria-label={`Answer: ${q.text}`}
                placeholder="Type your answer…" value={shown[q.id] || ''}
                onChange={e => set(q.id, e.target.value, e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter') { const p = (ask.actions || []).find(x => x.primary); if (p) act(p) } }} />
            </>
          )}
        </div>
      ))}
      {active && (
        <div className="ask-actions">
          {(ask.actions || []).map((a, k) => (
            <button key={k} type="button" className={`choice ${a.primary ? 'primary' : ''}`}
              disabled={a.answers && !a.reply && !lines.length}
              onClick={() => act(a)}>{a.label}</button>
          ))}
          {ask.edit && <button type="button" className="ask-edit" onClick={() => onEdit(ask.edit.prefix)}>
            {ask.edit.label}</button>}
        </div>
      )}
    </div>
  )
}

// Item 4 (Q6): a next step Pill-ot proposes, apart from the quiet follow-up suggestions.
export function OfferBox({ offer, active, onSend }) {
  if (!offer) return null
  return (
    <div className="offerbox" role="group" aria-label="Suggested next step">
      <span className="offer-head">Suggested next step</span>
      <span className="offer-why">{offer.why}</span>
      {active && offer.reply && (
        <div><button type="button" className="choice primary"
          onClick={() => onSend(offer.reply, offer.label)}>{offer.label}</button></div>
      )}
    </div>
  )
}

// Pill-ot's own question in normal chat (which product, which class): its buttons sit in
// the same box, so a question always looks like a question (Q5).
export function AskChoices({ choices, onSend }) {
  return (
    <div className="askbox" role="group" aria-label="Pill-ot asks">
      <div className="askbox-head"><span className="ask-mark" aria-hidden="true">?</span>Pick one, or type your answer</div>
      <div className="ask-actions">
        {choices.map((c, k) => (
          <button key={k} type="button" className={`choice ${k === 0 ? 'primary' : ''}`}
            onClick={() => onSend(c.reply, c.label)}>{c.label}</button>
        ))}
      </div>
    </div>
  )
}
