// Lists.jsx — the lists half of the left rail, and the picker that adds to them.
//
// Interaction rules carried over from the corpus-viewer prototype, where they were built,
// tested against the SME and revised. They are not stylistic preferences:
//
//  * NO NATIVE DIALOGS. No prompt()/confirm() anywhere. Native dialogs render in browser
//    chrome ("localhost says…"), read as a scam popup on a professional tool, and are
//    unstyleable on iOS. Everything is in-page.
//  * ONE ADD CONTROL, and its label never changes to a done-state. Membership is a
//    separate chip naming the lists; the picker ticks lists that already hold the
//    document, and tapping a ticked one removes it. That is what makes "this is also in
//    another list" discoverable — a button that turns into "✓ added" hides it.
//  * DELETE ARMS ON THE BUTTON ("Tap again to delete", self-disarming) rather than
//    opening a modal.
//  * EVERY PANEL HAS A WAY OUT. "+ New" and "Add to list" are one tap and easy to hit by
//    accident; a form that can only be escaped by submitting it is a trap. The escape is
//    always visible (Back/Cancel and a ×), never a click-outside the user has to guess at.
//  * The picker STAYS OPEN after adding when more than one list exists: putting one
//    document into several lists is a single act of thinking, not several.

import { useEffect, useMemo, useRef, useState } from 'react'
import { classifyPsg, excerptAround } from './lists.js'
import { searchCorpus, KIND_LABEL } from './search.js'

/** In-page add-to-list picker. Anchored inline by the caller. */
export function ListPicker({ psgKey, lists, listsHolding, onAdd, onRemove, onCreate, onClose }) {
  const [creating, setCreating] = useState(lists.length === 0)
  const [name, setName] = useState('')
  const [purpose, setPurpose] = useState('')
  const nameRef = useRef(null)
  const holding = new Set(listsHolding(psgKey).map(l => l.id))
  // There is a list view to fall back to only when lists exist. With none, Back would
  // land on an empty panel, so the way out is to close the picker outright — but there
  // is always a way out.
  const canGoBack = lists.length > 0

  useEffect(() => { if (creating) nameRef.current?.focus() }, [creating])

  function submitNew(e) {
    e.preventDefault()
    if (!name.trim()) return
    const id = onCreate(name, purpose)
    onAdd(id)
    setName(''); setPurpose('')
    if (lists.length === 0) onClose()   // first list: the job is done, get out of the way
    else setCreating(false)
  }

  return (
    <div className="picker" role="dialog" aria-label="Add to list"
      onKeyDown={e => { if (e.key === 'Escape') { e.stopPropagation(); onClose() } }}>
      {!creating && (
        <>
          <div className="picker-head">
            Add to
            <button type="button" className="picker-close" onClick={onClose}
              aria-label="Close">×</button>
          </div>
          <div className="picker-lists">
            {lists.map(l => {
              const has = holding.has(l.id)
              return (
                <button key={l.id} type="button"
                  className={`picker-row ${has ? 'is-in' : ''}`}
                  onClick={() => (has ? onRemove(l.id) : onAdd(l.id))}>
                  <span className="picker-tick">{has ? '✓' : ''}</span>
                  <span className="picker-row-main">
                    <span className="picker-name">{l.name}</span>
                    <span className="picker-sub">
                      {has ? 'already added · tap to remove' : l.purpose || 'no purpose set'}
                      {' · '}{l.members.length} document{l.members.length === 1 ? '' : 's'}
                    </span>
                  </span>
                </button>
              )
            })}
          </div>
          <button type="button" className="picker-new" onClick={() => setCreating(true)}>
            + New list
          </button>
        </>
      )}
      {creating && (
        <form className="picker-form" onSubmit={submitNew}>
          <div className="picker-head">
            New list
            <button type="button" className="picker-close" onClick={onClose}
              aria-label="Close">×</button>
          </div>
          <input ref={nameRef} value={name} onChange={e => setName(e.target.value)}
            placeholder="Name — e.g. Topical corticosteroids" />
          <input value={purpose} onChange={e => setPurpose(e.target.value)}
            placeholder="What is it for? (optional)" />
          {/* The purpose is not decoration: it is the only context telling the system WHY
              these documents are together, and the chat can use it to read an ambiguous
              question the way the user meant it. */}
          <div className="picker-actions">
            <button type="button" className="picker-cancel"
              onClick={() => (canGoBack ? setCreating(false) : onClose())}>
              {canGoBack ? 'Back' : 'Cancel'}
            </button>
            <button type="submit" className="picker-create" disabled={!name.trim()}>Create list</button>
          </div>
        </form>
      )}
    </div>
  )
}

