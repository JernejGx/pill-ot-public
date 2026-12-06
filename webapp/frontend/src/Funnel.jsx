// Funnel.jsx — how a list answer cut the corpus: "2,450 FDA guidances → 56 Inhalation →
// 51 population bioequivalence (PBE)".
//
// It is the visible proof of the one thing Pill-ot does that a chat over a few retrieved
// passages cannot: it read every guidance, and can say how the set was narrowed. Every
// number comes from the server (funnel_for in the engine) - nothing here is estimated.
// Each step appears in turn and its count runs down from the step before it, once, when
// the answer starts; after that it is a plain provenance line above the answer.
import { useEffect, useState } from 'react'

const STEP_MS = 420           // one step after another
const COUNT_MS = 520          // a count running down to its value

const still = () => {
  try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches || document.hidden }
  catch { return true }
}

function Count({ from, to, run }) {
  const [v, setV] = useState(run ? from : to)
  useEffect(() => {
    if (!run) return
    let raf = 0
    const t0 = performance.now()
    const tick = (now) => {
      const p = Math.min(1, (now - t0) / COUNT_MS)
      const eased = 1 - Math.pow(1 - p, 3)
      setV(Math.round(from + (to - from) * eased))
      if (p < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    // Never leave a wrong number on screen: if frames are paused (a hidden or throttled
    // view), a timer lands the true value anyway.
    const land = setTimeout(() => { cancelAnimationFrame(raf); setV(to) }, COUNT_MS + 150)
    return () => { cancelAnimationFrame(raf); clearTimeout(land) }
  }, [from, to, run])
  return <b>{(run ? v : to).toLocaleString()}</b>
}

export default function Funnel({ steps, animate = true }) {
  const run = animate && !still()
  const [shown, setShown] = useState(run ? 1 : steps.length)
  useEffect(() => {
    if (!run || shown >= steps.length) return
    const t = setTimeout(() => setShown(s => s + 1), STEP_MS)
    return () => clearTimeout(t)
  }, [run, shown, steps.length])

  if (!steps?.length) return null
  return (
    <div className="funnel" aria-label={steps.map(s => `${s.n} ${s.label}`).join(', then ')}>
      {steps.slice(0, shown).map((s, i) => (
        <span key={i} className={`funnel-step${i === steps.length - 1 ? ' last' : ''}`}>
          {i > 0 && <span className="funnel-arrow" aria-hidden="true">→</span>}
          <Count from={i ? steps[i - 1].n : s.n} to={s.n} run={run && i > 0} />
          <span className="funnel-label">{s.label}</span>
        </span>
      ))}
    </div>
  )
}
