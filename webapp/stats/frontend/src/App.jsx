import React, { useDeferredValue, useEffect, useMemo, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import * as api from './api.js'
import { prepare, findProducts } from './productSearch.js'
import { KIND_LABEL } from '../../../frontend/src/search.js'

// Pill-ot Stats, parameter first (owner, 2026-11-09): product -> option -> test -> method -> criteria ->
// data -> result and report; a method chosen directly and Plan skip the first steps. Every number comes from
// the service; this page only collects inputs and shows what comes back. The data lives in
// this page's memory and is sent with each calculation; nothing is saved in the browser
// either, so closing the tab ends it (S7).

const GROUPS = [
  { mode: 'analyse', title: 'In vivo, pharmacokinetic', ids: ['abe', 'mixed', 'rsabe', 'nti'] },
  { mode: 'analyse', title: 'In vitro', ids: ['f2', 'bootf2', 'ivrt', 'pbe', 'ratio', 'langmuir', 'emd'] },
  { mode: 'analyse', title: 'Clinical endpoint', ids: ['clinical'] },
  { mode: 'plan', title: 'Sample size', ids: ['plan_abe', 'plan_rsabe', 'plan_nti'] },
]
const ROLE_NAMES = {
  subject: 'Subject', period: 'Period', sequence: 'Sequence (optional)', treatment: 'Treatment',
  product: 'Product', batch: 'Batch', container: 'Container or unit', stage: 'Life stage (optional)', distance: 'Distance, or model and profile (optional)', unit: 'Unit',
  time: 'Time', value: 'Values', replicate: 'Replicate set', conc: 'Initial concentration (optional)',
  ceq: 'Unbound concentration at equilibrium (Ceq)', condition: 'Condition, e.g. pH (optional)', size: 'Size bin', cell: 'Diffusion cell',
}
const EMD_NAMES = { container: 'Sample', stage: 'Replicate measurement (optional)' }
const IVRT_NAMES = { stage: 'Stage, 1 or 2 (optional)', time: 'Time (optional, for release data)' }
const VALUE_NAMES = { ivrt: 'Release rate (slope), or amount released per area', langmuir: 'Amount bound per amount of binder (x/m)', emd: 'Amount in each bin (e.g. volume %)' }
// The column's name as this method calls it; the data hint starts each in lower case but keeps Ceq and pH.
const roleLabel = (id, r) => (id === 'emd' && EMD_NAMES[r]) || (id === 'ivrt' && IVRT_NAMES[r]) || (r === 'value' && VALUE_NAMES[id]) || ROLE_NAMES[r] || r
const lowerFirst = (t) => t.charAt(0).toLowerCase() + t.slice(1)
// Wording approved by the owner, 2026-11-07 ("Pill-ot Stats Wording", W3): "PASS" could read as an approval.
const VERDICT = { true: 'Meets the criterion', false: 'Does not meet the criterion', null: 'No verdict' }

// Every link in a sheet, the library or a report opens the source in a new tab.
const MD = { a: ({ node, ...p }) => <a {...p} target="_blank" rel="noreferrer" /> }

function ExampleSource({ s }) {
  if (!s) return null
  return <p className="exsource">Example data: {s.url
    ? <a href={s.url} target="_blank" rel="noreferrer">{s.title}</a> : s.title}</p>
}

function Label({ label }) {
  return <span className={`label label-${label}`}>{label}</span>
}

function fmt(v) {
  if (typeof v === 'number') return Number.isInteger(v) ? String(v) : v.toPrecision(6).replace(/\.?0+$/, '')
  if (Array.isArray(v)) return v.map(fmt).join(', ')
  if (v === null || v === undefined) return '-'
  return String(v)
}

function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }))
  const a = document.createElement('a')
  a.href = url; a.download = name; a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

// One card of the flow: open while it is the current step, a one-line summary once done, locked before it is reached.
function Step({ n, title, state, summary, onChange, children }) {
  return (
    <section className={`step ${state}`} aria-label={title}>
      <div className="stephead">
        <h2><span className="n">{state === 'done' ? '✓' : n}</span> {title}</h2>
        {state === 'done' && <><span className="sum">{summary}</span><button className="link" onClick={onChange}>Change</button></>}
      </div>
      {state === 'open' && children}
    </section>
  )
}

function Nav({ onBack, onNext, next, can = true }) {
  return (
    <div className="nav">
      {onBack ? <button onClick={onBack}>Back</button> : <span />}
      {onNext && <button className="primary big" disabled={!can} onClick={onNext}>{next}</button>}
    </div>
  )
}

const PAGE = 12     // rows shown at once; the count, Show more and Show all cover the rest
const STATUS_LABEL = { run: 'Runs today', fix: 'A choice to make', part: 'Partly built', build: 'Not built yet', show: 'Nothing to calculate' }

function pageLink(url, page, text) {
  return <a href={page ? `${url}#page=${page}` : url} target="_blank" rel="noreferrer">{text}{page ? `, p. ${page}` : ''}</a>
}

// What FDA states for one parameter, and what Stats does with it.
function Param({ p, on, onTick, psgUrl, labels, active }) {
  return (
    <div className="param">
      <label className="pname">
        {p.method || p.choice ? <input type="checkbox" checked={on} onChange={(e) => onTick(e.target.checked)} /> : <span className="notick" aria-hidden="true">–</span>}
        <span>{p.name}{p.stages.length > 0 && <span className="pill">stage {p.stages.join('/')}</span>}</span>
      </label>
      <div className="indent">
        <p className="small muted">FDA: {p.statistic}{p.criterion ? `. ${p.criterion}` : ''}</p>
        {p.quote && <p className="fda">“{p.quote}” {pageLink(p.url || psgUrl, p.page, ['own text', 'not stated'].includes(p.source) ? 'This guidance' : p.source)}</p>}
        {p.own && <p className="fda">In this guidance: “{p.own}” {p.own_page > 0 && pageLink(psgUrl, p.own_page, 'This guidance')}</p>}
        <div className={p.prefill ? 'psgcard' : 'ns'}>
          <div>
            <b>{p.prefill ? labels[p.method]?.name || p.method : p.status === 'build' ? p.statistic : 'No method pre-filled'}</b>{' '}
            {p.prefill && <Label label={labels[p.method]?.label} />}
            {p.status === 'build' && <span className="label label-build">not built</span>}
            {active && p.prefill && <span className="small muted"> pre-filled</span>}
          </div>
          {p.note && <span className="small muted">{p.note}</span>}
        </div>
      </div>
    </div>
  )
}

