// Tips.jsx — "Getting the best answers", moved out of the conversation.
//
// It used to sit in the welcome area, where it competed with the example prompts for the
// first thing a new visitor reads and then vanished forever once a chat started. It is
// reference material: available on demand, never in the way.
//
// It covers BOTH halves of the product, because the two are used together — how to ask,
// and how a list changes what "these" means.
//
// Rewritten for Pill-ot 8 (2026-10-17): two kinds of source, the Answer-from switch,
// "mentioned in N", lists of 10 + table. Deliberately short, as before.
// 8.9.0 (owner, 2026-11-16): what was added since and not told here - Research (beta) and when
// NOT to use it, the Orange Book facts, "no guidance yet", Open in Pill-ot Stats, and that a
// "does not state" claim is checked against the whole guidance.
// (Shortened on 2026-08-19.) Only things a reader cannot work
// out by looking: that follow-ups narrow the whole set rather than the names on screen,
// and that lists die with the tab. The model picker and Export are not explained — they
// have hover titles and Auto needs no instruction. A wall of text is not read, and this
// audience does not need one.

import { useEffect } from 'react'

// `focus="research"` opens the panel at its Research section: the (?) beside the Research
// switch (owner, 2026-11-21: a hover line on the switch, the rest here, not under the bar).
export default function Tips({ askTips, onClose, focus = null }) {
  useEffect(() => {
    if (focus) document.getElementById(`tips-${focus}`)?.scrollIntoView({ block: 'start' })
  }, [focus])
  return (
    <>
      <button className="tips-backdrop" aria-label="Close tips" onClick={onClose} />
      <aside className="tips-panel" role="dialog" aria-label="Help">
        <div className="tips-head">
          Help
          <button className="panel-collapse" onClick={onClose} aria-label="Close help">×</button>
        </div>

        {/* 8.18.1 (owner, 2026-11-28, X12): a short start first; the full guide below it */}
        <section className="tips-section tips-start">
          <h3>Getting started</h3>
          <ul>
            <li><b>Look up a product</b> by brand, ingredient or RLD number: “What PK study does FDA
              recommend for generic Eliquis?”</li>
            <li><b>Find every product</b> with a requirement: “Which inhalation PSGs require a charcoal
              block study?” Then narrow it: “of these, which are dry powder inhalers?”</li>
            <li><b>See what changed</b> in a guidance: “What changed in the warfarin sodium tablet PSG?”</li>
            <li><b>Check a document</b>: attach a protocol, SAP or SOP with the paper clip in the question box,
              then press Send. Pill-ot says what it will check before it starts.</li>
          </ul>
          <h3>Reading an answer</h3>
          <ul>
            <li><b>[1], [2]</b> are product-specific guidances (PSGs); <b>[a], [b]</b> are general
              guidances. Tap one to see it in Sources, with a link to FDA's PDF.</li>
            <li>A list starts with how it was found (“2,465 → 56 inhalation → 24 mention charcoal
              block”), names up to 10, and <b>Show all</b> opens the whole list.</li>
          </ul>
        </section>
        <p className="tips-more">Everything Pill-ot does</p>

        <section className="tips-section">
          <h3>Asking</h3>
          <ul>
            {askTips.map((t, i) => <li key={i}>{t}</li>)}
          </ul>
        </section>

        <section className="tips-section">
          <h3>Two kinds of source</h3>
          <ul>
            <li><b>Product-specific guidances (PSGs)</b> say what FDA recommends for one
              product. They are numbered in answers: [1], [2]…</li>
            <li><b>General guidances</b> describe methods and policy across products — IVRT,
              bioequivalence statistics, Q3, meetings — from FDA, and the ICH guidelines FDA
              has adopted (ask by code: Q1A(R2), E9(R1), M13B). They are lettered: [a], [b]…</li>
            <li>The Sources panel lists both, each in its own section. When the two
              differ, the product's own guidance decides what applies to that product.</li>
            <li>When an answer says a guidance does not state something, the whole guidance
              has been checked first.</li>
          </ul>
        </section>

        <section className="tips-section">
          <h3>Beside the answer</h3>
          <ul>
            <li><b>Orange Book facts</b> for the product an answer is about: marketing status,
              the Reference Standard, approved generics, exclusivity and patents, from FDA's
              current Orange Book file.</li>
            <li>A product with <b>no guidance yet</b>: what is known about it, whether FDA
              plans one, and the closest guidances with the reason each is close.</li>
            <li><b>Open in Pill-ot Stats ↗</b> on a cited PSG card opens that product's
              studies in Pill-ot Stats, to run their statistics.</li>
          </ul>
        </section>

        <section className="tips-section">
          <h3>Choosing what answers draw on</h3>
          <ul>
            <li><b>Sources ▾</b> in the question box: <b>All</b>, <b>PSGs</b> only or{' '}
              <b>General guidances</b> only. Or pick one of your lists to answer from
              those documents alone. The chip is highlighted whenever it is not All.</li>
            <li>In the same menu, <b>General guidances from</b>: <b>FDA</b>, <b>ICH</b> or both —
              which general guidances an answer may use.</li>
            <li>When more guidances mention a subject than an answer uses, a line under
              it says so — “IVRT is mentioned in 240 PSGs” — with the whole list one
              tap away, and <b>Compare across all</b> to ask about every one.</li>
            <li>A list answer writes out up to 10 examples; <b>Show all</b> opens the
              complete list as a table.</li>
          </ul>
        </section>

        <section className="tips-section" id="tips-research">
          <h3>Research (beta)</h3>
          <ul>
            <li>For a long, multiple-topic question. Turn on <b>Research</b> in the question box:
              Pill-ot lists the points it found, researches each on its own (you see each point
              ticked off), and puts them together in one report with a summary, a section per point
              and one numbering of sources. In normal chat Pill-ot offers Research when it sees
              several points.</li>
            <li>It takes minutes, not seconds. For quick, conversation-like questions keep
              Research off: normal chat answers in seconds and you can follow up.</li>
            <li>Your text goes to OpenAI and Voyage AI to search and write the answer, as with
              every question, and is not stored. Remove names, product codes and other
              confidential details from it first.</li>
          </ul>
        </section>

        <section className="tips-section">
          <h3>Searching</h3>
          <ul>
            <li>One box searches PSGs and general guidances together — names and the text
              inside them. Filter the results to PSGs or general guidances.</li>
            <li>The count updates as you type. If a word returns thousands, add another.</li>
            <li>Tick results to add them to a list. A list can hold both kinds.</li>
          </ul>
        </section>

        <section className="tips-section">
          <h3>Lists</h3>
          <ul>
            <li>Choose a list under <b>Sources ▾</b> to ask about those documents only.
              The line above the box always says what you are asking across.</li>
            <li>Any answer that returns a definite set offers <b>Add these to a list</b>,
              so a question can build one for you.</li>
            <li>Lists live in this tab. Closing it clears them.</li>
          </ul>
        </section>

        <section className="tips-section">
          <h3>History and privacy</h3>
          <ul>
            <li><b>History</b> lists this visit's chats. They are kept in this browser tab only,
              never on a server, and are gone when you close the tab. An attached document is not
              kept: attach it again to ask about it.</li>
            <li>The <b>⋯</b> menu holds the answering model (Standard or Thorough), Export, light or
              dark, this help and Pill-ot Stats.</li>
          </ul>
        </section>
      </aside>
    </>
  )
}