/** One document inside a list. */
function Member({ member, psg, terms, selected, alsoIn, onToggle, onRemove }) {
  const [openText, setOpenText] = useState(false)
  if (!psg) return null
  const chip = classifyPsg(psg)
  return (
    <div className={`member ${selected ? 'is-selected' : ''}`}>
      <label className="member-pick">
        <input type="checkbox" checked={selected} onChange={onToggle}
          aria-label={`Include ${psg.d} in scope`} />
      </label>
      <div className="member-body">
        <div className="member-top">
          {/* Same affordance as a search result: the name is the way out to FDA. One
              pattern for one action, rather than a linked title here and a separate
              "FDA PDF" link there for the identical document. */}
          <a className="member-name" href={psg.u} target="_blank" rel="noreferrer"
             title="Open this guidance on fda.gov">
            {psg.d}{psg.b ? ` ${psg.b}` : ''} <span className="hit-ext">↗</span>
          </a>
        </div>
        <div className="member-meta">{psg.g
          ? `General guidance${psg.f ? ` · ${psg.f}` : ''}${psg.dt ? ` · ${psg.dt}` : ''}`
          : `RLD ${psg.k.split('-')[0]} · ${psg.r}${psg.f ? ` · ${psg.f}` : ''}`}</div>
        <div className="chip-row">
          {chip && <span className="chip">{chip}</span>}
          {/* Overlap is a fact worth stating, not worth acting on. This document is in
              another list too — said plainly here, so the other list's row never has to
              light up green to imply it. */}
          {alsoIn?.length > 0 && (
            <span className="chip also">also in {alsoIn.map(l => l.name).join(', ')}</span>
          )}
        </div>
        {member.passages.length > 0 && (
          <div className="why">{member.passages[0]}</div>
        )}
        {openText && (
          <div className="why full">
            {member.passages.slice(1).length
              ? member.passages.slice(1).map((p, i) => <p key={i}>{p}</p>)
              : <p>{memberText(psg, terms)}</p>}
          </div>
        )}
        <div className="member-links">
          {/* Tap, not hover: the earlier tooltip did not exist on touch, which is where
              this is actually reviewed. */}
          <button type="button" className="link-btn" onClick={() => setOpenText(v => !v)}>
            {openText ? 'hide text' : 'show text'}
          </button>
          <button type="button" className="link-btn danger" onClick={onRemove}>remove</button>
        </div>
      </div>
    </div>
  )
}

/** What "show text" reveals when the member carries no passage of its own.
 *
 * It used to return the header chunk, which opens with FDA's draft-guidance disclaimer —
 * identical on all 2,426 documents and therefore worthless. Order of preference:
 *   1. the passage containing the wording that put this document in the list
 *   2. FDA's recommended-studies line, which is the useful half of the header
 *   3. the first study section
 * Short on purpose: this is a glance, not a reader. The FDA PDF link is right there. */
const SNIPPET = 340

function memberText(psg, terms) {
  for (const t of (terms || [])) {
    const needle = String(t).toLowerCase()
    for (const ch of psg.c || []) {
      const i = (ch.x || '').toLowerCase().indexOf(needle)
      if (i >= 0) return excerptAround(ch.x, t, Math.round(SNIPPET / 2))
    }
  }
  // The public payload has no section types (they revealed the segmentation), so find
  // FDA's own heading in the text rather than asking which chunk it was.
  const all = (psg.c || []).map(c => c.x || '').join('\n\n')
  const rec = all.match(/\*\*Recommended studies?:?\*\*[\s\S]{0,300}/i)
  if (rec) return rec[0].replace(/\*\*/g, '').trim()
  return all.slice(0, SNIPPET).trim() + (all.length > SNIPPET ? '…' : '')
}

/** Search INSIDE one list.
 *
 *  Deliberately the SAME function the main search uses, handed a smaller set of
 *  documents — so `route:ophthalmic`, `"exact phrase"` and `-exclude` all work in here
 *  without being reimplemented, and cannot drift from the panel above.
 *
 *  Requested by a tester: "if you create a list, could you then limit the left search
 *  function to just that list?". It is also the missing move in the scope ceiling — a
 *  132-member list is refused as too large to read, and until now the only way to narrow
 *  it was by hand, one document at a time. */
const CHIP_ORDER = ['drug', 'brand', 'rld', 'route', 'form', 'class', 'text']