export default function App() {
  const [cat, setCat] = useState(null)
  const [mode, setMode] = useState('analyse')
  const [method, setMethod] = useState(null)
  const [input, setInput] = useState(null)          // {data | data_b64, filename}
  const [paste, setPaste] = useState('')
  const [card, setCard] = useState(null)            // the service's proposal
  const [cols, setCols] = useState({})              // the user's confirmed columns
  const [codes, setCodes] = useState({})
  const [values, setValues] = useState([])          // the columns of values to analyse (endpoints)
  const [settings, setSettings] = useState({})
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')
  const [exSrc, setExSrc] = useState(null)        // where the loaded example comes from
  const [psgQ, setPsgQ] = useState('')
  const [theme, setTheme] = useState(() => document.documentElement.getAttribute('data-theme') || 'light')
  const [discOpen, setDiscOpen] = useState(false)
  const [psgs, setPsgs] = useState(null)            // every guidance's names, searched here in the browser
  const [psgsFailed, setPsgsFailed] = useState(false)
  const [shown, setShown] = useState(PAGE)
  const [psg, setPsg] = useState(null)              // the chosen PSG's facts
  const [picks, setPicks] = useState({})            // outliers excluded after the primary analysis, by endpoint
  // Parameter first (owner, 2026-11-09): product, option, test, method, criteria, data, result.
  const [stage, setStage] = useState('product')
  const [done, setDone] = useState(() => new Set())
  const [direct, setDirect] = useState(false)       // the user chose a method without a product
  const [tree, setTree] = useState(null)            // the catalogue's options and studies for the product
  const [opt, setOpt] = useState(null)
  const [testId, setTestId] = useState(null)
  const [ticked, setTicked] = useState({})

  const test = tree && testId !== null ? tree.tests.find((t) => t.id === testId) : null
  const steps = mode === 'plan' ? ['method', 'criteria', 'data', 'result']
    : direct ? ['product', 'method', 'criteria', 'data', 'result']
      : ['product', 'option', 'test', 'method', 'criteria', 'data', 'result']
  const chosen = useMemo(() => (test ? test.params.filter((p, i) => ticked[i] !== false && (p.method === method || p.choice === method)) : []),
    [test, ticked, method])
  const fda = chosen[0]?.fda || null

  // Light or dark, remembered in this browser, as in Pill-ot Knows (C1).
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    try { localStorage.setItem('pillot_theme', theme) } catch { /* private window: the choice lasts this visit */ }
  }, [theme])

  useEffect(() => {
    api.methods().then((c) => {
      setCat(c)
      // "Open in Pill-ot Stats" from Knows: #m=<method>&psg=<key>. After '#', so the product never
      // reaches the server or its logs. ?method= also works.
      const h = new URLSearchParams(window.location.hash.slice(1))
      const want = h.get('m') || new URLSearchParams(window.location.search).get('method')
      const m = c.methods.find((x) => x.id === want)
      if (h.get('psg')) pickProduct(h.get('psg'))
      else if (m) { setMode(m.mode); chooseDirect(m, m.mode) }
    }).catch((e) => setError(e.message))
    // A new link from Knows in an open tab changes only the part after '#': start again from it.
    const again = () => window.location.reload()
    window.addEventListener('hashchange', again)
    return () => window.removeEventListener('hashchange', again)
  }, [])

  // The chosen method's inputs, with FDA's own criteria as the defaults when the catalogue row states them.
  const spec = useMemo(() => {
    const m = cat?.methods.find((x) => x.id === method)
    if (!m || !fda) return m
    return { ...m, inputs: m.inputs.map((i) => (i.name in fda.criteria ? { ...i, default: fda.criteria[i.name] }
      : i.name === 'scale' && !fda.scale_stated ? { ...i, adjusts: false } : i)) }
  }, [cat, method, fda])
  const byId = useMemo(() => Object.fromEntries((cat?.methods || []).map((m) => [m.id, m])), [cat])

  // Reopening a step leaves a result that may no longer match what is on screen, so it goes.
  function reopen(id) { setResult(null); setPicks({}); setStage(id) }
  function go(id) { setDone((d) => new Set([...d, stage])); setStage(id); window.scrollTo?.({ top: 0, behavior: 'smooth' }) }
  const prev = (id) => steps[steps.indexOf(id) - 1]
  const stateOf = (id) => (stage === id ? 'open' : done.has(id) ? 'done' : 'locked')
  const num = (id) => steps.indexOf(id) + 1

  function reset() {
    setInput(null); setPaste(''); setCard(null); setCols({}); setCodes({}); setValues([])
    setResult(null); setError(''); setExSrc(null); setPicks({})
  }
  function restart(toMode) {
    reset(); setMethod(null); setSettings({}); setPsg(null); setTree(null); setOpt(null); setTestId(null); setTicked({})
    setDirect(false); setDone(new Set()); setStage(toMode === 'plan' ? 'method' : 'product')
  }
  function chooseDirect(m, toMode) {
    reset(); setMethod(m.id); setSettings({}); setDirect(toMode !== 'plan')
    setStage('criteria'); setDone(new Set(toMode === 'plan' ? ['method'] : ['product', 'method']))
  }

  function loadPsgs() {
    setPsgsFailed(false)
    api.psgList().then((r) => setPsgs(prepare(r.psgs))).catch(() => setPsgsFailed(true))
  }
  useEffect(loadPsgs, [])
  const typedQ = useDeferredValue(psgQ)
  const found = useMemo(() => (psgs ? findProducts(psgs, typedQ) : null), [psgs, typedQ])
  async function pickProduct(key) {
    setError('')
    try {
      const [f, t] = await Promise.all([api.psgFacts(key), api.psgTests(key)])
      reset(); setPsg(f); setTree(t); setDirect(false); setMethod(null); setTestId(null); setTicked({})
      if (t.options.length === 1) { setOpt(t.options[0]); setDone(new Set(['product', 'option'])); setStage('test') }
      else { setOpt(null); setDone(new Set(['product'])); setStage('option') }
    } catch (err) { setError(err.message) }
  }
  function pickOption(o) {
    reset(); setOpt(o); setTestId(null); setMethod(null); setTicked({})
    setDone(new Set(['product', 'option'])); setStage('test')
  }
  function pickTest(t) {
    reset(); setTestId(t.id); setTicked({})
    const first = t.params.find((p) => p.prefill)
    setMethod(first?.method || null); setSettings(first?.settings || {})
    setDone(new Set(['product', 'option', 'test'])); setStage('method')
  }
  function useMethod(id) {
    reset(); setMethod(id)
    setSettings(test?.params.find((p) => p.method === id)?.settings || {})
  }

  async function readCard(inp) {
    setBusy('Reading the table'); setError(''); setResult(null)
    try {
      const c = await api.card(method, inp)
      setInput(inp); setCard(c)
      setCols(c.card.columns)
      setCodes(c.card.codes)
      const v = c.card.columns.value
      setValues(Array.isArray(v) ? v : [])
    } catch (e) { setError(e.message); setCard(null) } finally { setBusy('') }
  }

  async function loadExample(variant) {
    setBusy('Loading the example'); setError('')
    try {
      const ex = await api.example(method, typeof variant === 'string' ? variant : undefined)
      setSettings({ ...settings, ...(ex.settings || {}) })
      setExSrc({ title: ex.title, url: ex.url })
      if (ex.data) { setPaste(ex.data); await readCard({ data: ex.data, filename: ex.filename }) }
    } catch (e) { setError(e.message) } finally { setBusy('') }
  }

  // The primary analysis clears any picked outliers; a re-run keeps the page where it is.
  async function calculate(picked) {
    setBusy('Calculating'); setError('')
    if (!picked) { setResult(null); setPicks({}) }
    const body = { settings: cleanSettings(), picked: picked || undefined }
    if (test && chosen.length) {
      body.guided = { key: psg.key, test: test.id, params: chosen.map((p) => p.name) }
      if (chosen[0].fda_row) body.fda_row = chosen[0].fda_row
    }
    if (spec.roles) Object.assign(body, input, { columns: { ...cols, value: values }, codes, values })
    try { setResult(await api.run(method, body)); go('result') } catch (e) { setError(e.message) } finally { setBusy('') }
  }

  function applyPicks(endpoint, list) {
    const next = { ...picks, [endpoint]: list }
    setPicks(next)
    calculate(next)
  }

  function cleanSettings() {
    const out = {}
    for (const [k, v] of Object.entries(settings)) {
      if (v === '' || v === undefined) continue
      out[k] = v
    }
    return out
  }

  const needsData = spec?.roles
  const settingInputs = (spec?.inputs || []).filter((i) => i.step !== 'criteria')
  const criteria = (spec?.inputs || []).filter((i) => i.step === 'criteria' && i.name !== 'justification')
  const hasWhy = (spec?.inputs || []).some((i) => i.name === 'justification')
  const currentOf = (i) => {
    const v = settings[i.name]
    return v === undefined || v === '' ? i.default : v
  }
  const critChanged = criteria.some((i) => i.adjusts && currentOf(i) !== i.default)
  const inputOf = (k) => spec.inputs.find((i) => i.name === k)
  const presetOn = (p) => Object.entries(p.set).every(([k, v]) => Math.abs(currentOf(inputOf(k)) - v) < 1e-9)
  // Only a changed limit outside the common ones needs a reason (owner, 2026-11-08); the service checks it too.
  const whyNeeded = !!spec && spec.mode === 'analyse' && !!spec.limit_keys
    && spec.limit_keys.some((k) => currentOf(inputOf(k)) !== inputOf(k).default)
    && !spec.presets.some(presetOn)
  const usedCols = Object.entries(cols).filter(([r, c]) => r !== 'value' && c).map(([, c]) => c)
  const methodIds = test ? [...new Set(test.params.filter((p, i) => ticked[i] !== false).flatMap((p) => [p.method, p.choice]).filter(Boolean))] : []
  const canCalculate = spec && !busy && (!needsData || (card && values.length > 0)) && !(whyNeeded && !(settings.justification || '').trim())
  const methodGrid = (
    GROUPS.filter((g) => g.mode === mode).map((g) => (
      <div key={g.title} className="group">
        <h3>{g.title}</h3>
        <div className="methods">
          {g.ids.map((id) => byId[id]).filter(Boolean).map((m) => (
            <button key={m.id} className={`method ${method === m.id ? 'on' : ''}`} aria-pressed={method === m.id}
                    onClick={() => (test ? useMethod(m.id) : chooseDirect(m, mode))}>
              <span className="mname">{m.name}</span>
              <span className="mabout">{m.about}</span>
              <span className="mtags"><Label label={m.label} /></span>
            </button>
          ))}
        </div>
      </div>
    ))
  )
  const about = spec && (
    <>
      <p className="labeltext"><Label label={spec.label} /> {cat.labels[spec.label]}</p>
      <details className="about" key={spec.id}>
        <summary>About this method: how it works, the choices made, alternatives and every source</summary>
        <article className="report"><ReactMarkdown remarkPlugins={[remarkGfm]} components={MD}>{spec.sheet}</ReactMarkdown></article>
      </details>
    </>
  )

  return (
    <div className="page">
      <header className="topbar">
        <span className="brand">Pill&#8209;ot <b>Stats</b><span className="subtitle">Bioequivalence statistics</span></span>
        <nav className="modes" aria-label="Mode">
          {['analyse', 'plan'].map((m) => (
            <button key={m} className={mode === m ? 'on' : ''} aria-pressed={mode === m}
                    onClick={() => { setMode(m); restart(m) }}>
              {m === 'analyse' ? 'Analyse' : 'Plan'}
            </button>
          ))}
        </nav>
        <div className="actions">
          <button className="icon-btn theme" title="Toggle light / dark" aria-label="Toggle light / dark"
                  onClick={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}>
            {theme === 'dark' ? '☀' : '☾'}
          </button>
          <span className="hdivider" aria-hidden="true" />
          {/* A new tab: going to Knows must never throw away the data and results here (S3). */}
          <a className="switch" href="https://pill-ot.com" target="_blank" rel="noopener noreferrer">
            <span className="long">Pill-ot Knows ↗</span><span className="short">Knows ↗</span>
          </a>
        </div>
      </header>

      {/* S4: always visible, also before the methods have loaded. The words are report.DISCLAIMER_LEAD
          (eval_stats_app checks they match). */}
      <p className="gxp" role="note"><strong>Not validated for GxP use or for regulatory submissions.</strong>
        {cat && <> {cat.disclaimer_rest}</>}</p>

      <main>
        <p className="intro">
          {mode === 'analyse'
            ? 'Pick your product and study. Stats shows what FDA asks and takes your data through it; you get the result and a report anyone can redo in SAS, R or Excel.'
            : 'Give what you expect; get the sample size and how it moves with your assumptions.'}
          {' '}Your data stays in this tab: it is sent with each calculation, used and dropped, never
          stored or logged. Download the report before you close the tab; nothing is kept, so it
          cannot be recovered later.
        </p>

        {!cat && !error && <Loading text="Loading the methods" />}

        {cat && steps.includes('product') && (
          <Step n={num('product')} title="Product" state={stateOf('product')} onChange={() => reopen('product')}
                summary={psg ? `${psg.ingredient} · ${psg.key}` : 'No product: your own choice of method'}>
            <div className="psgsearch">
              <input id="psg-q" value={psgQ} autoComplete="off" aria-label="Search the guidances"
                     onChange={(e) => { setPsgQ(e.target.value); setShown(PAGE) }}
                     placeholder={psgs ? `Search ${psgs.length.toLocaleString()} guidances: ingredient, brand, RLD number, class, route` : 'Search the guidances'} />
            </div>
            {!psgs && !psgsFailed && <Loading text="Loading the guidances" />}
            {psgsFailed && <p className="muted">The list of guidances could not load. <button className="link" onClick={loadPsgs}>Retry</button></p>}
            {found && <p className="small muted"><b>{found.rows.length.toLocaleString()}</b> guidance{found.rows.length === 1 ? '' : 's'}</p>}
            {found?.note && <p className="note">{found.note}</p>}
            {found && !found.browsing && found.rows.length === 0 && <p className="muted">Nothing matches “{psgQ.trim()}”.</p>}
            {found && found.rows.length > 0 && (
              <div className="hits">
                {found.rows.slice(0, shown).map(({ psg: h, kinds }) => (
                  <button key={h.k} className="hitrow" onClick={() => pickProduct(h.k)}>
                    <span className="mname" title={h.b}>{h.d}{h.b && ` · ${h.b}`}</span>
                    <span className="mabout">RLD {h.k} · {h.r}{h.f && ` · ${h.f}`}{h.dt && ` · ${h.dt}`}{!found.browsing && ` · matched on ${kinds.filter((k) => k !== 'text').map((k) => KIND_LABEL[k]).join(' and ') || 'all the words typed'}`}</span>
                  </button>
                ))}
                {found.rows.length > shown && (
                  <div className="row">
                    <button onClick={() => setShown(shown + PAGE)}>Show {Math.min(PAGE, found.rows.length - shown)} more</button>
                    <button onClick={() => setShown(found.rows.length)}>Show all {found.rows.length.toLocaleString()}</button>
                  </div>
                )}
              </div>
            )}
            <details className="about">
              <summary>No product, or no guidance yet: choose a method yourself</summary>
              {methodGrid}
            </details>
          </Step>
        )}

        {cat && steps.includes('option') && (
          <Step n={num('option')} title="Option" state={stateOf('option')} summary={opt} onChange={() => reopen('option')}>
            <p className="muted">FDA gives these options for {psg?.ingredient}; you need one of them. <a href={psg?.url} target="_blank" rel="noreferrer">Open the guidance</a></p>
            <div className="optionlist">
              {tree?.options.map((o) => {
                const n = tree.option_notes[o] || {}
                const studies = tree.tests.filter((t) => t.opts.includes(o))
                return (
                  <div key={o} className={`optioncard ${opt === o ? 'on' : ''}`}>
                    <h3 className="optname">{o}{n.title && <span>: {n.title}</span>}</h3>
                    {n.text && <p className="fda">“{n.text}”{n.follows && ' The list follows in the guidance.'}{n.page > 0 && <> {pageLink(tree.url || psg?.url, n.page, 'This guidance')}</>}</p>}
                    {studies.length > 0
                      ? <p className="small"><b>Studies Stats lists here:</b> {studies.map((t) => t.title.replace(/:$/, '') + (t.from?.[o] ? ` (as described under ${t.from[o]})` : '')).join(' · ')}</p>
                      : n.no_study === 'waiver'
                        ? <p className="small muted">FDA states a waiver or conditions here; there is no study to calculate.</p>
                        : <p className="small muted">Stats has no study listed under this option yet. FDA's text is in the guidance.</p>}
                    {n.borrowed && <p className="note">Studies marked "as described under {n.borrowed}" are the same studies, as FDA asks.</p>}
                    <div><button className={opt === o ? 'primary' : ''} disabled={studies.length === 0} onClick={() => pickOption(o)}>Choose {o}</button></div>
                  </div>
                )
              })}
            </div>
          </Step>
        )}

        {cat && steps.includes('test') && (
          <Step n={num('test')} title="Test" state={stateOf('test')} summary={test?.title} onChange={() => reopen('test')}>
            <p className="muted">The studies FDA lists{opt && opt !== 'All studies' ? ` for ${opt}` : ''}, and how far Stats gets with each.</p>
            <div className="methods">
              {tree?.tests.filter((t) => t.opts.includes(opt)).map((t) => (
                <button key={t.id} className={`method ${testId === t.id ? 'on' : ''}`} onClick={() => pickTest(t)}>
                  <span className="mname">{t.title}</span>
                  <span className="mabout">{t.params.length} parameter{t.params.length > 1 ? 's' : ''}{t.from?.[opt] ? ` · as described under ${t.from[opt]}` : ''}</span>
                  <span className="mtags"><span className={`label label-${t.status}`}>{STATUS_LABEL[t.status]}</span></span>
                </button>
              ))}
            </div>
          </Step>
        )}

        {cat && (
          <Step n={num('method')} title="Method" state={stateOf('method')} onChange={() => reopen('method')}
                summary={spec ? `${spec.name}${chosen.length ? ` · ${chosen.length} parameter${chosen.length > 1 ? 's' : ''}` : ''}` : ''}>
            {test ? (
              <>
                <p className="muted">FDA's words for each parameter. Those ticked run together in one upload. A method is pre-filled only where FDA or a reference it cites states one.</p>
                {test.params.map((p, i) => (
                  <Param key={i} p={p} on={ticked[i] !== false} onTick={(v) => setTicked({ ...ticked, [i]: v })} psgUrl={psg.url} labels={byId} active={p.method === method} />
                ))}
                {methodIds.length > 0 && (
                  <div className="presets" role="group" aria-label="Method">
                    {methodIds.map((id) => (
                      <button key={id} className={`preset ${method === id ? 'on' : ''}`} aria-pressed={method === id} onClick={() => useMethod(id)}>{byId[id]?.name || id}</button>
                    ))}
                  </div>
                )}
                <details className="about"><summary>Other methods Stats has</summary>{methodGrid}</details>
                {about}
                <Nav onBack={() => setStage('test')} onNext={() => go('criteria')} next="Next: criteria" can={!!spec} />
              </>
            ) : (
              <>
                {methodGrid}
                {about}
                {spec && <Nav onNext={() => go('criteria')} next="Next: criteria" />}
              </>
            )}
          </Step>
        )}

        {cat && (
          <Step n={num('criteria')} title="Criteria" state={stateOf('criteria')} onChange={() => reopen('criteria')}
                summary={critChanged ? 'Adjusted from the standard' : fda ? "FDA's criteria" : 'Standard'}>
            {spec && (
              <>
                <p className="muted">{criteria.length > 0
                  ? (fda ? "Pre-filled with FDA's limits for this parameter. A change gives an adjusted result, with the standard one beside it."
                    : 'Pre-filled with the standard. A change gives an adjusted result, with the standard one beside it.')
                  : 'Fixed for this method.'}</p>
                {spec.presets.length > 0 && (
                  <div className="presets" role="group" aria-label="Common limits">
                    {spec.presets.map((p) => (
                      <button key={p.label} className={`preset ${presetOn(p) ? 'on' : ''}`} aria-pressed={presetOn(p)}
                              onClick={() => setSettings({ ...settings, ...p.set })}>{p.label}</button>
                    ))}
                  </div>
                )}
                {criteria.length > 0 && (
                  <div className="settings">
                    {criteria.map((i) => (
                      <Setting key={i.name} spec={i} value={settings[i.name]} dflt={i.default}
                               onChange={(v) => setSettings({ ...settings, [i.name]: v })} />
                    ))}
                  </div>
                )}
                {spec.id === 'pbe' && <ThetaP limit={currentOf(inputOf('limit'))} eps={currentOf(inputOf('epsilon'))} />}
                {spec.fixed.length > 0 && (
                  <dl className="fixed">
                    {spec.fixed.map((f) => (
                      <div key={f.label}><dt>{f.label}</dt><dd>{f.value}<span className="small muted"> {f.reason}</span></dd></div>
                    ))}
                  </dl>
                )}
                {hasWhy && (critChanged || whyNeeded) && (
                  <div className="setting wide">
                    <label htmlFor="set-why" className="slabel">Justification{whyNeeded && <span className="req"> needed</span>}</label>
                    <textarea id="set-why" rows={2} maxLength={1000} value={settings.justification || ''}
                              placeholder={whyNeeded ? 'Needed for a limit other than the common ones; printed in the report' : 'Optional; printed in the report'}
                              onChange={(e) => setSettings({ ...settings, justification: e.target.value })} />
                  </div>
                )}
                <Nav onBack={() => setStage(prev('criteria'))} onNext={() => go('data')} next="Next: data" />
              </>
            )}
          </Step>
        )}

        {cat && (
          <Step n={num('data')} title="Data" state={stateOf('data')} onChange={() => reopen('data')}
                summary={card ? `${card.table.n_rows} rows · ${values.join(', ') || 'no values chosen'}` : spec && !needsData ? 'Numbers entered' : ''}>
            {spec && (
              <>
                {needsData && (
                  <>
                    <p className="muted">{spec.layout || `One row per value, with a column for each of: ${defaultRoles(spec.id).map((r) => lowerFirst(roleLabel(spec.id, r))).join(', ')}.`} Paste
                      from Excel, or upload CSV, text or .xlsx (up to 5 MB). The examples show the layout; copy one and replace the numbers.</p>
                    <textarea id="paste" value={paste} onChange={(e) => setPaste(e.target.value)} rows={7}
                              placeholder="Paste the table here, with its header row" spellCheck={false} />
                    <div className="row">
                      <button className="primary" disabled={!paste.trim() || !!busy}
                              onClick={() => readCard({ data: paste, filename: null })}>Read the table</button>
                      <label className="filebtn">
                        Upload a file
                        <input id="file" type="file" accept=".csv,.txt,.tsv,.xlsx,.xlsm"
                               onChange={async (e) => {
                                 const f = e.target.files?.[0]; e.target.value = ''
                                 if (f) { setPaste(''); await readCard(await api.readFile(f)) }
                               }} />
                      </label>
                      {/* The Ratio example is on the log scale, which an arithmetic row refuses. */}
                      {!(spec.id === 'ratio' && fda?.criteria.scale === 'arithmetic') && <button onClick={() => loadExample()} disabled={!!busy} title={`Source: ${spec.example?.title}`}>Use example data</button>}
                      {(spec.more_examples || []).map((x) => (
                        <button key={x.id} onClick={() => loadExample(x.id)} disabled={!!busy} title={`Source: ${x.title}`}>Example: {x.label}</button>
                      ))}
                    </div>
                    <ExampleSource s={exSrc} />
                  </>
                )}
                {needsData && card && (
                  <>
                    <h3>Which column is which</h3>
                    <p className="muted">{card.table.source}: {card.table.n_rows} rows, {card.table.columns.length} columns. Check each choice; nothing is used until you calculate.</p>
                    {card.table.notes.map((n) => <p key={n} className="note">{n}</p>)}
                    {card.card.notes.map((n) => <p key={n} className="note">{n}</p>)}
                    <div className="tablewrap">
                      <table className="preview">
                        <thead><tr>{card.table.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                        <tbody>{card.table.preview.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j}>{v}</td>)}</tr>)}</tbody>
                      </table>
                    </div>
                    <div className="grid">
                      {Object.keys(card.card.columns).filter((r) => r !== 'value').map((role) => (
                        <label key={role} className="field">
                          <span>{roleLabel(spec.id, role)}</span>
                          <select id={`role-${role}`} value={cols[role] || ''}
                                  onChange={(e) => setCols({ ...cols, [role]: e.target.value || null })}>
                            <option value="">{role === 'sequence' ? 'none (derived)' : role === 'stage' ? (spec.id === 'emd' ? 'none: one measurement' : spec.id === 'ivrt' ? 'none: first stage only' : 'none: one stage') : role === 'time' ? 'none: the values are slopes' : role === 'distance' || role === 'condition' ? 'none: one analysis' : role === 'conc' ? 'none' : spec.id === 'ratio' ? 'none' : 'choose…'}</option>
                            {card.table.columns.map((c) => <option key={c} value={c}>{c}</option>)}
                          </select>
                        </label>
                      ))}
                    </div>
                    <fieldset className="endpoints">
                      <legend className="slabel">{VALUE_NAMES[spec.id] || 'Values to analyse (each column is one endpoint)'}</legend>
                      <div className="row">
                        {card.table.columns.filter((c) => !usedCols.includes(c)).map((c) => (
                          <label key={c} className="check">
                            <input type="checkbox" id={`value-${c}`} checked={values.includes(c)}
                                   onChange={(e) => setValues(e.target.checked ? [...values, c] : values.filter((x) => x !== c))} />
                            {c}
                          </label>
                        ))}
                      </div>
                    </fieldset>
                    {Object.keys(codes).length > 0 && (
                      <div className="codes">
                        <span className="codes-title">Test or reference?</span>
                        {Object.keys(codes).map((raw) => (
                          <label key={raw} className="field inline">
                            <code>{raw}</code>
                            <select id={`code-${raw}`} value={codes[raw] || ''}
                                    onChange={(e) => setCodes({ ...codes, [raw]: e.target.value || null })}>
                              <option value="">choose…</option>
                              <option value="T">Test</option>
                              <option value="R">Reference</option>
                            </select>
                          </label>
                        ))}
                      </div>
                    )}
                    {card.card.questions.map((q) => <p key={q} className="question">{q}</p>)}
                  </>
                )}
                {(!needsData || card) && settingInputs.length > 0 && (
                  <>
                    <h3>Settings</h3>
                    <p className="muted">Each has a default; the i explains it. Changing one marked <span className="adj-mark">adjusts</span> gives an adjusted result, shown beside the standard one.</p>
                    {!needsData && <div className="row"><button onClick={() => loadExample()} disabled={!!busy} title={`Source: ${spec.example?.title}`}>Use example numbers</button></div>}
                    {!needsData && <ExampleSource s={exSrc} />}
                    <div className="settings">
                      {settingInputs.map((i) => (
                        <Setting key={i.name} spec={i} value={settings[i.name]} dflt={effDefault(i, settings, spec.inputs)}
                                 onChange={(v) => setSettings({ ...settings, [i.name]: v })} />
                      ))}
                    </div>
                  </>
                )}
                <div className="nav">
                  <button onClick={() => setStage('criteria')}>Back</button>
                  <button className="primary big" onClick={() => calculate()} disabled={!canCalculate}>Calculate</button>
                </div>
              </>
            )}
          </Step>
        )}

        {busy && <Loading text={busy} />}
        {error && <p className="error" role="alert">{error}</p>}

        {cat && !result && <Step n={num('result')} title="Result" state="locked" />}
        {result && <Results r={result} onPick={applyPicks} busy={!!busy} />}

        {cat && (
          <details className="about library">
            <summary>Reference library: every guidance and paper behind the methods</summary>
            <article className="report"><ReactMarkdown remarkPlugins={[remarkGfm]} components={MD}>{cat.references}</ReactMarkdown></article>
          </details>
        )}
      </main>

      <footer>
        <p>Pill-ot Stats v{__BUILD_VERSION__} · methods from published references, checked on every release · Not affiliated with FDA, EMA or WHO ·
          <a href="https://pill-ot.com" target="_blank" rel="noopener noreferrer"> Pill-ot Knows</a> answers what the guidance asks for.</p>
        <p className="footlinks">
          <button className="link" onClick={() => setDiscOpen((v) => !v)} aria-expanded={discOpen}>
            {discOpen ? 'Hide disclaimer' : 'Disclaimer'}</button>
          <span aria-hidden="true"> · </span>
          <a href="mailto:jernej.grmas@gmail.com">Contact: jernej.grmas@gmail.com</a>
        </p>
        {discOpen && <p className="disc">{cat?.disclaimer || 'Not validated for GxP use or for regulatory submissions.'} Your data
          is sent with each calculation, used and dropped; it is never stored or logged.</p>}
      </footer>
    </div>
  )
}

