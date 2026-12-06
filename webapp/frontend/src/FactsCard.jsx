// FactsCard.jsx — what FDA's Orange Book says about the product(s) an answer is about:
// marketing status, the Reference Standard and where it sits among the strengths, approved
// generics, exclusivity, listed patents, a planned revision of the guidance.
//
// Every value comes from the server (sources.facts_event in the engine), which reads the
// weekly-refreshed Orange Book files; nothing here is computed or generated. It is shown
// apart from the answer on purpose: these are approval records, not guidance, and the
// source line says which FDA file and date they come from. Owner decisions 2026-10-04
// (docs/design/SOURCES_PLAN.md): patents are a count, the latest expiry and a link — never
// numbers; combinations are never ordered by strength.

const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const day = iso => {
  if (!iso || !/^\d{4}-\d\d-\d\d/.test(iso)) return iso || ''
  const [y, m, d] = iso.slice(0, 10).split('-')
  return `${+d} ${MON[+m - 1]} ${y}`
}
const POS = {
  highest: 'the highest strength', lowest: 'the lowest strength', middle: 'a middle strength',
  several: 'several strengths', 'all strengths': 'every strength',
}

function rsLine(p) {
  if (!p.rs?.length) return 'None listed in the Orange Book'
  const n = p.strengths?.length || 0
  const where = n > 1 && POS[p.rs_position] && p.rs_position !== 'all strengths' ? `, ${POS[p.rs_position]}` : ''
  if (p.rs_other?.length) {
    return <>
      Another product: {p.rs_other.map((o, i) => (
        <span key={i}>{i > 0 && '; '}<b>{o.trade}{o.form ? ` ${o.form}` : ''} {o.strength}</b> ({o.applicant}, {o.appl})</span>
      ))}{where}
    </>
  }
  if (p.rs_position === 'all strengths' || (p.rs.length > 1 && p.rs.length === n)) return 'Every strength'
  return <><b>{p.rs.join(', ')}</b>{where}</>
}

function Row({ label, children }) {
  return <div className="facts-row"><span className="facts-k">{label}</span><span className="facts-v">{children}</span></div>
}

function Product({ p }) {
  const g = p.generics || {}
  const pat = p.patents || {}
  return (
    <div className="facts-product">
      <div className="facts-head">
        <span className="facts-name"><b>{p.trade}</b> <span className="facts-sub">{p.product}</span></span>
        <span className={`facts-status${p.marketed ? '' : ' off'}`}>{p.marketed ? 'Marketed' : 'Discontinued'}</span>
      </div>
      <div className="facts-sub">{p.appl} · {p.applicant}{p.approved && /^\d/.test(p.approved) ? ` · approved ${day(p.approved)}` : ''}</div>
      <Row label="Reference Standard">{rsLine(p)}</Row>
      {p.strengths?.length > 0 && <Row label="Strengths">{p.strengths.join(', ')}</Row>}
      <Row label="Generics">
        {g.count
          ? <>{g.count} approved{g.te_codes?.length ? `, rated ${g.te_codes.join(', ')}` : ''}
              {g.first ? `; first ${day(g.first.date)} (${g.first.applicant})` : ''}
              {g.shared_brands?.length > 0 && <span className="facts-note"> Counted for this ingredient and form, across brands (also {g.shared_brands.join(', ')}).</span>}</>
          : 'None approved yet'}
      </Row>
      <Row label="Exclusivity">
        {p.exclusivity?.length
          ? p.exclusivity.map((e, i) => <span key={i}>{i > 0 && '; '}{i === 0 ? e.label.charAt(0).toUpperCase() + e.label.slice(1) : e.label} to {day(e.ends)}</span>)
          : 'None running'}
      </Row>
      <Row label="Patents">
        {pat.count
          ? <>{pat.count} listed, latest expiry {day(pat.latest_expiry)} · <a href={pat.url} target="_blank" rel="noopener noreferrer">details in the Orange Book</a></>
          : 'None listed'}
      </Row>
      {p.not_withdrawn_for_safety && (
        <Row label="Note">FDA determined it was not discontinued for safety or effectiveness reasons.</Row>
      )}
      {p.guidance_note && <Row label="Guidance">{p.guidance_note}</Row>}
      {p.planned_revision && (
        <Row label="Guidance">FDA plans a revision ({p.planned_revision.when}): {p.planned_revision.what}</Row>
      )}
    </div>
  )
}

export default function FactsCard({ facts }) {
  if (!facts?.products?.length) return null
  return (
    <section className="facts" aria-label="Orange Book facts">
      <div className="facts-title">From the Orange Book <span className="facts-sub">· approval records, not guidance</span></div>
      <div className="facts-grid">
        {facts.products.map(p => <Product key={p.key} p={p} />)}
      </div>
      <div className="facts-source">
        Source: <a href={facts.source?.url} target="_blank" rel="noopener noreferrer">{facts.source?.label || 'FDA Orange Book'}</a>
      </div>
    </section>
  )
}