function ListFilter({ list, byKey, onKeys, onCreateFrom }) {
  const [q, setQ] = useState('')
  const [kind, setKind] = useState(null)
  const psgs = useMemo(
    () => list.members.map(m => byKey.get(m.k)).filter(Boolean), [list, byKey])
  const res = useMemo(
    () => (q.trim() ? searchCorpus(psgs, q, 'rel') : null), [psgs, q])
  const rows = useMemo(
    () => (res ? (kind ? res.rows.filter(r => (r.kinds || []).includes(kind)) : res.rows) : null),
    [res, kind])
  const keys = rows ? rows.map(r => r.psg.k) : null

  // Tell the parent which members survive, so the LIST ITSELF narrows. Counting 32 while
  // showing 101 is worse than not filtering at all — it reads as a broken control.
  const sig = keys ? keys.join('|') : ''
  useEffect(() => { onKeys(keys) }, [sig])            // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { setKind(null) }, [q])

  return (
    <div className="list-filter">
      <div className="search-box small">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="11" cy="11" r="7" /><path d="M20 20l-4.4-4.4" />
        </svg>
        <input value={q} onChange={e => setQ(e.target.value)}
          placeholder={`Filter these ${list.members.length}…`}
          aria-label={`Filter inside ${list.name}`} />
        {q && <button className="linklike clear-in" onClick={() => setQ('')}>clear</button>}
      </div>

      {/* Same chips as the panel above, for the same reason: without them a result is
          unexplained, and there is no way to reach the matches sitting under another
          kind. Consistency here is not neatness — it is the same question being asked. */}
      {res && Object.keys(res.kindCounts || {}).length > 1 && (
        <div className="kind-chips in-list">
          {CHIP_ORDER.filter(k => res.kindCounts[k]).map(k => (
            <button key={k} className={`kind-chip ${kind === k ? 'on' : ''}`}
              aria-pressed={kind === k}
              onClick={() => setKind(kind === k ? null : k)}>
              {KIND_LABEL[k].replace(/^the /, '')} <b>{res.kindCounts[k]}</b>
            </button>
          ))}
        </div>
      )}

      {res && (
        <div className="list-filter-bar">
          <span><b>{keys.length}</b> of {list.members.length}
            {kind ? ` matching ${KIND_LABEL[kind]}` : ''}</span>
          {keys.length > 0 && keys.length < list.members.length && (
            <button className="page-all" onClick={() => onCreateFrom(q.trim(), keys)}>
              New list from these {keys.length}
            </button>
          )}
        </div>
      )}
      {res && keys.length === 0 && (
        <p className="rail-empty small">Nothing in this list matches “{q.trim()}”.</p>
      )}
    </div>
  )
}