function defaultRoles(id) {
  if (['abe', 'mixed', 'rsabe', 'nti'].includes(id)) return ['subject', 'period', 'treatment', 'value']
  if (id === 'pbe') return ['product', 'batch', 'container', 'stage', 'distance', 'value']
  if (id === 'ratio') return ['product', 'value']
  if (id === 'ivrt') return ['product', 'cell', 'stage', 'time', 'value']
  if (id === 'emd') return ['product', 'batch', 'container', 'stage', 'size', 'value']
  if (id === 'langmuir') return ['product', 'replicate', 'conc', 'ceq', 'condition', 'value']
  if (['f2', 'bootf2'].includes(id)) return ['product', 'unit', 'time', 'value']
  return []
}

// A default that follows another setting (f2's early points follow the agency).
function effDefault(spec, settings, inputs) {
  if (!spec.default_by) return spec.default
  const [by, table] = spec.default_by
  const v = settings[by] ?? inputs.find((x) => x.name === by)?.default
  return table[v] ?? spec.default
}

// A display of what the calculation will use; the result itself comes from the service.
function ThetaP({ limit, eps }) {
  const v = limit === 1.11 && eps === 0.01 ? 2.0891 : (Math.log(limit) ** 2 + eps) / 0.01
  return <p className="theta">θP = ((ln {limit})² + {eps}) / 0.01 = {v.toFixed(4)}</p>
}

