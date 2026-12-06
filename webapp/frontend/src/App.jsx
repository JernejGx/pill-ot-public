import { useEffect, useMemo, useRef, useState } from 'react'
import { downloadTranscript } from './export'
import Answer, { expandCiteRanges } from './Answer.jsx'
import { AskBox, OfferBox, AskChoices } from './AskBox.jsx'
import Funnel from './Funnel.jsx'
import FactsCard from './FactsCard.jsx'
import ResultTable from './ResultTable.jsx'
import Lists, { ListPicker } from './Lists.jsx'
import Search from './Search.jsx'
import { useLists } from './lists.js'
import { numberSources } from './numbering.js'
import { loadCorpus } from './corpus.js'
import { suggestForScope, LADDER } from './suggest.js'
import { useResizable, useSheetDrag } from './resize.js'
import Tips from './Tips.jsx'

const uid = () => Math.random().toString(36).slice(2) + Date.now().toString(36)

// The guided demo was removed on 2026-08-15: the welcome examples already teach the
// question shapes it walked through, and it predated lists — the flow now worth showing
// (curate a list, then ask within it) is not what it demonstrated. Its scripted-sequence
// idea is still the right way to teach multi-turn behaviour; if it returns it should
// teach the lists flow, and it belongs beside the examples rather than over the composer.
//
// Abort a request that produces nothing for this long, so a stall shows a message
// instead of an endless spinner.
// Time with NO event from the server before the turn is abandoned. The server now emits
// `progress` events through retrieval, and each one re-arms this — so on a healthy turn
// the gap is seconds, and this only fires when something is genuinely wrong.
//
// Raised 90s -> 150s because 90 was measurably too tight for the shape it kept killing: a
// scoped read of 30 guidances takes 43-52s to the first token, and a four-part question
// over the same selection is slower still. On 2026-08-31 that cost a tester three turns
// out of five, and because the empty bubble used to be deleted, her transcript showed the
// questions with no answers and no error — she concluded the feature did not exist.
const STALL_MS = 150000
// R2 + R12 (owner, 2026-11-13): what Research does, and what happens to the text.
// Owner 2026-11-16: say it is for long, multiple-topic questions and takes longer, so people do
// not switch it on for every question; Chat is the default for quick questions.
// Owner 2026-11-21: with Research on and no chat yet, the start screen shows research questions,
// three drawn at random from this pool. Each is a Research benchmark question (eval/bench, RM01-RM12),
// so every one has been answered and scored, shortened where it was long. Each names its topic and
// its points, never a deficiency letter (owner, 2026-11-21: what matters is several points and topics).
const RESEARCH_EXAMPLES = [
  { label: 'A topical product, every option', kind: 'both',
    prompt: 'We are developing a generic acyclovir cream, 5%. 1) Which bioequivalence options does FDA ' +
      'recommend? 2) What does the in vitro option require: Q1/Q2 sameness, Q3 characterization, IVRT ' +
      'and IVPT, and how many batches? 3) If we choose the clinical endpoint study, what design and ' +
      'primary endpoint apply? Please answer each point with the guidance it comes from.' },
  { label: 'Dissolution, point by point', kind: 'gen',
    prompt: 'Dissolution for an immediate-release tablet of a highly soluble drug. 1) How should the test and reference profiles be compared, and what f2 criteria ' +
      'apply? 2) Which dissolution media should we use? 3) How many units, at what sampling intervals? ' +
      'Please answer each point with the guidance it comes from.' },
  { label: 'Planning an in vivo BE study', kind: 'gen',
    prompt: 'We are planning the bioequivalence study for a generic oral immediate-release tablet. ' +
      '1) When do we need a fasting study, a fed study, or both? 2) What BE limits apply to AUC and ' +
      'Cmax? 3) The drug looks highly variable: when can reference-scaled average bioequivalence be ' +
      'used, and what design does it need? Please answer each point with the guidance it comes from.' },
  { label: 'An inhaler program', kind: 'both',
    prompt: 'We are developing a generic albuterol sulfate metered dose inhaler. 1) Which in vitro ' +
      'bioequivalence studies are needed, and at which lifestages? 2) Which in vivo studies? 3) What ' +
      'does FDA expect about differences from the RLD’s device, including the user interface? 4) How ' +
      'many batches? Please answer each point with the guidance it comes from.' },
  { label: 'An ophthalmic suspension', kind: 'both',
    prompt: 'We are developing a generic brinzolamide ophthalmic suspension, 1%. 1) Is an in vitro ' +
      'bioequivalence option available, and with what eligibility conditions? 2) Which in vitro studies, ' +
      'how many batches and units? 3) What does FDA expect about the dropper bottle? Please answer each ' +
      'point with the guidance it comes from.' },
  { label: 'A BCS-based biowaiver', kind: 'gen',
    prompt: 'We want a BCS-based biowaiver for our immediate-release tablet. 1) When is a drug substance ' +
      'highly soluble? 2) Which BCS classes qualify? 3) What dissolution must the test and reference ' +
      'products show? 4) What are the rules for excipients? Please answer each point with the guidance ' +
      'it comes from.' },
  { label: 'A stability program', kind: 'gen',
    prompt: 'For our generic drug product’s stability program: 1) which storage conditions apply for ' +
      'long-term, intermediate and accelerated studies, and how long must each run by submission? ' +
      '2) How many batches? 3) How often to test? Please answer each point with the guidance it comes from.' },
  { label: 'An extended-release tablet', kind: 'both',
    prompt: 'We are developing a generic methylphenidate hydrochloride extended-release tablet (reference ' +
      'Concerta). 1) Which in vivo bioequivalence studies, with what design and strength? 2) Which metrics ' +
      'beyond AUC and Cmax? 3) What dissolution testing does FDA request because of alcohol? 4) Can the ' +
      'lower strengths be waived? Please answer each point with the guidance it comes from.' },
  { label: 'A pattern across all PSGs', kind: 'both',
    prompt: 'Across FDA’s product-specific guidances: 1) which inhalation products’ PSGs recommend a ' +
      'pharmacokinetic study with charcoal block; 2) what design those studies use; 3) whether any FDA ' +
      'general guidance explains the charcoal block approach. Please answer each point with the guidance ' +
      'it comes from.' },
]
const pickResearch = (n = 3) => {
  const pool = [...RESEARCH_EXAMPLES]
  for (let i = pool.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1)); [pool[i], pool[j]] = [pool[j], pool[i]]
  }
  return pool.slice(0, n)
}

// Owner 2026-11-21: the full text under the bar took a large part of the screen; now a hover
// line on the switch (RESEARCH_HINT) and the rest in the help panel's Research section (?).
// 8.18.1 (X3): a chip in the question box; BETA and the (?) live in this hint and the help.
const RESEARCH_HINT = 'Research (beta): for a long question with several points or topics. Each point is ' +
  'researched on its own and put into one report; takes minutes. Pill-ot also offers it when it sees ' +
  'several points. More in Help.'
// 8.18.1 (X1): the fourth start card opens the file picker instead of asking a question
const DOC_CARD = { label: 'Check a document', kind: 'doc', action: 'attach',
  prompt: 'Attach a protocol, SAP or SOP and check it against the guidances' }
// 8.20.0 (owner, 2026-11-30): fictional example protocols to try the check on, with deliberate gaps
// (pipeline/examples/). Shown with "Fictional example" everywhere; viewable and downloadable.
// 8.20.1 (owner, 2026-12-01): one example only, acyclovir cream 5% (PSG Option 1), as three laboratory protocols.
const EXAMPLE_PACKAGE = 'Acyclovir cream 5% vs Zovirax: PSG Option 1'
const EXAMPLE_DOCS = [
  { slug: 'example-acyclovir-q3-protocol', title: 'Q3 characterization protocol',
    desc: 'Three test batches vs three reference lots: microscopy, particle size, polymorph, rheology, water activity, pH',
    pages: 11 },
  { slug: 'example-acyclovir-ivrt-protocol', title: 'IVRT protocol',
    desc: 'Pivotal release-rate study: vertical diffusion cells, synthetic membrane, 6 h', pages: 9 },
  { slug: 'example-acyclovir-ivpt-protocol', title: 'IVPT protocol',
    desc: 'Pivotal permeation study: excised human skin, 48 h, Jmax and AMT', pages: 9 },
]
// 8.18.1 (owner, 2026-11-28, X1/X11): this visit's chats, kept in the tab and gone when it closes
const HIST_KEY = 'pillot_history'
const HIST_MAX = 20


function getUserToken() {
  // Owner bypass (mobile-friendly): visiting once with ?token=SECRET stores that token
  // (so it matches PILLOT_ADMIN_TOKEN on the server and skips the caps), then strips it
  // from the URL so it isn't left in history or shared. Everyone else gets a random token.
  try {
    const p = new URLSearchParams(window.location.search)
    const injected = p.get('token')
    if (injected) {
      localStorage.setItem('pillot_token', injected)
      p.delete('token')
      const qs = p.toString()
      window.history.replaceState({}, '', window.location.pathname + (qs ? '?' + qs : ''))
    }
  } catch (e) { /* no-op */ }
  let t = localStorage.getItem('pillot_token')
  if (!t) { t = uid(); localStorage.setItem('pillot_token', t) }
  return t
}

// Shipped defaults. /config overrides these when it answers, but a failed or slow
// config request must never leave the landing page with an empty suggestion area and
// no disclaimer — that is the first thing a new visitor sees.
const FALLBACK_CFG = {
  examples: [
    { label: 'Look up one product',
      prompt: 'Does doxercalciferol capsule require a dissolution test?' },
    { label: 'Find every product with a requirement',
      prompt: 'Which PSGs require a clinical endpoint study?' },
    { label: 'Compare two products',
      prompt: 'Compare the in vitro requirements for tiotropium vs budesonide inhalation.' },
    { label: 'Ask about a method',
      prompt: 'What is IVRT and when is it used for topical products?' },
  ],
  tips: [
    'Name the product however you like — brand, active ingredient, or RLD number. ' +
      'Spelling doesn’t have to be perfect.',
    'If a drug has several forms, say which one: “budesonide inhalation suspension” ' +
      'rather than just “budesonide”.',
    'Start broad, then drill in. Follow-up questions keep their context, and requirements ' +
      'come back most complete when you ask about one or two products at a time.',
  ],
  disclaimer: 'Pill-ot Knows is an independent tool, not affiliated with or endorsed by the ' +
    'FDA. Answers are AI-generated from FDA guidance and may contain errors — always ' +
    'verify against the official FDA source. Not legal or regulatory advice. Your questions ' +
    'are processed by AI services (OpenAI, Anthropic and Voyage AI) to search the guidances ' +
    'and write the answer. Pill-ot does not store them.',
  user_cap: 15,
  // Shipped fallbacks, not the source of truth — /config overwrites them. They exist so the
  // landing page never reads "all 0 of them" during the config round-trip.
  //
  // KEEP THESE IN STEP WITH pillot/rag_query.py (FDA_RELEASE, CORPUS_PSGS,
  // CORPUS_CHUNKS, CORPUS_MISSING). They went stale at 2426/28-July while the engine had
  // moved to 2450/21-August, and because fda_release was blank the footer suppressed the
  // whole provenance line rather than showing a slightly old date — so whenever /config
  // was slow or down, the user was told nothing at all about what corpus they were
  // querying. A stale date is a small error; no date is a missing fact.
  corpus: { fda_release: '2026-11-19', psgs: 2465, chunks: 14978, missing: 4, guidances: 407, guidances_fda: 292, guidances_ich: 115 },
}

// "2026-07-28" -> "28 July 2026". FDA publishes in batches, so the date a user cares about
// is the last batch we hold, not when the site was deployed.
function fmtRelease(iso) {
  const [y, m, d] = (iso || '').split('-')
  if (!y || !m || !d) return iso
  const months = ['January','February','March','April','May','June',
                  'July','August','September','October','November','December']
  return `${Number(d)} ${months[Number(m) - 1]} ${y}`
}

// " from Penicillin injectables" / " from 2 lists" — names the source of the scope so the
// user can tell WHICH selection is live, not just how many documents it holds.
//
// It reads the lists the user actually PICKED (`scopeOverlap.listIds`). It used to ask
// which lists happened to CONTAIN a selected document, so picking one list and getting
// "from 3 lists" was the honest report of a wrong model: two other lists shared a
// guidance with it. Overlap is now stated as overlap.
function scopeLabel(lists, overlap) {
  const picked = lists.filter(l => overlap.listIds.includes(l.id))
  const shared = overlap.shared
    ? ` · ${overlap.shared} in more than one`
    : ''
  if (picked.length === 1) return ` from “${picked[0].name}”`
  if (picked.length > 1) return ` from ${picked.length} lists${shared}`
  return ''
}