export default function Lists({
  lists, byKey, isSelected, listSelectedCount, listsHolding,
  toggleSelected, setListSelected, createList, addManyToList,
  renameList, deleteList, removeFromList, collapsed, onToggleZone, onNewList, height,
}) {
  const [open, setOpen] = useState(() => new Set())
  // Which member keys survive the in-list filter, per list. Absent = no filter running.
  const [filtered, setFiltered] = useState({})
  const [armedDelete, setArmedDelete] = useState(null)
  const [editing, setEditing] = useState(null)
  const disarm = useRef(null)

  useEffect(() => () => clearTimeout(disarm.current), [])

  function toggleOpen(id) {
    setOpen(prev => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id); else next.add(id)
      return next
    })
  }

  function armDelete(id) {
    if (armedDelete === id) { deleteList(id); setArmedDelete(null); return }
    setArmedDelete(id)
    clearTimeout(disarm.current)
    disarm.current = setTimeout(() => setArmedDelete(null), 3000)
  }

  return (
    <div className={`rail-zone lists ${collapsed ? 'is-collapsed' : ''}`}
      style={collapsed || !height ? undefined : { flex: `0 0 ${height}px` }}>
      <div className="zone-head">
        <button className="zone-title" onClick={onToggleZone} aria-expanded={!collapsed}>
          <span className="zone-caret">{collapsed ? '▸' : '▾'}</span> Lists
          {collapsed && lists.length > 0 && <span className="zone-n">{lists.length}</span>}
        </button>
        {!collapsed && <button className="zone-action" onClick={onNewList}>+ New</button>}
      </div>

      {collapsed ? null : <>
      {lists.length === 0 ? (
        <p className="rail-empty">
          No lists yet. Add a guidance from a search result or a reference, and it starts
          one. A list is the scope for your next question.
        </p>
      ) : (
        <div className="lists-scroll">
          {lists.map(l => {
            const isOpen = open.has(l.id)
            // This list's own picks only — a document it shares with another list does
            // not count here just because the other list selected it.
            const nSel = listSelectedCount(l)
            const allSel = l.members.length > 0 && nSel === l.members.length
            return (
              <div key={l.id} className="list-block">
                {/* The scope control says what it DOES, in words. A bare checkbox is a
                    generic "select" idiom — it never tells you that ticking it changes
                    what the next question is asked against, and its only feedback sat
                    down at the composer, far from the click. Per-member checkboxes below
                    still work identically (selection is selection, whether it comes from
                    a whole list or three of its members); this is the same mechanism with
                    a label on it. */}
                <div className={`list-row ${nSel ? 'is-scoped' : ''} ${isOpen ? 'is-open' : ''}`}>
                  <button className="list-row-main" onClick={() => toggleOpen(l.id)}
                    aria-expanded={isOpen}>
                    <span className="list-name">{l.name}</span>
                    <span className="list-purpose" title={l.purpose || undefined}>
                      {l.members.length} document{l.members.length === 1 ? '' : 's'}
                      {l.purpose ? ` · ${l.purpose}` : ''}
                    </span>
                  </button>
                  <button
                    className={`ask-within ${nSel ? 'on' : ''}`}
                    aria-pressed={nSel > 0}
                    title={nSel ? 'Ask across the whole corpus again' : `Ask only within ${l.name}`}
                    onClick={() => setListSelected(l.id, nSel === 0)}>
                    {nSel === 0
                      ? 'Ask within'
                      : allSel ? '✓ Asking within' : `✓ ${nSel} of ${l.members.length}`}
                  </button>
                </div>

                {isOpen && (
                  <div className="members">
                    {editing === l.id ? (
                      <RenameForm list={l}
                        onSave={(n, p) => { renameList(l.id, n, p); setEditing(null) }}
                        onCancel={() => setEditing(null)} />
                    ) : (
                      <div className="list-tools">
                        <button className="link-btn" onClick={() => setEditing(l.id)}>rename</button>
                        <button className={`link-btn danger ${armedDelete === l.id ? 'armed' : ''}`}
                          onClick={() => armDelete(l.id)}>
                          {armedDelete === l.id ? 'Tap again to delete' : 'delete list'}
                        </button>
                      </div>
                    )}
                    {l.members.length === 0 && <p className="rail-empty small">Nothing in this list yet.</p>}
                    {l.members.length > 1 && (
                      <ListFilter list={l} byKey={byKey}
                        onKeys={(keys) => setFiltered(f =>
                          (f[l.id] || null) === keys ? f : { ...f, [l.id]: keys })}
                        onCreateFrom={(q, keys) => {
                          const id = createList(`${l.name} · ${q}`, `from ${l.name}`)
                          addManyToList(id, keys)
                        }} />
                    )}
                    {(filtered[l.id]
                      ? l.members.filter(m => filtered[l.id].includes(m.k))
                      : l.members).map(m => (
                      <Member key={m.k} member={m} psg={byKey.get(m.k)} terms={l.terms}
                        selected={isSelected(l.id, m.k)}
                        alsoIn={listsHolding(m.k).filter(x => x.id !== l.id)}
                        onToggle={() => toggleSelected(l.id, m.k)}
                        onRemove={() => removeFromList(l.id, m.k)} />
                    ))}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}

      {/* Stated before the work, not discovered after it — knowing makes the loss a
          choice the user made rather than something that happened to them. */}
      </>}
      {lists.length > 0 && !collapsed && (
        <div className="rail-foot">Lists live in this tab only — closing it clears them.</div>
      )}
    </div>
  )
}

function RenameForm({ list, onSave, onCancel }) {
  const [name, setName] = useState(list.name)
  const [purpose, setPurpose] = useState(list.purpose)
  const ref = useRef(null)
  useEffect(() => { ref.current?.focus() }, [])
  return (
    <form className="picker-form inline" onSubmit={e => { e.preventDefault(); onSave(name, purpose) }}>
      <input ref={ref} value={name} onChange={e => setName(e.target.value)} placeholder="List name" />
      <input value={purpose} onChange={e => setPurpose(e.target.value)} placeholder="What is it for?" />
      <div className="picker-actions">
        <button type="button" className="picker-cancel" onClick={onCancel}>Cancel</button>
        <button type="submit" className="picker-create" disabled={!name.trim()}>Save</button>
      </div>
    </form>
  )
}