// The four lines behind every setting (E9): on hover, and on tap for a phone.
function Info({ e, label }) {
  const [open, setOpen] = useState(false)
  if (!e) return null
  return (
    <span className={`info ${open ? 'open' : ''}`}>
      <button type="button" className="i" aria-label={`Explain: ${label}`} aria-expanded={open}
              onClick={() => setOpen(!open)}>i</button>
      <span className="tip" role="note">
        <span><b>What it is.</b> {e.what}</span>
        <span><b>Effect.</b> {e.effect}</span>
        <span><b>Standard.</b> {e.standard}</span>
        <span><b>Source.</b> {e.source.url
          ? <a href={e.source.url} target="_blank" rel="noreferrer">{e.source.text}</a> : e.source.text}</span>
      </span>
    </span>
  )
}

function Setting({ spec, value, onChange, dflt }) {
  const id = `set-${spec.name}`
  const shown = value === undefined ? dflt : value
  let control
  if (spec.kind === 'bool') {
    control = <input id={id} type="checkbox" checked={!!shown} onChange={(e) => onChange(e.target.checked)} />
  } else if (spec.kind === 'choice') {
    control = (
      <select id={id} value={shown ?? ''} onChange={(e) => {
        const raw = e.target.value
        onChange(spec.choices.some((c) => typeof c === 'number') ? Number(raw) : raw)
      }}>
        {spec.choices.map((c) => <option key={c} value={c}>{c}</option>)}
      </select>
    )
  } else if (spec.kind === 'exclusions') {
    const list = value || []
    control = (
      <div className="excl">
        {list.map((e, k) => (
          <div key={k} className="row">
            <input id={`${id}-s${k}`} placeholder="subject" value={e.subject}
                   onChange={(ev) => onChange(list.map((x, j) => j === k ? { ...x, subject: ev.target.value } : x))} />
            <input id={`${id}-r${k}`} className="grow" placeholder="reason (required)" value={e.reason}
                   onChange={(ev) => onChange(list.map((x, j) => j === k ? { ...x, reason: ev.target.value } : x))} />
            <button onClick={() => onChange(list.filter((_, j) => j !== k))} aria-label="Remove">✕</button>
          </div>
        ))}
        <button onClick={() => onChange([...list, { subject: '', reason: '' }])}>Exclude a subject</button>
      </div>
    )
  } else {
    control = (
      <input id={id} type="number" step="any" min={spec.min ?? undefined} max={spec.max ?? undefined}
             value={value ?? ''} placeholder={spec.default === null ? (spec.required ? 'needed' : 'optional') : String(spec.default)}
             onChange={(e) => onChange(e.target.value === '' ? '' : Number(e.target.value))} />
    )
  }
  return (
    <div className={`setting ${spec.kind === 'exclusions' ? 'wide' : ''}`}>
      <div className="shead">
        <label htmlFor={id} className="slabel">
          {spec.label}{spec.required && <span className="req"> needed</span>}
          {spec.adjusts && <span className="adj-mark"> adjusts</span>}
        </label>
        <Info e={spec.explain} label={spec.label} />
      </div>
      {control}
    </div>
  )
}