export default function App() {
  const [cfg, setCfg] = useState(FALLBACK_CFG)
  const [tableFor, setTableFor] = useState(null)   // which answer shows its set as a table
  const [covFor, setCovFor] = useState(null)       // which answer shows its "mentioned in" list
  // Who is asking, for the welcome examples. Remembered in this browser only; a blocked
  // storage just means the first role is shown.
  const [role, setRoleState] = useState(() => {
    try { return localStorage.getItem('pillot_role') || '' } catch { return '' }
  })
  const setRole = (r) => {
    setRoleState(r)
    try { localStorage.setItem('pillot_role', r) } catch { /* not remembered */ }
  }
  // Set only when a reload has ALREADY been tried and the versions still differ.
  const [stale, setStale] = useState(null)
  const [messages, setMessages] = useState([])   // {role, text, l2g?, streaming?}
  const [refs, setRefs] = useState([])            // global [{n, drug, brand, rld, route, url}]
  // General FDA guidances the answer's PSGs cite. Kept SEPARATE from `refs`: they carry
  // no [n], because the answer never cited them — it was never shown them. They are also
  // not PSGs, so they are not selectable into a list.
  const [extRefs, setExtRefs] = useState([])
  // THE SAME HOOK THE LEFT RAIL USES. This was a hand-rolled percentage dragger on
  // mousedown only, with no double-click reset and no collapse — a second implementation
  // of the left rail's split that had already drifted away from it. `invert` because this
  // is the BOTTOM zone: dragging up makes it bigger. 240px is about the 38% it defaulted
  // to before, and the same share the left rail gives its lower half.
  const extH = useResizable('pillot_ext_h2', 240, { min: 130, max: 760, axis: 'y', invert: true })
  // Which half of the references panel is collapsed. One at a time, like the left rail:
  // collapsing both would leave two headers and nothing else.
  const [refsZone, setRefsZone] = useState(null)      // null | 'refs' | 'ext'

  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  // 8.18.0: the attached document - {name, summary, data (base64)}. Kept in this page's memory only and
  // sent again if the server's copy of the chat is gone (N7); never stored in the browser.
  const [doc, setDoc] = useState(null)
  const [docPick, setDocPick] = useState(false)      // "Check a document": own file or a fictional example
  const [docBusy, setDocBusy] = useState(false)
  const [canRetry, setCanRetry] = useState(false)   // last send failed/stalled → offer resend
  // 8.18.1 (X1, X9): closed until the first answer cites something; then it opens by itself on desktop
  const [panelOpen, setPanelOpen] = useState(false)
  const [discOpen, setDiscOpen] = useState(false)  // footer copy: closed until asked for
  const [theme, setTheme] = useState(() =>
    localStorage.getItem('pillot_theme') ||
    (window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'))

  // --- Pathways: lists as the working set, selection as the scope ---------
  const L = useLists()
  const [corpus, setCorpus] = useState(null)
  const [corpusError, setCorpusError] = useState(null)
  const [corpusAttempt, setCorpusAttempt] = useState(0)   // bumped by Retry
  // 8.18.1 (X1): Search & lists is a tool for the second visit, not the first screen; it opens
  // from its edge strip, or by itself when the first list is made (below)
  const [railOpen, setRailOpen] = useState(false)
  const [pickerFor, setPickerFor] = useState(null)   // psg key the add-picker is open for
  const [scopeMenu, setScopeMenu] = useState(false)
  const [scopeFlash, setScopeFlash] = useState(false)
  const [tipsOpen, setTipsOpen] = useState(false)
  const [tipsFocus, setTipsFocus] = useState(null)   // 'research': open the help at that section
  // The header's ⋯ menu (8.18.1, X5: model, Export, theme, Help, Stats). Closed by Escape or a
  // click anywhere outside it — a popover you can only shut with the button that opened it is a
  // trap on a touch screen.
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [histOpen, setHistOpen] = useState(false)
  // This visit's chats (owner, 2026-11-28: "keep history of the current session, but then delete
  // it"): sessionStorage survives a reload of the tab and is gone when the tab closes. Never sent
  // anywhere; an attached document is not kept, only its name.
  const [history, setHistory] = useState(() => {
    try { const v = JSON.parse(sessionStorage.getItem(HIST_KEY) || '[]'); return Array.isArray(v) ? v : [] }
    catch { return [] }
  })
  const chatId = useRef(uid())
  useEffect(() => {
    try { sessionStorage.setItem(HIST_KEY, JSON.stringify(history)) } catch { /* full or blocked */ }
  }, [history])
  // Testing instrumentation (BUILD_PLAN.md Step 0): model A/B + transcript export.
  // Open to every visitor during the testing phase so testers can return their sessions.
  // D8, settled 2026-08-19: Auto is the default — Haiku for lookups and lists, Sonnet for
  // the synthesis-heavy question types. Testers who picked a model keep their choice; only
  // a first visit gets this.
  // THE ANSWERING MODEL (2026-09-24): Standard GPT, Thorough GPT or Claude. The server
  // lists only the options whose key it holds, marks its default, and falls back to that
  // default for anything it does not recognise — so a stored choice that is no longer
  // offered can never break a question. Replaces the Haiku / Sonnet A/B picker.
  const [optionPref, setOptionPref] = useState(() => {
    try { return localStorage.getItem('pillot_option') || '' } catch { return '' }
  })
  // What the chat answers from when no list is selected (owner, 2026-10-17): the whole
  // corpus, the product-specific guidances only, or the general guidances only.
  const [source, setSource] = useState(() => {
    try { return localStorage.getItem('pillot_source') || 'all' } catch { return 'all' }
  })
  const pickSource = (v) => {
    setSource(v)
    try { localStorage.setItem('pillot_source', v) } catch {}
  }
  // Which general guidances (owner, 2026-11-03, option B): FDA's own, ICH guidelines, or
  // both. One always stays on - switching both off would be "PSGs", which has its button.
  const [issuers, setIssuers] = useState(() => {
    try {
      const v = JSON.parse(localStorage.getItem('pillot_issuers') || 'null')
      return Array.isArray(v) && v.length ? v : ['FDA', 'ICH']
    } catch { return ['FDA', 'ICH'] }
  })
  const toggleIssuer = (v) => {
    const next = issuers.includes(v) ? issuers.filter(x => x !== v) : [...issuers, v]
    if (!next.length) return
    setIssuers(next)
    try { localStorage.setItem('pillot_issuers', JSON.stringify(next)) } catch {}
  }
  // Research mode (8.7.0, RESEARCH_MODE_PLAN.md R2): a long question researched point by point.
  // It stays on until switched off; Pill-ot never switches it on its own.
  const [research, setResearch] = useState(() => {
    try { return localStorage.getItem('pillot_research') === '1' } catch { return false }
  })
  // The welcome examples: one per slot of /config's example_pool, drawn again on every new chat
  // (owner, 2026-11-21); without a pool, the four fixed examples.
  const [exSeed, setExSeed] = useState(0)
  const welcomeExamples = useMemo(() => {
    // 8.18.1 (X1): three question jobs from the server, then "Check a document"
    const pool = cfg.example_pool
    if (!Array.isArray(pool) || !pool.length) return [...(cfg.examples || []).slice(0, 3), DOC_CARD]
    return [...pool.filter(s => Array.isArray(s) && s.length)
      .map(s => s[Math.floor(Math.random() * s.length)]).slice(0, 3), DOC_CARD]
  }, [cfg.example_pool, cfg.examples, exSeed])
  // three research examples, drawn again each time Research is switched on
  const [researchPicks, setResearchPicks] = useState(() => pickResearch())
  const toggleResearch = () => {
    const next = !research
    if (next) setResearchPicks(pickResearch())
    setResearch(next)
    try { localStorage.setItem('pillot_research', next ? '1' : '0') } catch {}
  }
  const options = cfg.options || []
  const answerOption = options.find(o => o.id === optionPref)
    || options.find(o => o.default) || options[0]
  // Which half of the rail is minimised. One at a time: collapsing both would leave a
  // panel of nothing but two headers.
  const [zoneCollapsed, setZoneCollapsed] = useState(null)   // null | 'search' | 'lists'
  // Documents ticked for bulk-adding. Deliberately SEPARATE from L.selected, which is the
  // chat scope: this is a staging tray ("which of these do I want to keep"), that is a
  // statement about the next question. Shared between the search results and the
  // references so a document ticked in one reads as ticked in the other — it is the same
  // document, and two different answers for it would be a lie.
  const [picked, setPicked] = useState(() => new Set())
  const togglePick = (k) => setPicked(prev => {
    const n = new Set(prev); n.has(k) ? n.delete(k) : n.add(k); return n
  })
  const pickMany = (keys, on) => setPicked(prev => {
    const n = new Set(prev)
    for (const k of keys) { if (on) n.add(k); else n.delete(k) }
    return n
  })
  // Emptied the moment the tray is spent — the documents are in a list now, and a
  // selection that outlives its purpose follows the user into the next search and
  // silently joins the next list.
  const clearPicked = () => setPicked(new Set())
  const railDrag = useSheetDrag(() => setRailOpen(false))
  const refsDrag = useSheetDrag(() => setPanelOpen(false))
  // Panel geometry — dragged by the user, remembered between visits.
  // THE SAME DEFAULT AND THE SAME LIMITS ON BOTH SIDES. These were 340/260-620 and
  // 320/240-560 — written months apart, different for no reason anyone could name, and
  // the asymmetry is visible the moment both panels are open.
  const railW = useResizable('pillot_rail_w', 340, { min: 260, max: 620 })
  const refsW = useResizable('pillot_refs_w', 340, { min: 260, max: 620, invert: true })
  // Lists is the fixed-height lower half and Search takes the rest, the same split as
  // Sources (owner, 2026-10-18: more tiles visible). New key: an old stored Search
  // height must not be read as a Lists height.
  const listsH = useResizable('pillot_lists_h', 240, { min: 130, max: 760, axis: 'y', invert: true })
  const byKey = useMemo(() => {
    const m = new Map()
    for (const p of corpus?.psgs || []) m.set(p.k, p)
    return m
  }, [corpus])
  // Recomputed on every selection change — which doubles as a second signal that "these"
  // now means something different.
  const scopeSuggestions = useMemo(
    () => suggestForScope(L.scopeKeys, byKey), [L.scopeKeys, byKey])
  // Which scope a question was asked in. An answer's follow-up chips ("of these, which are
  // inhalation?") are about THAT set; once the user switches lists they would be asked of
  // a different one, so they show only while the scope is unchanged.
  const scopeSig = L.scopeKeys.join(',')
  const lastMsg = messages[messages.length - 1]
  const lastNext = lastMsg?.role === 'assistant' && (lastMsg.scope || '') === scopeSig
    ? (lastMsg.next || []) : []
  const lastAsks = lastMsg?.role === 'assistant' && (lastMsg.choices?.length > 0 || !!lastMsg.ask)

  const refsByRld = useRef(new Map())             // rld -> global n
  const sessionId = useRef(null)
  const fileRef = useRef(null)
  const userToken = useRef(getUserToken())
  const scrollRef = useRef(null)
  const taRef = useRef(null)
  const abortRef = useRef(null)
  const stallTimer = useRef(null)
  const timedOut = useRef(false)
  const lastPrompt = useRef('')

  useEffect(() => {
    fetch('/config')
      .then(r => (r.ok ? r.json() : Promise.reject(new Error('config HTTP ' + r.status))))
      // SPREAD FIRST, THEN DEFAULT THE FEW THAT NEED IT. This used to enumerate every
      // field, so a field the server started sending was silently dropped on the way in —
      // `external_available` arrived, the merge discarded it, and the switch it controls
      // never rendered even though /config plainly said true. A list of the things that
      // exist is a bug with a delay; the fallbacks below are a list of the things that
      // must never be EMPTY, which is a different and much shorter list.
      .then(c => setCfg(prev => ({
        ...prev,
        ...(c || {}),
        examples: c?.examples?.length ? c.examples : prev.examples,
        tips: c?.tips?.length ? c.tips : prev.tips,
        disclaimer: c?.disclaimer || prev.disclaimer,
        corpus: c?.corpus || prev.corpus,
        user_cap: c?.user_cap ?? prev.user_cap,
        version: c?.version || prev.version,   // stamped into the testing export
      })))
      .then(() => undefined)
      .catch(err => console.warn('[pillot] /config failed, using defaults:', err))
  }, [])

  useEffect(() => {
    if (!histOpen) return undefined
    const onKey = e => { if (e.key === 'Escape') setHistOpen(false) }
    const onDown = e => { if (!e.target.closest('.hist-wrap')) setHistOpen(false) }
    document.addEventListener('keydown', onKey)
    document.addEventListener('pointerdown', onDown)
    return () => { document.removeEventListener('keydown', onKey)
                   document.removeEventListener('pointerdown', onDown) }
  }, [histOpen])
  useEffect(() => {
    if (!settingsOpen) return undefined
    const onKey = e => { if (e.key === 'Escape') setSettingsOpen(false) }
    const onDown = e => { if (!e.target.closest('.settings-wrap')) setSettingsOpen(false) }
    document.addEventListener('keydown', onKey)
    document.addEventListener('pointerdown', onDown)
    return () => { document.removeEventListener('keydown', onKey)
                   document.removeEventListener('pointerdown', onDown) }
  }, [settingsOpen])

  // ---- stale-bundle self-heal ---------------------------------------------
  // A browser that fetched index.html BEFORE it carried Cache-Control: no-cache keeps
  // serving itself that copy, which names the previous release's hashed bundle. Nothing
  // appears broken - the corpus counts are simply out of date - so the user has no reason
  // to suspect it and no way to know to hard-refresh. Testers hit this hardest: they have
  // visited before, so they are exactly the people holding an old index.html.
  //
  // Reloading through a changed URL is what actually fixes it: ?v= is a different cache
  // key, so the HTML is refetched, and the copy that arrives carries no-cache - meaning
  // this heals once per device and then never fires again.
  //
  // Guarded by sessionStorage so a genuine version mismatch (a half-finished deploy,
  // frontend and backend on different releases) shows a banner instead of reloading
  // forever.
  useEffect(() => {
    const served = cfg?.version
    if (!served || served === 'unknown') return
    if (served === __BUILD_VERSION__) return
    const tried = sessionStorage.getItem('pillot_heal')
    if (tried !== served) {
      sessionStorage.setItem('pillot_heal', served)
      console.warn(`[pillot] bundle ${__BUILD_VERSION__} but server ${served} - refetching`)
      window.location.replace(`${window.location.pathname}?v=${encodeURIComponent(served)}`)
      return
    }
    console.warn(`[pillot] still on ${__BUILD_VERSION__}, server ${served}`)
    setStale(served)
  }, [cfg?.version])
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    localStorage.setItem('pillot_theme', theme)
  }, [theme])
  // The corpus payload is only needed for the lists rail (names, routes, chips, text).
  // A failure here must never break chat, which does not depend on it.
  // A failure used to log to the console and leave the rail saying "Loading the corpus…"
  // forever, so a dead payload and a slow one looked identical. It is a 2.6 MB download;
  // on a cold cache it is genuinely slow, and the user deserves to know which is happening.
  useEffect(() => {
    let alive = true
    setCorpusError(null)
    // A manual Retry always bypasses the HTTP cache — if the user is clicking it, the
    // cached copy is the prime suspect.
    loadCorpus({ fresh: corpusAttempt > 0 })
      .then(c => { if (alive) setCorpus(c) })
      .catch(err => {
        console.warn('[pillot] corpus load failed; lists disabled:', err)
        if (alive) setCorpusError(err)
      })
    return () => { alive = false }
  }, [corpusAttempt])
  // Tick a list in the rail and the consequence appears at the composer — far from the
  // click. A brief flash ties the two together, so the causal link is seen once rather
  // than inferred.
  // The first list is the moment the model is learnable — show the thing that was just
  // created rather than leaving it behind a closed rail.
  const hadLists = useRef(L.lists.length > 0)
  useEffect(() => {
    if (!hadLists.current && L.lists.length > 0) { setRailOpen(true); setRailTab('lists') }
    hadLists.current = L.lists.length > 0
  }, [L.lists.length])

  // Phone only: the sheet shows Search OR Lists, as two tabs. Stacked, whichever came
  // second sat under 50 result tiles (owner, 2026-10-18). Desktop keeps both, split.
  const [railTab, setRailTab] = useState('search')
  const pickRailTab = (t) => { setRailTab(t); setZoneCollapsed(z => (z === t ? null : z)) }
  // The Sources sheet the same way: PSGs OR general guidances (owner, 2026-10-18).
  const [refsTab, setRefsTab] = useState('psg')
  const pickRefsTab = (t) => {
    setRefsTab(t); setRefsZone(z => (z === (t === 'psg' ? 'refs' : 'ext') ? null : z)) }
  // A citation tapped in an answer opens Sources on its own tab ([1] PSGs, [a] general);
  // on a phone the panel was closed and the tap did nothing visible.
  useEffect(() => {
    const onCite = (e) => {
      const kind = e.detail?.kind === 'gen' ? 'gen' : 'psg'
      pickRefsTab(kind)
      setPanelOpen(true)
      if (typeof window !== 'undefined' && window.innerWidth < 1100) setRailOpen(false)
    }
    window.addEventListener('pillot-cite', onCite)
    return () => window.removeEventListener('pillot-cite', onCite)
  }, [])
  // An answer with sources of one kind only opens on that kind's tab.
  useEffect(() => {
    if (!refs.length && extRefs.length) setRefsTab('gen')
    else if (refs.length && !extRefs.length) setRefsTab('psg')
  }, [refs.length, extRefs.length])
  // 8.18.1 (X1, X9): the panel opens itself with a chat's first citation where there is room
  // for it; on a narrow screen the Sources tab shows the count instead.
  const nCited = refs.filter(r => r.n).length + extRefs.filter(r => r.used !== false && r.letter).length
  const hadCited = useRef(false)
  useEffect(() => {
    if (nCited > 0 && !hadCited.current && typeof window !== 'undefined' && window.innerWidth >= 1100) {
      setPanelOpen(true)
    }
    hadCited.current = nCited > 0
  }, [nCited])
  // With Lists on another tab, adding from a search tile must say where it went.
  const [railNote, setRailNote] = useState('')
  const listSizes = useRef(null)
  useEffect(() => {
    const now = Object.fromEntries(L.lists.map(l => [l.id, l.members.length]))
    const before = listSizes.current
    listSizes.current = now
    if (!before) return
    const grew = L.lists.find(l => (before[l.id] ?? 0) < l.members.length)
    if (!grew) return
    const n = grew.members.length - (before[grew.id] ?? 0)
    setRailNote(`Added ${n === 1 ? '1 guidance' : `${n} guidances`} to “${grew.name}”`)
    const t = setTimeout(() => setRailNote(''), 2600)
    return () => clearTimeout(t)
  }, [L.lists])

  // A menu that only closes when you pick something is a trap: open "narrow to a list",
  // change your mind, type a question, and it hangs over the conversation. Dismiss on any
  // click outside it and on Escape, like every other menu.
  useEffect(() => {
    if (!scopeMenu) return
    // 8.18.1 (X2): the menu is now the Sources chip's, in the question box
    const onDown = (e) => { if (!e.target.closest('.src-chip-wrap')) setScopeMenu(false) }
    const onKey = (e) => { if (e.key === 'Escape') setScopeMenu(false) }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [scopeMenu])

  // Below the two-panel breakpoint both panels overlay the conversation, so having both
  // open buries the thing they are meant to act on. Opening one closes the other; above
  // the breakpoint they coexist in-flow and neither is disturbed.
  const isNarrow = () => typeof window !== 'undefined' && window.innerWidth < 1100
  const openRail = () => { setRailOpen(true); if (isNarrow()) setPanelOpen(false) }
  const openRefs = () => { setPanelOpen(true); if (isNarrow()) setRailOpen(false) }

  const scopeSize = L.scopeKeys.length
  const prevScopeSize = useRef(scopeSize)
  useEffect(() => {
    if (prevScopeSize.current !== scopeSize) {
      prevScopeSize.current = scopeSize
      setScopeFlash(true)
      const t = setTimeout(() => setScopeFlash(false), 900)
      return () => clearTimeout(t)
    }
  }, [scopeSize])

  const SCOPE_URL = 'https://www.fda.gov/drugs/guidances-drugs/product-specific-guidances-generic-drug-development'
  // FDA's own announcement page for each new batch of PSGs — the right destination for
  // "current to <date>", where the question behind the click is "what has FDA published
  // since?", not "what is a PSG?".
  const RELEASE_URL = 'https://www.fda.gov/drugs/drug-alerts-and-statements/fda-publishes-new-batch-product-specific-guidances-facilitate-generic-drug-development'

  function resetChat() {
    abortRef.current?.abort()
    clearTimeout(stallTimer.current)
    setMessages([]); setRefs([]); setExtRefs([]); refsByRld.current = new Map()
    sessionId.current = null; setNotice(''); setCanRetry(false); setBusy(false)
    setDoc(null)                       // a new chat starts without the document (N7)
  }
  // ---- this visit's chats (8.18.1; owner, 2026-11-28) -----------------------------------------
  // A finished turn keeps the chat in History; opening one puts it back as it was (the server may
  // still hold its session; if not, a follow-up starts a fresh one). The document is not kept.
  useEffect(() => {
    if (busy || !messages.length) return
    const first = messages.find(m => m.role === 'user')
    const snap = {
      id: chatId.current, title: String(first?.text || 'Chat').slice(0, 90), at: Date.now(),
      messages: messages.map(m => ({ ...m, fresh: false, streaming: false, status: null })),
      refs, extRefs, rbr: [...refsByRld.current.entries()], sid: sessionId.current,
      docName: doc?.name || null,
    }
    setHistory(h => [snap, ...h.filter(x => x.id !== snap.id)].slice(0, HIST_MAX))
  }, [busy, messages.length])   // eslint-disable-line react-hooks/exhaustive-deps
  function openChat(h) {
    if (busy) return
    resetChat(); setInput(''); setHistOpen(false)
    chatId.current = h.id
    setMessages(h.messages || []); setRefs(h.refs || []); setExtRefs(h.extRefs || [])
    refsByRld.current = new Map(h.rbr || [])
    sessionId.current = h.sid || null
    if (h.docName) setNotice(`${h.docName} is not kept with the chat: attach it again to ask about it.`)
  }
  const deleteChat = (id) => {
    setHistory(h => h.filter(x => x.id !== id))
    if (id === chatId.current) chatId.current = uid()     // the open chat is no longer saved
  }
  function newChat() {
    chatId.current = uid()
    resetChat(); setInput(''); setExSeed(s => s + 1); setHistOpen(false)
    setPanelOpen(false)            // X9: an empty chat has no sources; the first citation opens it again
  }

  // ---- an attached document (8.18.0; PILLOT9_PLAN U1, N7, N8) ----------------------------------------
  const DOC_MAX = 32 * 1024 * 1024
  const CHECK_PROMPT = 'Check this document against the FDA guidances.'
  async function uploadDoc(d) {
    const res = await fetch('/document', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId.current, name: d.name, data: d.data }),
    })
    const j = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(j.message || 'Pill-ot could not read that file.')
    sessionId.current = j.session_id
    return j
  }
  async function attachFile(file) {
    if (!file) return
    if (!/\.(pdf|docx)$/i.test(file.name)) { setNotice('Pill-ot reads PDF and Word (.docx) files.'); return }
    if (file.size > DOC_MAX) { setNotice(`That file is ${Math.round(file.size / 1e6)} MB; Pill-ot reads files up to 32 MB.`); return }
    setDocBusy(true); setNotice('')
    try {
      const data = await new Promise((ok, bad) => {
        const r = new FileReader()
        r.onload = () => ok(String(r.result).split(',')[1] || '')
        r.onerror = () => bad(new Error('The file could not be read.'))
        r.readAsDataURL(file)
      })
      const j = await uploadDoc({ name: file.name, data })
      setDoc({ name: j.name, summary: j.summary, data })
      setTimeout(() => taRef.current?.focus(), 0)
    } catch (e) {
      setNotice(e.message || 'Pill-ot could not read that file.')
    }
    setDocBusy(false)
    if (fileRef.current) fileRef.current.value = ''
  }
  async function attachExample(ex) {
    setDocPick(false); setDocBusy(true); setNotice('')
    try {
      const res = await fetch(`/examples/${ex.slug}.pdf`)
      if (!res.ok) throw new Error('The example could not be loaded.')
      const blob = await res.blob()
      const data = await new Promise((ok, bad) => {
        const r = new FileReader()
        r.onload = () => ok(String(r.result).split(',')[1] || '')
        r.onerror = () => bad(new Error('The example could not be read.'))
        r.readAsDataURL(blob)
      })
      const j = await uploadDoc({ name: `${ex.slug}.pdf`, data })
      setDoc({ name: j.name, summary: j.summary, data, example: ex })
      setDocBusy(false)
      // the check starts at once: the user picked the example to see it checked
      setTimeout(() => send(CHECK_PROMPT, `Check the fictional example: ${ex.title}`), 0)
      return
    } catch (e) {
      setNotice(e.message || 'The example could not be loaded.')
    }
    setDocBusy(false)
  }
  async function removeDoc() {
    setDoc(null)
    // X13: the document check waiting for Start ends with the document (the server drops it too)
    setMessages(m => m.map((x, i) => (i === m.length - 1 && x.ask && x.queryType === 'document'
      ? { ...x, askCancelled: 'Check cancelled: document removed' } : x)))
    if (sessionId.current) {
      fetch('/document_clear', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId.current }) }).catch(() => {})
    }
  }
  function stop() { abortRef.current?.abort() }
  // Follow the answer while the reader is at the bottom; stop the moment they scroll up to
  // read, and pick up again when they come back down. It used to jump to the bottom on
  // every chunk, which also pulled the reader away from what they were reading.
  const stickRef = useRef(true)
  const onThreadScroll = () => {
    const el = scrollRef.current
    if (el && messages.length) stickRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80
  }
  useEffect(() => {
    const el = scrollRef.current
    // The welcome is read from the top. Following its growth (config, examples arriving)
    // landed a phone on the disclaimer with the greeting scrolled away (owner, 2026-10-18).
    if (messages.length === 0) {
      if (el) el.scrollTop = 0
      stickRef.current = true
      return
    }
    if (!el || typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(() => {
      if (stickRef.current) el.scrollTop = el.scrollHeight
    })
    for (const child of el.children) ro.observe(child)
    return () => ro.disconnect()
  }, [messages.length === 0])
  useEffect(() => {
    const el = scrollRef.current
    if (el && stickRef.current && messages.length) el.scrollTop = el.scrollHeight
  }, [messages])
  // keep the cursor in the prompt line after a send finishes
  useEffect(() => {
    if (!busy && messages.length) taRef.current?.focus()
  }, [busy])

  function applySources(sources, answerText = '') {
    // An answer that cites nothing used nothing. Retrieval always returns its best
    // guesses, so a declined or clarifying reply ("that question looks incomplete")
    // would otherwise sit beside a full panel of unrelated guidances that it never
    // read — which reads as though it consulted them. References are what the answer
    // USED, not what the retriever happened to surface.
    // Matches a lone [3] AND a grouped [1, 2, 3, 4, 7, 8]. The first version tested
    // /\[\d+\]/ only, so a grouped citation read as "cites nothing" and suppressed the
    // whole reference panel — the answer then rendered its markers as dead plain text.
    if (sources.length && !/\[\s*\d+(?:\s*,\s*\d+)*\s*\]/.test(expandCiteRanges(answerText))) return
    // Numbers only for what the answer cites; the rest read, greyed (numbering.js).
    const { l2g, added, promoted } =
      numberSources(refsByRld.current, sources, expandCiteRanges(answerText))
    if (added.length || promoted.size) setRefs(prev => [
      ...prev.map(r => (promoted.has(r.rld) ? { ...r, n: promoted.get(r.rld), used: true } : r)),
      ...added])
    setMessages(m => {
      const c = [...m]; const i = c.length - 1
      if (c[i]?.role === 'assistant') c[i] = { ...c[i], l2g }
      return c
    })
  }

  // `shown`: what the thread displays for this turn when it differs from what is sent -
  // a reply button sends "2" (what the parser reads) and shows "cascade impactor".
  // Item 4 (Q3): "Change the points" puts its prefix in the composer; the message then
  // redraws the plan, where a plain typed reply answers the open questions.
  function startEdit(prefix) {
    setInput(`${prefix} `)
    setTimeout(() => taRef.current?.focus(), 0)
  }

  async function send(textArg, shown, resent) {
    let text = (textArg ?? input).trim()
    // a document and an empty box: Send asks for the check (U1)
    if (!text && doc && textArg == null) { text = CHECK_PROMPT; shown = shown || 'Check this document' }
    if (!text || busy) return
    stickRef.current = true            // a new question always follows its answer

    lastPrompt.current = text
    setCanRetry(false)
    setInput(''); setNotice(''); setScopeMenu(false); setPickerFor(null)
    if (taRef.current) taRef.current.style.height = 'auto'
    setMessages(m => [...m,
      { role: 'user', text: shown || text },
      { role: 'assistant', text: '', l2g: null, streaming: true, fresh: true, startedAt: Date.now(),
        scope: scopeSig }])
    setBusy(true)
    const ac = new AbortController()
    abortRef.current = ac
    timedOut.current = false
    let ok = true
    const armStall = () => {
      clearTimeout(stallTimer.current)
      stallTimer.current = setTimeout(() => { timedOut.current = true; ac.abort() }, STALL_MS)
    }
    armStall()
    // Keep whatever streamed. NEVER delete the bubble: an empty one used to be popped, so
    // a turn that failed left the question sitting in the thread with no answer and no
    // trace — indistinguishable from a feature that does not exist, which is exactly how a
    // tester read it on 2026-08-31. A failed turn now says so, in the thread, where the
    // question is.
    const endBubble = (msg) => setMessages(m => { const c = [...m]; const i = c.length - 1
      if (c[i]?.role === 'assistant') {
        c[i] = { ...c[i], streaming: false, status: null,
                 failed: !c[i].text || undefined,
                 text: c[i].text || msg || '' }
      }
      return c })
    const fail = (msg) => { ok = false; setNotice(msg); setCanRetry(true); endBubble(msg) }
    let sawDone = false
    let missingDoc = false
    let answerText = ''        // local mirror of the stream, for the citation check below
    const t0 = performance.now()
    try {
      const res = await fetch('/chat', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        signal: ac.signal,
        // `scope` present -> the backend confines the answer to exactly these documents
        // and never reaches outside them. Absent/empty -> unchanged whole-corpus behaviour.
        body: JSON.stringify({
          message: text,
          session_id: sessionId.current,
          user_token: userToken.current,
          scope: L.scopeKeys.length ? L.scopeKeys : undefined,
          option: answerOption?.id,
          corpus: L.scopeKeys.length ? undefined : source,
          issuers: L.scopeKeys.length || source === 'psg' || issuers.length > 1 ? undefined : issuers,
          research: research && !L.scopeKeys.length ? true : undefined,
          document: doc ? doc.name : undefined,
        }),
      })
      if (res.status === 429 || res.status === 503) {
        const j = await res.json().catch(() => ({}))
        setNotice(j.message || 'Preview limit reached.')
        setMessages(m => m.slice(0, -1))   // drop the empty assistant bubble
        clearTimeout(stallTimer.current)
        setBusy(false); return
      }
      // A non-OK response (e.g. the backend restarting) would otherwise read as an empty
      // stream and leave the bubble spinning forever.
      if (!res.ok) {
        fail('Something went wrong — please try again.')
        clearTimeout(stallTimer.current); setBusy(false); return
      }
      const reader = res.body.getReader()
      const dec = new TextDecoder()
      let buf = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buf += dec.decode(value, { stream: true })
        let idx
        while ((idx = buf.indexOf('\n\n')) >= 0) {
          const block = buf.slice(0, idx); buf = buf.slice(idx + 2)
          const line = block.split('\n').find(l => l.startsWith('data: '))
          if (!line) continue
          let ev; try { ev = JSON.parse(line.slice(6)) } catch { continue }
          if (ev.type === 'session') sessionId.current = ev.session_id
          // the server no longer has this chat's document (idle timeout, restart): send it again and
          // ask once more (N7); the turn was not counted
          else if (ev.type === 'document_missing') missingDoc = true
          // Record what the engine did with this turn, so the export can
          // attribute the answer to a model and a routing path.
          else if (ev.type === 'meta') {
            setMessages(m => { const c = [...m]; const i = c.length - 1
              if (c[i]?.role === 'assistant') {
                c[i] = { ...c[i], model: ev.model, option: ev.option, queryType: ev.query_type,
                         scopeSize: ev.scope_size }
              }
              return c })
          }
          // What the server is doing, while it is doing it. Two jobs: it tells the reader
          // a long turn is alive (a scoped read of 30 guidances is 43-52s to the first
          // token, and a blank spinner for that long reads as broken), and it re-arms the
          // stall clock so a slow turn is no longer mistaken for a dead one.
          // Invisible. Forwarded from the model's own stream so the stall clock measures
          // whether the API is ALIVE, not whether it has started writing — the gap before
          // the first word is 43-77s on a big scoped read and would otherwise look dead.
          else if (ev.type === 'heartbeat') armStall()
          // 8.18.1 (X7): Research's points as a checklist, ticked off as each is done
          else if (ev.type === 'points') {
            armStall()
            setMessages(m => { const c = [...m]; const i = c.length - 1
              if (c[i]?.role === 'assistant') c[i] = { ...c[i], points: ev.points || [] }
              return c })
          }
          else if (ev.type === 'point_done') {
            armStall()
            const ns = new Set(ev.ns || [])
            setMessages(m => { const c = [...m]; const i = c.length - 1
              if (c[i]?.role === 'assistant' && c[i].points) {
                c[i] = { ...c[i], points: c[i].points.map(p => (ns.has(p.n) ? { ...p, done: true } : p)) }
              }
              return c })
          }
          else if (ev.type === 'progress') {
            armStall()
            setMessages(m => { const c = [...m]; const i = c.length - 1
              if (c[i]?.role === 'assistant') c[i] = { ...c[i], status: ev.text }
              return c })
          }
          else if (ev.type === 'token') {
            armStall()          // progress arrived — restart the stall clock
            answerText += ev.text
            // The status line is scaffolding for the wait — once real text arrives it has
            // done its job and would only compete with the answer.
            setMessages(m => { const c = [...m]; const i = c.length - 1; c[i] = { ...c[i], text: c[i].text + ev.text, status: null }; return c })
          }
          else if (ev.type === 'replace') {
            // RAG-26: a "not stated" claim was checked against the full guidance and found
            // stated; the answer was written again and replaces the one shown (owner, 2026-11-16)
            armStall()
            answerText = ev.text
            setMessages(m => { const c = [...m]; const i = c.length - 1
              if (c[i]?.role === 'assistant') c[i] = { ...c[i], text: ev.text, status: null }
              return c })
          }
          else if (ev.type === 'sources') applySources(ev.sources, answerText)
          // How the corpus was cut to the answer's set - shown while the answer is written.
          else if (ev.type === 'funnel') {
            armStall()
            setMessages(m => { const c = [...m]; const i = c.length - 1
              if (c[i]?.role === 'assistant') c[i] = { ...c[i], funnel: ev.steps || [] }
              return c })
          }
          // Orange Book facts for the product(s) the answer is about (shown under it).
          else if (ev.type === 'facts') {
            setMessages(m => { const c = [...m]; const i = c.length - 1
              if (c[i]?.role === 'assistant') c[i] = { ...c[i], facts: ev }
              return c })
          }
          // Follow-up questions offered under the answer.
          else if (ev.type === 'next') {
            setMessages(m => { const c = [...m]; const i = c.length - 1
              if (c[i]?.role === 'assistant') c[i] = { ...c[i], next: ev.questions || [] }
              return c })
          }
          // A question Pill-ot asked, with its answers as buttons.
          else if (ev.type === 'choices') {
            setMessages(m => { const c = [...m]; const i = c.length - 1
              if (c[i]?.role === 'assistant') c[i] = { ...c[i], choices: ev.options || [], choicesAsk: !!ev.ask }
              return c })
          }
          // Item 4: Pill-ot's questions in one box, and a proposed next step in its own box.
          else if (ev.type === 'ask' || ev.type === 'offer') {
            setMessages(m => { const c = [...m]; const i = c.length - 1
              if (c[i]?.role === 'assistant') c[i] = { ...c[i], [ev.type]: ev }
              return c })
          }
          else if (ev.type === 'external_refs') {
            // The server assigns the letter and says whether the answer actually used
            // it. Re-deriving either here is how the panel and the prose drift apart.
            setExtRefs(prev => {
              const byUrl = new Map(prev.map(r => [r.url, r]))
              for (const r of ev.refs || []) {
                const had = byUrl.get(r.url)
                // The NEWER ref wins on every field. Spreading `had` last kept the
                // earlier turn's label and letter: a document skipped on turn 3 and
                // then actually read on turn 4 stayed labelled "not read" and kept
                // letter `undefined`, so the [a] the answer wrote had nothing to
                // link to. Only `used` and `letter` survive from the old entry, and
                // only as a fallback — a document cited earlier in the session stays
                // lit once a later turn stops attaching it.
                byUrl.set(r.url, had
                  ? { ...had, ...r,
                      used: r.used || had.used,
                      letter: r.letter || had.letter }
                  : r)
              }
              return [...byUrl.values()]
            })
          }
          // An enumerated answer knows exactly which guidances it is about, so the
          // question itself can become a working set.
          else if (ev.type === 'result_set') {
            setMessages(m => {
              const c = [...m]; const i = c.length - 1
              if (c[i]?.role === 'assistant') {
                c[i] = { ...c[i],
                         resultSet: { keys: ev.keys, label: ev.label, terms: ev.terms || [] } }
              }
              return c
            })
          }
          // More guidances mention the subject than the answer draws on: say so, and offer
          // the whole list (owner, 2026-10-17 — "if there are more hits, I want to know").
          else if (ev.type === 'coverage') {
            setMessages(m => {
              const c = [...m]; const i = c.length - 1
              if (c[i]?.role === 'assistant') c[i] = { ...c[i], coverage: ev }
              return c
            })
          }
          else if (ev.type === 'error') {
            ok = false
            setMessages(m => { const c = [...m]; const i = c.length - 1; c[i] = { ...c[i], text: ev.message }; return c })
          }
          else if (ev.type === 'done') {
            sawDone = true
            const secs = (performance.now() - t0) / 1000
            setMessages(m => { const c = [...m]; const i = c.length - 1
              c[i] = { ...c[i], streaming: false, seconds: secs }; return c })
          }
        }
      }
      // Stream ended without a 'done' event — the answer was cut short.
      if (!sawDone) fail('The answer didn’t finish — please try again.')
    } catch (e) {
      if (e.name === 'AbortError' && timedOut.current) {
        fail('That took too long — please try again.')
      } else if (e.name === 'AbortError') {
        ok = false; endBubble()          // user pressed Stop
      } else {
        fail('Connection problem — please try again.')
      }
    }
    clearTimeout(stallTimer.current)
    abortRef.current = null
    setBusy(false)
    if (missingDoc && doc && !resent) {
      setMessages(m => m.slice(0, -2))             // the question is asked again below
      try {
        await uploadDoc(doc)
        setTimeout(() => send(text, shown, true), 0)
      } catch (e) {
        setNotice('Your document has to be attached again: ' + (e.message || ''))
        setDoc(null)
      }
    }
  }

  function onKey(e) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() }
  }
  function autosize(e) {
    setInput(e.target.value)
    e.target.style.height = 'auto'
    e.target.style.height = Math.min(e.target.scrollHeight, 160) + 'px'
  }

  const empty = messages.length === 0
  // a once-a-second redraw while a turn runs, for the elapsed time beside Research's checklist (X7)
  const [, setTick] = useState(0)
  useEffect(() => {
    if (!busy) return undefined
    const t = setInterval(() => setTick(x => x + 1), 1000)
    return () => clearInterval(t)
  }, [busy])
  const elapsed = (t0) => {
    const s = Math.max(0, Math.round((Date.now() - (t0 || Date.now())) / 1000))
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
  }
  // X2: what the Sources chip says; highlighted whenever it is not the whole corpus
  const srcChip = L.scopeKeys.length
    ? { text: `Within ${L.scopeKeys.length} selected`, on: true }
    : source === 'psg' ? { text: 'Sources: PSGs only', on: true }
    : source === 'general'
      ? { text: `Sources: General guidances${issuers.length === 1 ? ` (${issuers[0]})` : ''}`, on: true }
    : issuers.length === 1 ? { text: `Sources: PSGs + ${issuers[0]}`, on: true }
    : { text: 'Sources: All', on: false }
  const fmtTime = (ms) => { try { return new Date(ms).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) } catch { return '' } }

  return (
    <div className="app">
      {stale && (
        <div className="stale-bar" role="status">
          This page is running an older version ({__BUILD_VERSION__}) than the server
          ({stale}), so the figures it shows may be out of date.
          <button onClick={() => window.location.replace(
            `${window.location.pathname}?v=${encodeURIComponent(stale)}&r=${Date.now()}`)}>
            Load the current version
          </button>
        </div>
      )}
      <header className="topbar">
        <div className="brand">
          {/* Shared with Pill-ot Stats (owner, 2026-11-10): "Pill-ot" in the text colour, the
              product word in the brand teal. */}
          Pill&#8209;ot <span className="brand-product">Knows</span>
          <span className="subtitle">Regulatory assistant for generic drugs</span>
        </div>
        {/* Below 760px the two panels are reached from the header. They sit on the SIDE
            they open from, mirroring the desktop layout, and are deliberately not styled
            as buttons: they are places, while New chat / ? / theme are commands. */}
        <button className="edge-tab left only-narrow"
          aria-expanded={railOpen}
          onClick={() => (railOpen ? setRailOpen(false) : openRail())}>
          <span className="tab-caret">‹</span>
          Lists
          {L.lists.length > 0 && <span className="tab-count">{L.lists.length}</span>}
        </button>
        {/* X9: there only once a chat has sources */}
        {refs.length + extRefs.length > 0 && (
          <button className="edge-tab right only-narrow"
            aria-expanded={panelOpen}
            onClick={() => (panelOpen ? setPanelOpen(false) : openRefs())}>
            Sources
            <span className="tab-count">{nCited || refs.length + extRefs.length}</span>
            <span className="tab-caret">›</span>
          </button>
        )}

        {/* 8.18.1 (owner, 2026-11-28, X5): History and New chat on the bar; everything else in ⋯,
            each with its label - the phone showed five unlabelled icons. */}
        <div className="actions">
          <div className="hist-wrap">
            <button type="button" className="icon-btn hist-btn" aria-expanded={histOpen}
              aria-haspopup="dialog" title="Chats from this visit"
              onClick={() => { setHistOpen(o => !o); setSettingsOpen(false) }}>
              <span className="btn-text-keep">History</span>
              {history.length > 0 && <span className="hist-n">{history.length}</span>}
            </button>
            {histOpen && (
              <div className="hist-pop" role="dialog" aria-label="Chats from this visit">
                <div className="menu-head">This visit</div>
                {history.length === 0
                  ? <p className="hist-empty">No chats yet. Each chat you have appears here until you close the tab.</p>
                  : (
                    <ul className="hist-list">
                      {history.map(h => (
                        <li key={h.id} className={h.id === chatId.current && messages.length ? 'on' : ''}>
                          <button type="button" className="hist-open" disabled={busy}
                            onClick={() => openChat(h)}>
                            <span className="hist-title">{h.title}</span>
                            <span className="hist-time">{fmtTime(h.at)}</span>
                          </button>
                          <button type="button" className="hist-del" aria-label={`Delete “${h.title}”`}
                            title="Delete this chat" onClick={() => deleteChat(h.id)}>×</button>
                        </li>
                      ))}
                    </ul>
                  )}
                <p className="hist-note">Kept in this tab only, never on a server; gone when you close the tab.</p>
                {history.length > 0 && (
                  <button type="button" className="hist-clear" onClick={() => { setHistory([]); chatId.current = uid() }}>
                    Delete all</button>
                )}
              </div>
            )}
          </div>
          {/* New chat is the only filled control in the bar: the one people reach for most. */}
          <button className="icon-btn primary" onClick={newChat}
            title="Start a new chat"><span aria-hidden="true">+</span>
            <span className="btn-text-keep">New chat</span></button>
          <div className="settings-wrap">
            <button type="button" className="icon-btn more-btn"
              aria-expanded={settingsOpen} aria-haspopup="menu" aria-label="More"
              title="Answering model, export, light/dark, help, Pill-ot Stats"
              onClick={() => { setSettingsOpen(o => !o); setHistOpen(false) }}>⋯</button>
            {settingsOpen && (
              <div className="settings-pop more-menu" role="menu" aria-label="More">
                {options.length > 0 && (
                  <div className="setting">
                    <span className="menu-head" id="answer-option-label">Answering model</span>
                    {/* Cards, not a <select>: a native dropdown does not reliably show hover
                        text on its options, and the exact models are written on each card. */}
                    <div className="option-cards" role="radiogroup" aria-labelledby="answer-option-label">
                      {options.map(o => (
                        <label key={o.id} title={o.models}
                          className={'option-card' + (answerOption?.id === o.id ? ' on' : '')}>
                          <input type="radio" name="answer-option" value={o.id}
                            id={'answer-option-' + o.id}
                            checked={answerOption?.id === o.id}
                            onChange={() => { setOptionPref(o.id)
                              try { localStorage.setItem('pillot_option', o.id) } catch {} }} />
                          <span className="option-text">
                            <span className="option-name">{o.plain || o.label}
                              {o.plain && <span className="option-sub"> ({o.label})</span>}
                              {o.default && <span className="option-default">default</span>}
                            </span>
                            <span className="option-blurb">{o.blurb}</span>
                          </span>
                        </label>
                      ))}
                    </div>
                  </div>
                )}
                <div className="menu-items">
                  <button type="button" role="menuitem" disabled={!messages.length}
                    onClick={() => { setSettingsOpen(false); downloadTranscript({
                      messages, cfg, modelPref: answerOption?.label || 'server default', refs,
                      extRefs, scopeSize: L.scopeKeys.length }) }}>
                    Export this chat <span className="menu-sub">Markdown file</span></button>
                  <button type="button" role="menuitem"
                    onClick={() => setTheme(t => (t === 'dark' ? 'light' : 'dark'))}>
                    {theme === 'dark' ? 'Light mode' : 'Dark mode'}</button>
                  <button type="button" role="menuitem"
                    onClick={() => { setSettingsOpen(false); setTipsFocus(null); setTipsOpen(true) }}>
                    Help <span className="menu-sub">getting the best answers</span></button>
                </div>
                {/* The product switch (owner, 2026-11-10), kept in the menu but shown as the other
                    Pill-ot TOOL, in its own section and the brand's colours, not as a setting
                    (owner, 2026-11-28). A cited PSG card also opens Stats. */}
                <div className="menu-tools">
                  <span className="menu-head">Also from Pill-ot</span>
                  <a role="menuitem" href="https://stats.pill-ot.com/" target="_blank" rel="noopener noreferrer"
                    className="tool-card">
                    <span className="tool-card-name">Pill&#8209;ot <b>Stats</b> ↗</span>
                    <span className="tool-card-sub">Bioequivalence statistics: run a PSG's studies with
                      FDA's methods, with a report a checker can redo</span>
                  </a>
                </div>
              </div>
            )}
          </div>
        </div>
      </header>

      {tipsOpen && <Tips askTips={cfg.tips || []} focus={tipsFocus} onClose={() => setTipsOpen(false)} />}

      <div className="main">
        {/* Only rendered while a panel floats over the conversation (below 1100px); CSS
            hides it above that, where the panels are part of the layout. */}
        {(railOpen || panelOpen) && (
          <button className="panel-backdrop" aria-label="Close panel"
            onClick={() => { setRailOpen(false); setPanelOpen(false) }} />
        )}

        {/* Collapsed rail: a narrow strip that stays on screen rather than vanishing.
            The pattern is VS Code's activity bar / Linear's sidebar — the panel keeps a
            visible edge you can point at, and the control that opens it lives ON that
            edge, not in a far-away toolbar. A panel that disappears completely leaves no
            trace of where it went. */}
        {!railOpen && (
          <button className="edge-strip left" onClick={openRail}
            title="Show lists" aria-label="Show lists">
            <span className="strip-chev">›</span>
            <span className="strip-label">Search &amp; lists</span>
            {L.lists.length > 0 && <span className="strip-badge">{L.lists.length}</span>}
          </button>
        )}

        <aside className={`rail tab-${railTab} ${railOpen ? 'open' : ''} ${railDrag.dragging ? 'is-dragging' : ''}`}
          style={{ width: railW.size,
                   ...(railDrag.dy ? { transform: `translateY(${railDrag.dy}px)` } : null) }}>
          <div className="sheet-grab only-narrow" role="button" tabIndex={0}
            aria-label="Drag down to close, or press Enter"
            onPointerDown={railDrag.onPointerDown}
            onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') setRailOpen(false) }} />
          {/* The whole row collapses the panel, not just the chevron. A 20px glyph was
              the only target on a full-width header that reads as one object — the
              chevron is now decoration ON the control rather than the control itself. */}
          <button className="rail-head panel-head" onClick={() => setRailOpen(false)}
            title="Collapse panel" aria-label="Collapse search and lists">
            <span>Search &amp; lists</span>
            <span className="panel-collapse" aria-hidden="true">‹</span>
          </button>
          <div className="rail-tabs doc-type-seg only-narrow" role="tablist" aria-label="Search or lists">
            {[['search', 'Search', null], ['lists', 'Lists', L.lists.length || null]].map(([v, l, n]) => (
              <button key={v} type="button" role="tab" aria-selected={railTab === v}
                className={`seg ${railTab === v ? 'on' : ''}`} onClick={() => pickRailTab(v)}>
                {l}{n ? <> <b>{n}</b></> : null}
              </button>
            ))}
          </div>
          {railNote && railTab === 'search' &&
            <p className="rail-note only-narrow" role="status">{railNote}</p>}
          <Search
            psgs={corpus?.psgs} lists={L.lists} listsHolding={L.listsHolding}
            corpusError={corpusError} onRetryCorpus={() => setCorpusAttempt(n => n + 1)}
            collapsed={zoneCollapsed === 'search'}
            onToggleZone={() => setZoneCollapsed(z => (z === 'search' ? null : 'search'))}
            picked={picked} togglePick={togglePick} pickMany={pickMany}
            clearPicked={clearPicked}
            onAddMany={(id, keys) => L.addManyToList(id, keys)}
            onAdd={(id, key, passage) => L.addToList(id, key, passage)}
            onRemove={(id, key) => L.removeFromList(id, key)}
            onCreate={(n, p) => L.createList(n, p)} />
          {/* Drag to trade search space for list space; double-click restores the default. */}
          <div className="split-handle" onPointerDown={listsH.onPointerDown}
            onDoubleClick={listsH.reset} role="separator" aria-orientation="horizontal"
            title="Drag to resize · double-click to reset" />
          <Lists
            lists={L.lists} byKey={byKey}
            height={zoneCollapsed === null ? listsH.size : undefined}
            isSelected={L.isSelected} listSelectedCount={L.listSelectedCount}
            listsHolding={L.listsHolding}
            toggleSelected={L.toggleSelected} setListSelected={L.setListSelected}
            createList={L.createList} addManyToList={L.addManyToList}
            renameList={L.renameList} deleteList={L.deleteList}
            removeFromList={L.removeFromList}
            collapsed={zoneCollapsed === 'lists'}
            onToggleZone={() => setZoneCollapsed(z => (z === 'lists' ? null : 'lists'))}
            onNewList={() => setPickerFor('__new__')} />
          {pickerFor === '__new__' && (
            <div className="picker-host">
              <ListPicker psgKey="" lists={[]} listsHolding={() => []}
                onAdd={() => {}} onRemove={() => {}}
                onCreate={(n, p) => { const id = L.createList(n, p); setPickerFor(null); return id }}
                onClose={() => setPickerFor(null)} />
            </div>
          )}
          <div className="edge-handle right" onPointerDown={railW.onPointerDown}
            onDoubleClick={railW.reset} role="separator" aria-orientation="vertical"
            title="Drag to resize · double-click to reset" />
        </aside>

        <section className="chat">
          <div className="scroll" ref={scrollRef} onScroll={onThreadScroll}>
            {empty ? (
              <div className="welcome">
                <h1 className="welcome-title">Ask about the regulatory requirements for a generic drug</h1>
                {/* 8.18.1 (X4): the corpus said once, here; answers cite every source */}
                <p className="sub">From{' '}
                  <a href={SCOPE_URL} target="_blank" rel="noreferrer" className="psg-word">
                    {cfg.corpus.psgs.toLocaleString()} FDA product-specific guidances</a>{' '}and{' '}
                  <b className="gen-word">{cfg.corpus.guidances} general guidances{cfg.corpus.guidances_ich ? ` (${cfg.corpus.guidances_ich} ICH)` : ''}</b>,
                  current to FDA's{' '}
                  <a href={RELEASE_URL} target="_blank" rel="noreferrer">
                    {fmtRelease(cfg.corpus.fda_release)} release ↗
                  </a>. Every answer cites its sources.</p>
                <div className={`examples${research && !L.scopeKeys.length ? ' research' : ''}`}>
                  {(research && !L.scopeKeys.length ? researchPicks : welcomeExamples).map((ex, i) => {
                    const label = typeof ex === 'string' ? null : ex.label
                    const prompt = typeof ex === 'string' ? ex : ex.prompt
                    const attach = ex?.action === 'attach'
                    return (
                      <button key={i} className={`ex${attach ? ' ex-doc' : ''}`} disabled={attach && (busy || docBusy)}
                        aria-expanded={attach ? docPick : undefined}
                        onClick={() => (attach ? setDocPick(p => !p) : send(prompt))}>
                        {label && <span className={`ex-label ${ex.kind || ''}`}>{label}</span>}
                        <span className="ex-prompt">{attach && <span aria-hidden="true">+ </span>}{prompt}</span>
                      </button>
                    )
                  })}
                </div>
                {docPick && (
                  <div className="doc-pick" role="dialog" aria-label="Check a document">
                    <button type="button" className="doc-pick-own" disabled={busy || docBusy}
                      onClick={() => { setDocPick(false); fileRef.current?.click() }}>
                      <b>Attach your own document</b><span>PDF or Word (.docx), up to 32 MB</span>
                    </button>
                    <div className="doc-pick-head">Or try a fictional example: {EXAMPLE_PACKAGE}</div>
                    {EXAMPLE_DOCS.map(ex => (
                      <div key={ex.slug} className="doc-pick-ex">
                        <div className="doc-pick-text">
                          <b>{ex.title}</b> <span className="doc-pick-tag">Fictional example</span>
                          <span className="doc-pick-desc">{ex.desc} · {ex.pages} pages</span>
                        </div>
                        <div className="doc-pick-actions">
                          <a href={`/examples/${ex.slug}.pdf`} target="_blank" rel="noreferrer">View PDF</a>
                          <button type="button" disabled={busy || docBusy} onClick={() => attachExample(ex)}>
                            Check this example</button>
                        </div>
                      </div>
                    ))}
                    <p className="doc-pick-note">The example is made up for Pill-ot: the sponsor, laboratory and batches are
                      invented, FDA's requirements are real, and each protocol has a few deliberate gaps for the check to find.</p>
                  </div>
                )}
              </div>
            ) : (
              <div className="thread">
                {messages.map((m, i) => (
                  <div key={i} className={`msg ${m.role}`}>
                    <div className="bubble">
                      {m.role === 'assistant' && m.funnel?.length > 1 && (
                        <Funnel steps={m.funnel} animate={!!m.fresh} />
                      )}
                      {m.role === 'assistant'
                        ? (m.text
                            ? (m.failed
                                ? <p className="turn-failed">{m.text}</p>
                                : <Answer text={m.text} l2g={m.l2g} streaming={!!m.streaming} animate={!!m.fresh}
                                          extLetters={extRefs.filter(r => r.used !== false)
                                                              .map(r => r.letter)}>
                                    {!m.streaming && m.facts && <FactsCard facts={m.facts} />}
                                    {!m.streaming && m.ask && (
                                      <AskBox ask={m.ask} active={i === messages.length - 1 && !busy}
                                        past={i < messages.length - 1} cancelled={m.askCancelled || ''}
                                        onSend={send} onEdit={startEdit} />
                                    )}
                                    {!m.streaming && m.offer && (
                                      <OfferBox offer={m.offer} active={i === messages.length - 1 && !busy} onSend={send} />
                                    )}
                                    {i === messages.length - 1 && !busy && m.choices?.length > 0 && m.choicesAsk && (
                                      <AskChoices choices={m.choices} onSend={send} />
                                    )}
                                    {i === messages.length - 1 && !busy && m.choices?.length > 0 && !m.choicesAsk && (
                                      <div className="choices" role="group" aria-label="Reply options">
                                        {m.choices.map((c, k) => (
                                          <button key={k} className="choice"
                                            onClick={() => send(c.reply, c.label)}>{c.label}</button>
                                        ))}
                                      </div>
                                    )}
                                    {i === messages.length - 1 && !busy && m.next?.length > 0 && (m.scope || '') === scopeSig && (
                                      <div className="next-qs" role="group" aria-label="Ask next">
                                        {m.next.map((q, k) => (
                                          <button key={k} className="next-q" onClick={() => send(q)}>{q}</button>
                                        ))}
                                      </div>
                                    )}
                                    {/* X8: one row of actions under every answer */}
                                    {!m.streaming && (
                                      <div className="answer-actions">
                                        <button className="copy" title="Copy this answer"
                                          onClick={() => navigator.clipboard?.writeText(m.text).catch(() => {})}>Copy</button>
                                        <button className="copy" title="Download this chat as a Markdown file"
                                          onClick={() => downloadTranscript({
                                            messages, cfg, modelPref: answerOption?.label || 'server default', refs,
                                            extRefs, scopeSize: L.scopeKeys.length })}>Export</button>
                                      </div>
                                    )}
                                    {m.resultSet?.keys?.length > 0 && (
                                      <div className="result-set">
                                        <div className="rs-actions">
                                          <button className="add-btn"
                                            onClick={() => setPickerFor(pickerFor === `rs${i}` ? null : `rs${i}`)}>
                                            Add these {m.resultSet.keys.length} to a list
                                          </button>
                                          <button className="add-btn quiet" aria-expanded={tableFor === i}
                                            onClick={() => setTableFor(tableFor === i ? null : i)}>
                                            {tableFor === i ? 'Hide table' : `Show all ${m.resultSet.keys.length} as a table`}
                                          </button>
                                        </div>
                                        {pickerFor === `rs${i}` && (
                                          <ListPicker psgKey="" lists={L.lists} listsHolding={() => []}
                                            onAdd={(id) => {
                                              L.addManyToList(id, m.resultSet.keys, m.resultSet.terms)
                                              setPickerFor(null)
                                            }}
                                            onRemove={() => {}}
                                            onCreate={(n, p) => {
                                              const id = L.createList(n, p || m.resultSet.label)
                                              L.addManyToList(id, m.resultSet.keys, m.resultSet.terms)
                                              return id
                                            }}
                                            onClose={() => setPickerFor(null)} />
                                        )}
                                        {tableFor === i && <ResultTable keys={m.resultSet.keys} byKey={byKey} />}
                                      </div>
                                    )}
                                    {m.coverage && !m.streaming && (
                                      <div className="result-set coverage">
                                        {m.coverage.n > 0 && (
                                          <p className="cov-line">
                                            <b>{m.coverage.term.charAt(0).toUpperCase() + m.coverage.term.slice(1)}</b>
                                            {` is mentioned in ${m.coverage.n} PSG${m.coverage.n === 1 ? '' : 's'}. `}
                                            {`This answer draws on ${m.coverage.used}.`}
                                          </p>
                                        )}
                                        {m.coverage.n > 0 && (
                                          <div className="rs-actions">
                                            <button className="add-btn quiet" aria-expanded={covFor === i}
                                              onClick={() => setCovFor(covFor === i ? null : i)}>
                                              {covFor === i ? 'Hide list' : `Show all ${m.coverage.n}`}
                                            </button>
                                            <button className="add-btn"
                                              onClick={() => setPickerFor(pickerFor === `cv${i}` ? null : `cv${i}`)}>
                                              Add these {m.coverage.n} to a list
                                            </button>
                                            {m.coverage.n >= 2 && (
                                              <button className="next-q" onClick={() => send(m.coverage.compare)}>
                                                Compare across all {m.coverage.n}
                                              </button>
                                            )}
                                          </div>
                                        )}
                                        {pickerFor === `cv${i}` && (
                                          <ListPicker psgKey="" lists={L.lists} listsHolding={() => []}
                                            onAdd={(id) => {
                                              L.addManyToList(id, m.coverage.keys, [m.coverage.term])
                                              setPickerFor(null)
                                            }}
                                            onRemove={() => {}}
                                            onCreate={(n, p) => {
                                              const id = L.createList(n, p || `Mention ${m.coverage.term}`)
                                              L.addManyToList(id, m.coverage.keys, [m.coverage.term])
                                              return id
                                            }}
                                            onClose={() => setPickerFor(null)} />
                                        )}
                                        {covFor === i && (
                                          <ResultTable keys={m.coverage.keys} byKey={byKey}
                                            snippets={m.coverage.snippets} />
                                        )}
                                        {m.coverage.guidances?.length > 0 && (
                                          <p className="cov-g">
                                            {`Also discussed in ${m.coverage.guidances.length} general guidance${m.coverage.guidances.length === 1 ? '' : 's'}: `}
                                            {m.coverage.guidances.map((g, j) => (
                                              <span key={g.url}>{j > 0 && '; '}
                                                <a href={g.url} target="_blank" rel="noreferrer">{g.title}</a>
                                              </span>
                                            ))}
                                          </p>
                                        )}
                                      </div>
                                    )}
                                  </Answer>)
                            : <span className="thinking"><i></i><i></i><i></i></span>)
                        : m.text}
                      {/* What the server is doing, shown beside the dots while we wait.
                          Cleared the moment real text arrives. A step after the text (the
                          "not stated" check, RAG-26; adding a missing product) shows below it
                          until the turn ends, so the wait does not look like nothing. */}
                      {m.role === 'assistant' && m.streaming && m.status && (
                        <span className={m.text ? 'status status-after' : 'status'}>{m.status}</span>
                      )}
                      {/* X7: Research's points, ticked off as each is done, with the time so far */}
                      {m.role === 'assistant' && m.streaming && m.points?.length > 0 && !m.text && (
                        <div className="point-check" role="status" aria-label="Research progress">
                          <div className="point-check-head">
                            {m.points.filter(p => p.done).length} of {m.points.length} points done
                            <span className="point-time">{elapsed(m.startedAt)}</span>
                          </div>
                          <ol>
                            {m.points.map(p => (
                              <li key={p.n} className={p.done ? 'done' : 'running'}>
                                <span className="pc-mark" aria-hidden="true">{p.done ? '✓' : ''}</span>
                                <span className="pc-title">{p.title}</span>
                              </li>
                            ))}
                          </ol>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {notice && (
            <div className="notice">
              {notice}
              {canRetry && (
                <button className="notice-retry" onClick={() => send(lastPrompt.current)}>
                  Send it again
                </button>
              )}
            </div>
          )}


          {/* Scope must be visible WHERE YOU TYPE, not only where you selected it.
              Selection is implicit state, and implicit state gets forgotten — select
              three, scroll, come back ten minutes later. An unseen carried set is
              exactly how one conversation answered "viscosity" with both 8 and 256,
              each presented as exhaustive. This line is the fix, and it is also where
              scope gets cleared. */}
          {/* Two objects, because they are two different things: a STATUS (what the next
              question will be asked against) and an ACTION (change it). Sharing one pill
              made the action read as part of the sentence rather than as something you
              could press. The action also borrows the rail's exact words — "Ask within" —
              so the same idea isn't called two names in two places. */}
          {/* 8.18.1 (X2): "Answer from", "Guidances from" and "or a list" live in the Sources chip
              in the question box. A selected list still shows its own line here, where you type -
              the reason above stands: an unseen carried set is how "viscosity" got two answers. */}
          {L.scopeKeys.length > 0 && (
            <div className="scope-bar">
              <div className={`scope-line is-scoped ${scopeFlash ? 'flash' : ''}`}>
                <span className="scope-dot" />
                <span>asking within <b>{L.scopeKeys.length} selected</b>
                  {scopeLabel(L.lists, L.scopeOverlap)}</span>
                <button className="scope-clear" onClick={L.clearSelection}
                  title="Ask across the whole corpus again">×</button>
              </div>
            </div>
          )}

          {/* The scope's own suggestions, as the same small chips as an answer's follow-ups
              (2026-10-01: they were large cards that covered the end of the answer, and
              appeared or not by list SIZE, which nothing on screen explained). Generated by
              template from the scope's facts and filtered through the operation ladder, so a
              question the scope cannot answer is never offered. Hidden while Pill-ot waits
              for an option to be picked, and never repeating a chip the answer shows. */}
          {!busy && L.scopeKeys.length > 0 && !lastAsks && (() => {
            const shownNext = new Set(lastNext)
            const row = scopeSuggestions.filter(x => !shownNext.has(x.prompt))
            if (row.length) {
              return (
                <div className="next-qs scope-row" role="group" aria-label="Ask about this list">
                  {row.map((x, k) => (
                    <button key={k} className="next-q" onClick={() => send(x.prompt)} title={x.label}>
                      {x.prompt}
                    </button>
                  ))}
                </div>
              )
            }
            if (L.scopeKeys.length > LADDER.FULL_READ_CEILING) {
              return (
                <p className="scope-note">
                  A large list ({L.scopeKeys.length}): ask about one detail, or narrow it first —
                  answers within a list read each guidance in full, up to {LADDER.FULL_READ_CEILING}.
                </p>
              )
            }
            return null
          })()}

          {/* 8.18.0 (N8): the attached document as a chip; it stays for the whole chat */}
          {doc && (
            <div className="doc-chip" role="status">
              <span className="doc-chip-icon" aria-hidden="true">📄</span>
              <span className="doc-chip-name">{doc.summary}</span>
              {doc.example
                ? <span className="doc-chip-note"><b className="doc-pick-tag">Fictional example</b>{' '}
                    <a href={`/examples/${doc.example.slug}.pdf`} target="_blank" rel="noreferrer">View PDF</a></span>
                : <span className="doc-chip-note">kept only in this chat · read by OpenAI</span>}
              <button type="button" className="doc-chip-x" onClick={removeDoc} disabled={busy}
                aria-label={`Remove ${doc.name}`} title="Remove the document">×</button>
            </div>
          )}
          {/* 8.18.1 (X2, X3, X6): the box holds its options as small chips under the text -
              attach, Sources, Research - the way OpenEvidence, Perplexity and Consensus do. */}
          <div className="composer">
            <input ref={fileRef} type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              hidden onChange={e => attachFile(e.target.files?.[0])} />
            <textarea ref={taRef} rows={1} value={input}
              // Once a scope is active the placeholder names what will be asked against, so the
              // input agrees with the scope line. X13: never "the box above" when a document's
              // own box is the one waiting.
              placeholder={
                L.scopeKeys.length
                  ? `Ask about these ${L.scopeKeys.length} guidance${L.scopeKeys.length === 1 ? '' : 's'}…`
                  : doc && !(lastMsg?.ask && !lastMsg?.askCancelled)
                    ? 'Ask about your document, or press Send to check it against the guidances…'
                  : empty
                    ? 'Ask a question, or attach a protocol to check it…'
                    : lastMsg?.ask && !lastMsg?.askCancelled
                      ? 'Type your answer here, or use the buttons in Pill-ot’s box…'
                      : 'Ask a follow-up…'}
              onChange={autosize} onKeyDown={onKey} disabled={busy} />
            <div className="composer-tools">
              <button type="button" className="attach" onClick={() => fileRef.current?.click()}
                disabled={busy || docBusy} aria-label="Attach a document (PDF or Word)"
                title="Attach a document (PDF or Word, up to 32 MB) to check it against the guidances or ask about it">
                {docBusy ? '…' : (
                  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
                    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M21.4 11.1l-8.5 8.5a5.5 5.5 0 0 1-7.8-7.8l8.5-8.5a3.7 3.7 0 0 1 5.2 5.2l-8.5 8.5a1.8 1.8 0 0 1-2.6-2.6l7.8-7.8" />
                  </svg>)}
              </button>
              <div className="src-chip-wrap">
                <button type="button" className={`tool-chip ${srcChip.on ? 'on' : ''}`}
                  aria-haspopup="menu" aria-expanded={scopeMenu}
                  title="What the answer draws on" onClick={() => setScopeMenu(v => !v)}>
                  {srcChip.text} <span className="caret" aria-hidden="true">▾</span>
                </button>
                {scopeMenu && (
                  <div className="src-menu" role="menu" aria-label="What the answer draws on">
                    {L.scopeKeys.length > 0 ? (
                      <>
                        <div className="menu-head">Asking within</div>
                        <p className="src-menu-note"><b>{L.scopeKeys.length} selected</b>{scopeLabel(L.lists, L.scopeOverlap)}</p>
                        <button type="button" role="menuitem" className="src-row"
                          onClick={() => { L.clearSelection(); setScopeMenu(false) }}>
                          Ask across all guidances again</button>
                      </>
                    ) : (
                      <>
                        <div className="menu-head">Answer from</div>
                        {[['all', 'All guidances', 'Product-specific and general'],
                          ['psg', 'PSGs only', 'Product-specific guidances'],
                          ['general', 'General guidances only', 'Methods, statistics, policy']].map(([v, l, sub]) => (
                          <button key={v} type="button" role="menuitemradio" aria-checked={source === v}
                            className={`src-row ${source === v ? 'on' : ''}`} onClick={() => pickSource(v)}>
                            <span className="src-tick" aria-hidden="true">{source === v ? '●' : '○'}</span>
                            <span>{l}<span className="menu-sub">{sub}</span></span>
                          </button>
                        ))}
                        {source !== 'psg' && (
                          <>
                            <div className="menu-head">General guidances from</div>
                            <div className="src-issuers">
                              {[['FDA', 'FDA', cfg.corpus.guidances_fda, "FDA's own general guidances"],
                                ['ICH', 'ICH', cfg.corpus.guidances_ich, 'ICH guidelines FDA has adopted as guidance']].map(([v, l, n, tip]) => (
                                <button key={v} type="button" aria-pressed={issuers.includes(v)}
                                  className={`issuer-chip ${issuers.includes(v) ? 'on' : ''}`}
                                  onClick={() => toggleIssuer(v)} title={tip}>
                                  {l}{n ? <b>{n}</b> : null}
                                </button>
                              ))}
                            </div>
                          </>
                        )}
                        {L.lists.length > 0 && (
                          <>
                            <div className="menu-head">Or only within a list</div>
                            {L.lists.map(l => (
                              <button key={l.id} role="menuitem" className="src-row"
                                onClick={() => { L.setListSelected(l.id, true); setScopeMenu(false) }}>
                                <span className="src-tick" aria-hidden="true">≡</span>
                                <span>{l.name}<span className="menu-sub">
                                  {l.members.length} document{l.members.length === 1 ? '' : 's'}
                                  {l.purpose ? ` · ${l.purpose}` : ''}</span></span>
                              </button>
                            ))}
                          </>
                        )}
                      </>
                    )}
                    <a className="src-foot" href="/sources" target="_blank" rel="noreferrer">What's included ↗</a>
                  </div>
                )}
              </div>
              {/* R2 + R12: Research, now a chip (X3); its hint carries BETA and the help pointer */}
              <button type="button" className={`tool-chip research-chip ${research ? 'on' : ''}`}
                aria-pressed={research} onClick={toggleResearch} disabled={L.scopeKeys.length > 0}
                title={L.scopeKeys.length ? 'Research works across all guidances: clear the selection first' : RESEARCH_HINT}>
                Research{research && <span className="chip-x" aria-hidden="true"> ✓</span>}
              </button>
              <span className="tools-sp" />
              {busy
                ? <button className="send stop" onClick={stop}>Stop</button>
                : <button className="send" onClick={() => send()} disabled={!input.trim() && !doc}>Send</button>}
            </div>
          </div>
          {/* Two lines when closed. The disclaimer's full text now greets the user in the
              welcome area instead of standing permanently under every conversation, and
              the corpus line carries the FDA link that used to need a row of its own. */}
          <div className="disclaimer">
            {discOpen && <p className="disc-full">{cfg.disclaimer}</p>}
            {/* Phone (owner, 2026-11-22: the footer took a large part of the screen): one line,
                the corpus as its date only, the contact inside the opened disclaimer. */}
            {discOpen && <a className="disc-contact" href="mailto:jernej.grmas@gmail.com">Contact: jernej.grmas@gmail.com</a>}
            {discOpen && <a className="disc-contact" href="/showcase/index.html" target="_blank" rel="noreferrer">How Pill-ot works</a>}
            <div className="footer-links">
              {/* 8.18.1 (X4): trust in one line; the full text behind Disclaimer. */}
              <span className="trust">Answers cite FDA guidance only · questions are not stored · not regulatory advice</span>
              {/* Rendered unconditionally: the corpus date is the one thing a regulatory user needs
                  in order to trust an answer (a failed /config once took it off the page). The
                  counts are said once, on the start screen (X4); the hover keeps them. */}
              <a href={RELEASE_URL} target="_blank" rel="noreferrer"
                title={`${cfg.corpus.psgs} PSGs and ${cfg.corpus.guidances} general guidances, `
                  + `${cfg.corpus.chunks.toLocaleString()} passages. ${cfg.corpus.missing} of FDA's listed `
                  + `guidances are omitted because their PDFs are unavailable from FDA.`}>
                PSGs {fmtRelease(cfg.corpus.fda_release)} ↗
              </a>
              {/* "Pill-ot 7": the major number only, so small releases do not change what a
                  user reads. Hover gives the exact release, build and date - the questions
                  asked after a deploy. See RELEASES.md. */}
              <span className="version-label"
                title={`Pill-ot Knows ${cfg.version || __BUILD_VERSION__}`
                  + (cfg.build?.commit ? ` · build ${cfg.build.commit}` : '')
                  + (cfg.build?.built ? ` · ${cfg.build.built.slice(0, 10)}` : '')}>
                Pill-ot Knows {String(cfg.version || __BUILD_VERSION__).split('.')[0]}
              </span>
              <a href="/sources" target="_blank" rel="noreferrer">What's included</a>
              {/* Owner 2026-12-06: the animated walkthrough (public/showcase/), small link. On a
                  phone it would wrap the one-line footer, so there it sits in the opened disclaimer. */}
              <a className="foot-how" href="/showcase/index.html" target="_blank" rel="noreferrer">How it works</a>
              <button className="disc-toggle" onClick={() => setDiscOpen(v => !v)}>
                {discOpen ? 'Hide disclaimer' : 'Disclaimer'}
              </button>
              <a className="foot-contact" href="mailto:jernej.grmas@gmail.com">Contact: jernej.grmas@gmail.com</a>
            </div>
          </div>
        </section>

        {!panelOpen && refs.length + extRefs.length > 0 && (
          <button className="edge-strip right" onClick={openRefs}
            title="Show references" aria-label="Show references">
            <span className="strip-chev">‹</span>
            <span className="strip-label">Sources</span>
            {refs.length > 0 && <span className="strip-badge">{refs.length}</span>}
          </button>
        )}

        <aside className={`refs tab-${refsTab} ${panelOpen ? 'open' : ''} ${refsDrag.dragging ? 'is-dragging' : ''}`}
          style={{ width: refsW.size,
                   ...(refsDrag.dy ? { transform: `translateY(${refsDrag.dy}px)` } : null) }}>
          <div className="sheet-grab only-narrow" role="button" tabIndex={0}
            aria-label="Drag down to close, or press Enter"
            onPointerDown={refsDrag.onPointerDown}
            onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') setPanelOpen(false) }} />
          <div className="edge-handle left" onPointerDown={refsW.onPointerDown}
            onDoubleClick={refsW.reset} role="separator" aria-orientation="vertical"
            title="Drag to resize · double-click to reset" />
          <div className="panel-head-row">
            <button className="refs-head panel-head" onClick={() => setPanelOpen(false)}
              title="Collapse sources" aria-label="Collapse sources">
              <span>Sources</span>
              <span className="panel-collapse" aria-hidden="true">›</span>
            </button>
            {/* Every handle persists its size; without a reset nobody sees the defaults
                again. Moved here from Answer settings (owner, 2026-10-17): it belongs to
                the panels, not to how an answer is produced. */}
            <button type="button" className="panel-reset" title="Reset panel sizes"
              aria-label="Reset panel sizes"
              onClick={() => { railW.reset(); refsW.reset(); listsH.reset(); extH.reset() }}>
              &#8634;
            </button>
          </div>
          {/* 8.18.1 (X9): the two kinds as tabs at every width (they were tabs on the phone only) */}
          <div className="rail-tabs doc-type-seg refs-tabs" role="tablist" aria-label="PSGs or general guidances">
            {[['psg', 'PSGs', refs.length], ['gen', 'General guidances', extRefs.length]].map(([v, l, n]) => (
              <button key={v} type="button" role="tab" aria-selected={refsTab === v}
                className={`seg ${refsTab === v ? 'on' : ''}`} onClick={() => pickRefsTab(v)}>
                {l}{n ? <> <b>{n}</b></> : null}
              </button>
            ))}
          </div>
          {/* TWO ZONES, the same shape as the left rail. With a long citation list the
              external section sat below the fold and was never seen — the split existed
              but you could not park one half to read the other. */}
          <div className={`rail-zone refs-zone ${refsZone === 'refs' ? 'is-collapsed' : ''}`}>
            <div className="zone-head">
              <button className="zone-title" aria-expanded={refsZone !== 'refs'}
                onClick={() => setRefsZone(z => (z === 'refs' ? null : 'refs'))}>
                <span className="zone-caret">{refsZone === 'refs' ? '▸' : '▾'}</span> Product-specific guidances
                {refsZone === 'refs' && refs.length > 0 && (
                  <span className="zone-n">{refs.length}</span>
                )}
              </button>
            </div>
            <div className="zone-body">
          {/* Same bulk control as the search results: a conversation that cites eight
              guidances should let you keep all eight in one move. */}
          {refs.length > 0 && (() => {
            const keys = refs.map(r => r.key || r.rld)
            const n = keys.filter(k => picked.has(k)).length
            const all = n === keys.length
            return (
              <div className="bulk-bar">
                <label className="bulk-all">
                  <input type="checkbox" checked={all}
                    ref={el => { if (el) el.indeterminate = n > 0 && !all }}
                    onChange={e => pickMany(keys, e.target.checked)} />
                  {all ? 'Deselect all' : `Select all ${keys.length}`}
                </label>
                {n > 0 && (
                  <button className="bulk-add" onClick={() => setPickerFor('__refsbulk__')}>
                    Add {n} to a list
                  </button>
                )}
              </div>
            )
          })()}
          {pickerFor === '__refsbulk__' && (
            <div className="bulk-picker">
              <ListPicker psgKey="" lists={L.lists} listsHolding={() => []}
                onAdd={(id) => { L.addManyToList(id, [...picked]); clearPicked(); setPickerFor(null) }}
                onRemove={() => {}}
                onCreate={(n2, p2) => {
                  const id = L.createList(n2, p2)
                  L.addManyToList(id, [...picked])
                  return id
                }}
                onClose={() => setPickerFor(null)} />
            </div>
          )}
          {refs.length === 0
            ? <p className="refs-empty">{extRefs.length ? 'No product-specific guidance is cited in this chat.' : 'Guidances cited in this chat appear here.'}</p>
            // Cited ones first, in number order; read-only ones after, folded as "Also read" (X9).
            : (() => { const cardOf = r => {
              const key = r.key || r.rld
              const holding = L.listsHolding(key)
              return (
                <div key={r.rld} id={r.n ? `ref-${r.n}` : undefined}
                  className={`refcard ${r.n ? '' : 'unused'} ${picked.has(key) ? 'is-picked' : ''}`}>
                  <label className="ref-pick">
                    <input type="checkbox" checked={picked.has(key)}
                      onChange={() => togglePick(key)}
                      aria-label={`Select ${r.drug}`} />
                  </label>
                  <a className="refcard-link" href={r.url} target="_blank" rel="noreferrer">
                    {r.n && <span className="refn">{r.n}</span>}
                    <span className="refbody">
                      <span className="refdrug">{r.drug}{r.brand ? ` (${r.brand})` : ''}</span>
                      <span className="refmeta">{r.kind === 'guidance'
                        ? `${r.route} · FDA PDF ↗`
                        : `RLD ${r.rld} · ${r.route} · FDA PDF ↗`}</span>
                    </span>
                  </a>
                  {/* The cheapest path to a first list: you were already looking at the
                      right documents. One control, and its label never becomes a
                      done-state — membership is the chip below it. */}
                  <div className="refcard-add">
                    <button className="add-btn" onClick={() =>
                      setPickerFor(pickerFor === key ? null : key)}>Add to list</button>
                    {/* From the PSG's labelled approach, never the answer text (8.4.0, S10;
                        pillot/stats_link.py). Method and PSG sit after '#', so they never
                        reach a server. Cited cards only. */}
                    {r.n && r.stats_url && (
                      <a className="stats-link" href={r.stats_url} target="_blank"
                        rel="noopener noreferrer">Open in Pill-ot Stats ↗</a>
                    )}
                    {holding.length > 0 && (
                      <span className="member-of">✓ {holding.map(l => l.name).join(', ')}</span>
                    )}
                  </div>
                  {pickerFor === key && (
                    <ListPicker psgKey={key} lists={L.lists} listsHolding={L.listsHolding}
                      onAdd={(id) => L.addToList(id, key)}
                      onRemove={(id) => L.removeFromList(id, key)}
                      onCreate={(n, p) => L.createList(n, p)}
                      onClose={() => setPickerFor(null)} />
                  )}
                </div>
              )
            }
              const sorted = [...refs].sort((a, b) => (a.n || 1e9) - (b.n || 1e9))
              const cited = sorted.filter(r => r.n), read = sorted.filter(r => !r.n)
              return (
                <>
                  {cited.map(cardOf)}
                  {read.length > 0 && (
                    <details className="also-read">
                      <summary>Also read, not cited ({read.length})</summary>
                      {read.map(cardOf)}
                    </details>
                  )}
                </>
              )
            })()}
          {/* Provenance has to survive copy-paste, Export and a printout, so the marker
              is a TEXTUAL heading and a textual label on each item — never colour alone.
              These documents are not in the corpus: they are the general guidances the
              PSGs above point at, fetched from FDA's own site. */}
            </div>
          </div>
          {/* Same handle as the left rail: drag to resize, double-click to restore the
              default. The visible line is the zone's own border, not a dashed rule. */}
          {/* ALWAYS PRESENT, like the left rail's. Hiding it while the section was empty
              made the divider look fixed — the SME's words: "not adjustable". A handle is
              part of the panel, not of what happens to be in it. */}
          {cfg.external_available && refsZone === null && (
            <div className="split-handle" onPointerDown={extH.onPointerDown}
              onDoubleClick={extH.reset} role="separator" aria-orientation="horizontal"
              title="Drag to resize · double-click to reset" />
          )}
            {/* NO EMPTY-STATE SPECIAL CASE. It had one — an empty section shrank to its
                content so it would not look like a reserved void — and that quietly broke
                the thing that matters more: you could drag the divider and nothing moved,
                because a content-sized box ignores the size you just chose. The SME said
                twice that this must behave like the left rail, and the left rail's zones
                always honour their handle. An empty section shows its note in the space,
                exactly as "No lists yet" does on the left. */}
          {/* THE SECTION IS A PLACE, NOT A RESULT. It used to appear only once it had
              something in it, so an empty chat showed one heading and no divider — and
              nobody could tell the panel had two halves at all. The left rail has always
              shown "Lists" with an empty note; this now matches it. Gated on the SERVER
              flag, so an instance without the feature is not offered a section it can
              never fill. */}
          {true && (
            <div className={`rail-zone extrefs ${refsZone === 'ext' ? 'is-collapsed' : ''}`}
              style={refsZone === null ? { flex: `0 0 ${extH.size}px` } : undefined}>
              <div className="zone-head">
                <button className="zone-title" aria-expanded={refsZone !== 'ext'}
                  onClick={() => setRefsZone(z => (z === 'ext' ? null : 'ext'))}>
                  <span className="zone-caret">{refsZone === 'ext' ? '▸' : '▾'}</span>
                  General guidances
                  {refsZone === 'ext' && <span className="zone-n">{extRefs.length}</span>}
                </button>
              </div>
              <div className="zone-body">
              {extRefs.length === 0 ? (
                <p className="extrefs-note">No general guidance is cited in this chat.</p>
              ) : (
              <p className="extrefs-note">
                Lettered [a], [b] in the answers, so they are never confused with the numbered PSGs.
              </p>)}
              {/* Lettered, not numbered. Corpus references are [1]..[n]; an external
                  document must never look like one of them at a glance, and the
                  distinction has to survive being copied into a Word document — so it
                  is a different SYMBOL, not a different colour. Letters also leave the
                  number space alone when stage 2 lets the answer cite these inline. */}
              {(() => { const genCard = r => {
                // A general guidance from the corpus has a key, so it can be ticked and put
                // in a list exactly like a PSG (owner, 2026-10-17). A fetched external one
                // (an instance without the guidance corpus) has none.
                const key = r.key
                const holding = key ? L.listsHolding(key) : []
                return (
                <div key={r.url} id={r.letter ? `extref-${r.letter}` : undefined}
                  className={`refcard gencard ${r.used === false ? 'unused' : ''} ${key && picked.has(key) ? 'is-picked' : ''}`}>
                  {key && (
                    <label className="ref-pick">
                      <input type="checkbox" checked={picked.has(key)}
                        onChange={() => togglePick(key)} aria-label={`Select ${r.title}`} />
                    </label>
                  )}
                  <a className="refcard-link" href={r.url} target="_blank" rel="noreferrer">
                    {/* A letter means the answer CITED it. Showing [a] beside an answer
                        that never writes [a] tells the reader a source was used when it
                        was not — the rule the PSG panel already applies. */}
                    {r.used !== false && <span className="refn gen">{r.letter}</span>}
                    <span className="refbody">
                      <span className="refdrug">{r.title}</span>
                      <span className="refmeta">
                        {[key ? (r.issuer === 'ICH' ? `ICH guideline${r.code ? ` ${r.code}` : ''}` : 'FDA guidance') : 'External',
                          r.status, r.issue_date]
                          .filter(Boolean).join(' · ')}{' · FDA PDF ↗'}
                      </span>
                    </span>
                  </a>
                  {key && (
                    <div className="refcard-add">
                      <button className="add-btn" onClick={() =>
                        setPickerFor(pickerFor === key ? null : key)}>Add to list</button>
                      {holding.length > 0 && (
                        <span className="member-of">✓ {holding.map(l => l.name).join(', ')}</span>
                      )}
                    </div>
                  )}
                  {key && pickerFor === key && (
                    <ListPicker psgKey={key} lists={L.lists} listsHolding={L.listsHolding}
                      onAdd={(id) => L.addToList(id, key)}
                      onRemove={(id) => L.removeFromList(id, key)}
                      onCreate={(n, pp) => L.createList(n, pp)}
                      onClose={() => setPickerFor(null)} />
                  )}
                </div>
                )
              }
                const usedG = extRefs.filter(r => r.used !== false), readG = extRefs.filter(r => r.used === false)
                return (
                  <>
                    {usedG.map(genCard)}
                    {readG.length > 0 && (
                      <details className="also-read">
                        <summary>Also read, not cited ({readG.length})</summary>
                        {readG.map(genCard)}
                      </details>
                    )}
                  </>
                )
              })()}
              </div>
            </div>
          )}
        </aside>
      </div>
    </div>
  )
}