// Nice round numbers for an axis.
function ticks(lo, hi) {
  const raw = (hi - lo) / 5
  const mag = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((v) => v >= raw)
  const out = []
  for (let t = Math.ceil(lo / step) * step; t <= hi + step * 1e-6; t += step) out.push(t)
  return { out, dec: Math.max(0, -Math.floor(Math.log10(step) + 1e-9) + (Math.abs(step / mag - 2.5) < 1e-9 ? 1 : 0)) }
}

// Every value as a point, to see the data and spot outliers (R1). One scale, one chart.
function DataPlot({ plain, scale, title }) {
  const [hit, setHit] = useState(null)
  const get = (p) => (scale === 'ln' ? p.ln : p.x)
  const pts = plain.points.filter((p) => get(p) !== null)
  if (!pts.length) return null
  const vs = pts.map(get)
  let lo = Math.min(...vs), hi = Math.max(...vs)
  const pad = (hi - lo || Math.abs(hi) || 1) * 0.08
  lo -= pad; hi += pad
  const W = 640, H = 240, L = 56, R = 10, T = 12, B = 34
  const cw = (W - L - R) / plain.categories.length
  const cx = (i) => L + cw * (i + 0.5)
  const sy = (v) => T + (H - T - B) * (1 - (v - lo) / (hi - lo))
  const { out: yt, dec } = ticks(lo, hi)
  const seen = {}
  const spread = Math.min(cw * 0.32, 24)
  const skip = plain.categories.length > 16 ? 2 : 1
  return (
    <figure className="plot">
      <figcaption>
        <b>{title}</b>
        <span className="legend">
          <span><i className="dot t" />Test</span><span><i className="dot r" />Reference</span>
          <span><i className="bar" />Mean</span><span><i className="dot out" />Possible outlier</span>
        </span>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${title}: every value by group, with the group mean`}>
        {yt.map((t) => (
          <g key={t}>
            <line x1={L} x2={W - R} y1={sy(t)} y2={sy(t)} className="grid" />
            <text x={L - 7} y={sy(t) + 4} textAnchor="end" className="tick">{t.toFixed(dec)}</text>
          </g>
        ))}
        {plain.categories.map((c, i) => (
          <text key={c.label} x={cx(i)} y={H - 12} textAnchor="middle" className="tick">{i % skip === 0 ? c.short : ''}</text>
        ))}
        {pts.map((p, k) => {
          const j = (seen[p.c] = (seen[p.c] || 0) + 1)
          const x = cx(p.c) + (((j * 7) % 11) - 5) / 5 * spread
          const y = sy(get(p))
          return (
            <g key={k} onMouseEnter={() => setHit(p)} onMouseLeave={() => setHit(null)} onClick={() => setHit(p)}>
              <circle cx={x} cy={y} r="9" fill="transparent" />
              <circle cx={x} cy={y} r={p.out ? 5 : 4} className={p.out ? 'pt out' : `pt ${p.p === 'T' ? 't' : 'r'}`} />
            </g>
          )
        })}
        {plain.categories.map((c, i) => {
          const m = scale === 'ln' ? c.mean_ln : c.mean
          if (m === null) return null
          return <line key={c.label} x1={cx(i) - cw * 0.42} x2={cx(i) + cw * 0.42} y1={sy(m)} y2={sy(m)} className="meanline" />
        })}
      </svg>
      <p className="readout">{hit
        ? `${hit.p === 'T' ? 'Test' : 'Reference'}, ${hit.id}: ${fmt(scale === 'ln' ? hit.ln : hit.x)}${hit.out ? ' (possible outlier)' : ''}`
        : 'Hover or tap a point to see which unit it is.'}</p>
    </figure>
  )
}

// Size profiles (EMD): the mean test and reference profiles, each profile scaled to 100%, sizes on a log axis.
function ProfilePlot({ prof }) {
  const [hit, setHit] = useState(null)
  const xs = prof.sizes.map((s) => (prof.log ? Math.log10(s) : s))
  const ys = [...prof.T, ...prof.R]
  const x0 = Math.min(...xs), x1 = Math.max(...xs)
  const hi = Math.max(...ys) * 1.08 || 1
  const W = 640, H = 240, L = 56, R = 10, T = 12, B = 34
  const sx = (v) => L + (W - L - R) * ((v - x0) / (x1 - x0 || 1))
  const sy = (v) => T + (H - T - B) * (1 - v / hi)
  const { out: yt, dec } = ticks(0, hi)
  const xt = prof.log
    ? Array.from({ length: Math.floor(x1) - Math.ceil(x0) + 1 }, (_, i) => Math.ceil(x0) + i)
    : ticks(x0, x1).out
  const line = (vals) => vals.map((v, i) => `${i ? 'L' : 'M'}${sx(xs[i]).toFixed(1)},${sy(v).toFixed(1)}`).join(' ')
  return (
    <figure className="plot">
      <figcaption>
        <b>Mean size profiles</b>
        <span className="legend"><span><i className="dot t" />Test</span><span><i className="dot r" />Reference</span></span>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Mean size profile of the test and of the reference, each profile scaled to 100%">
        {yt.map((t) => (
          <g key={t}>
            <line x1={L} x2={W - R} y1={sy(t)} y2={sy(t)} className="grid" />
            <text x={L - 7} y={sy(t) + 4} textAnchor="end" className="tick">{t.toFixed(dec)}</text>
          </g>
        ))}
        {xt.map((t) => (
          <text key={t} x={sx(t)} y={H - 12} textAnchor="middle" className="tick">{prof.log ? fmt(10 ** t) : fmt(t)}</text>
        ))}
        <path d={line(prof.R)} className="pline r" />
        <path d={line(prof.T)} className="pline t" />
        {xs.map((x, i) => (
          <rect key={i} x={sx(x) - 4} y={T} width="8" height={H - T - B} fill="transparent"
                onMouseEnter={() => setHit(i)} onMouseLeave={() => setHit(null)} onClick={() => setHit(i)} />
        ))}
      </svg>
      <p className="readout">{hit === null
        ? 'Hover or tap the chart to read a bin. Each profile is scaled to 100% before averaging.'
        : `Size ${fmt(prof.sizes[hit])}: test ${fmt(prof.T[hit])}%, reference ${fmt(prof.R[hit])}%`}</p>
    </figure>
  )
}

function Plain({ p }) {
  if (!p) return null
  return (
    <div className="plain">
      <h3>Plain statistics</h3>
      {p.notes.map((n) => <p key={n} className={n.includes('outlier') ? 'warn' : 'note'}>{n}</p>)}
      <div className="tablewrap">
        <table className="stats">
          <thead><tr><th>Group</th><th>n</th><th>Arith. mean</th><th>Geom. mean</th><th>SD</th><th>CV %</th><th>Min</th><th>Max</th></tr></thead>
          <tbody>{p.groups.map((g) => (
            <tr key={g.label} className={g.label.endsWith(', all') ? 'total' : ''}>
              <th scope="row">{g.label}</th><td>{g.n}</td><td>{fmt(g.mean)}</td><td>{fmt(g.gm)}</td><td>{fmt(g.sd)}</td>
              <td>{g.cv === null ? '-' : g.cv.toFixed(1)}</td><td>{fmt(g.min)}</td><td>{fmt(g.max)}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      {p.ratios.length > 0 && (
        <div className="tablewrap">
          <table className="stats">
            <thead><tr><th>T/R</th><th>Of arithmetic means</th><th>Of geometric means</th></tr></thead>
            <tbody>{p.ratios.map((r) => <tr key={r.label}><th scope="row">{r.label}</th><td>{fmt(r.arithmetic)}</td><td>{fmt(r.geometric)}</td></tr>)}</tbody>
          </table>
        </div>
      )}
      {p.normality.length > 0 && (
        <div className="tablewrap">
          <table className="stats">
            <thead><tr><th>Shapiro-Wilk p</th><th>Raw values</th><th>ln values</th></tr></thead>
            <tbody>{p.normality.map((r) => <tr key={r.label}><th scope="row">{r.label}</th><td>{fmt(r.raw_p)}</td><td>{fmt(r.ln_p)}</td></tr>)}</tbody>
          </table>
        </div>
      )}
      {p.profiles && <ProfilePlot prof={p.profiles} />}
      {p.too_many_points
        ? <p className="note">Too many values to plot one by one; the table above describes them.</p>
        : <><DataPlot plain={p} scale="raw" title="The data as measured" /><DataPlot plain={p} scale="ln" title="The same data on the ln scale" /></>}
    </div>
  )
}

// One endpoint, or several from one upload (E8): a line each, then one at a time.
// Loading and calculating (S1): a small spinner, or a still dot when the user prefers less motion.
function Loading({ text }) {
  return (
    <p className="loading" role="status">
      <span className="spinner" aria-hidden="true" />
      <span>{text}…</span>
    </p>
  )
}

function Results({ r, onPick, busy }) {
  const [i, setI] = useState(0)
  if (!r.endpoints) return <Result r={r} onPick={onPick} busy={busy} />
  return (
    <>
      <section className="step result">
        <h2><span className="n">✓</span> Results by endpoint</h2>
        <div className="tablewrap">
          <table className="stats">
            <thead><tr><th>Endpoint</th><th>Result</th>{r.overview_columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
            <tbody>{r.overview.map((o) => (
              <tr key={o.endpoint}><th scope="row">{o.endpoint}</th>
                <td className={o.passed ? 'okc' : 'badc'}>{VERDICT[String(o.passed)]}{o.label === 'adjusted' ? ' (adjusted)' : ''}</td>
                {r.overview_columns.map((c) => <td key={c}>{fmt(o.numbers[c])}</td>)}</tr>
            ))}</tbody>
          </table>
        </div>
        <div className="row">
          <button className="primary" onClick={() => download(`pillot_stats_${r.method}_report.md`, r.report_md, 'text/markdown')}>
            Download the report for all endpoints (.md)</button>
        </div>
        <div className="presets" role="group" aria-label="Endpoint">
          {r.endpoints.map((e, k) => (
            <button key={e.endpoint} className={`preset ${k === i ? 'on' : ''}`} aria-pressed={k === i} onClick={() => setI(k)}>{e.endpoint}</button>
          ))}
        </div>
      </section>
      <Result key={r.endpoints[i].endpoint} r={r.endpoints[i]} onPick={onPick} busy={busy} />
    </>
  )
}

// Only on a finished result, and only what the primary analysis flagged (owner, 2026-11-08).
function OutlierPicker({ r, onPick, busy }) {
  const items = r.picker || []
  const [sel, setSel] = useState(() => Object.fromEntries(items.filter((x) => x.picked).map((x) => [x.key, true])))
  const [why, setWhy] = useState(items.find((x) => x.picked)?.reason || '')
  if (!items.length) return null
  const chosen = items.filter((x) => sel[x.key])
  const unit = r.plain?.unit_name || 'unit'
  return (
    <details className="picker" open={r.picked}>
      <summary>Exclude possible outliers and calculate again</summary>
      <p className="small muted">The primary analysis above uses every value. Excluding removes the whole {unit}, because
        the method needs all of its values. The result is then adjusted, with the result on all the data beside it.</p>
      {items.map((x) => (
        <label key={x.key} className="check block">
          <input type="checkbox" id={`pick-${x.key}`} checked={!!sel[x.key]}
                 onChange={(e) => setSel({ ...sel, [x.key]: e.target.checked })} />
          <span><b>{x.label}</b> <span className="small muted">{x.values.map((v) => `${v.id}: ${fmt(v.value)}`).join('; ')}</span></span>
        </label>
      ))}
      <label htmlFor={`why-${r.endpoint || 'one'}`} className="slabel">Reason{chosen.length > 0 && <span className="req"> needed</span>}</label>
      <textarea id={`why-${r.endpoint || 'one'}`} rows={2} maxLength={500} value={why} onChange={(e) => setWhy(e.target.value)}
                placeholder="Printed in the report" />
      <div className="row">
        <button className="primary" disabled={busy || chosen.length === 0 || !why.trim()}
                onClick={() => onPick(r.endpoint || '', chosen.map((x) => ({ key: x.key, reason: why.trim() })))}>
          Calculate without the selected</button>
        {r.picked && <button disabled={busy} onClick={() => { setSel({}); setWhy(''); onPick(r.endpoint || '', []) }}>
          Back to all the data</button>}
      </div>
    </details>
  )
}

function Result({ r, onPick, busy }) {
  const res = r.result
  const n = res.summary.n_evaluable
  const v = res.passed === null && n !== undefined ? `n = ${n}` : VERDICT[String(res.passed)]
  const [open, setOpen] = useState(false)
  return (
    <section className="step result" aria-live="polite">
      <h2><span className="n">✓</span> Result</h2>
      <div className={`verdict v-${res.passed === null ? 'noverdict' : res.passed ? 'pass' : 'fail'}`}>
        <span className="vword">{v}</span>
        <span className="vtext">{res.criterion}</span>
      </div>
      {r.psg_note && <p className="psgnote">{r.psg_note}</p>}
      {r.psg && !r.psg_note && <p className="small muted">Checked against PSG {r.psg.key} ({r.psg.ingredient}): this
        method is one the guidance asks for.</p>}
      <p className="labeltext"><Label label={r.label} /> {r.label_text}
        {r.base_label && <> The method itself is <Label label={r.base_label} />.</>}</p>
      {r.changes.length > 0 && (
        <div className="adjusted">
          <b>Changes from the standard method</b>
          <ul>{r.changes.map((c) => <li key={c}>{c}</li>)}</ul>
          <p><b>Standard result: {VERDICT[String(r.standard.passed)]}.</b> {r.standard.criterion}</p>
        </div>
      )}
      <Plain p={r.plain} />
      <OutlierPicker r={r} onPick={onPick} busy={busy} />
      <p className="mname">{res.method}</p>
      <div className="tablewrap">
        <table className="summary">
          <tbody>{Object.entries(res.summary).map(([k, x]) => <tr key={k}><th>{k}</th><td>{fmt(x)}</td></tr>)}</tbody>
        </table>
      </div>
      {res.notes.length > 0 && <ul className="notes">{res.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
      <div className="row">
        <button className="primary" onClick={() => download(`pillot_stats_${r.method}_report.md`, r.report_md, 'text/markdown')}>
          Download the report (.md)</button>
        {r.data_csv && <button onClick={() => download(`pillot_stats_${r.method}_data.csv`, r.data_csv, 'text/csv')}>
          Download the data as used (.csv)</button>}
        <button onClick={() => setOpen(!open)} aria-expanded={open}>{open ? 'Hide' : 'Show'} the full report</button>
      </div>
      {open && <article className="report"><ReactMarkdown remarkPlugins={[remarkGfm]} components={MD}>{r.report_md}</ReactMarkdown></article>}
      <p className="muted small">{res.disclaimer} Data SHA-256 {res.data_sha256.slice(0, 16)}…
        · Python {res.software.python}, numpy {res.software.numpy}, scipy {res.software.scipy}.</p>
    </section>
  )
}
