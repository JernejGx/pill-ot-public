// useSmoothText — show a streaming answer as a steady flow, not in bursts.
//
// The server hands text over in uneven chunks (a few words, then a paragraph at once), and
// every chunk used to land on screen the moment it arrived, re-rendering the whole answer.
// It read as jumps. Here the received text stays the source of truth (copy, export and the
// citation check read it unchanged); what is SHOWN catches up with it at an even pace, one
// animation frame at a time, and speeds up when it falls behind so it is never more than
// about CATCH_UP_S seconds late.
//
// Half-written Markdown is held back until it closes (see heal), so a bold word, a table
// row or a citation never flickers as raw syntax.
import { useEffect, useRef, useState } from 'react'

const BASE_CPS = 320          // characters per second when the answer is keeping pace
const CATCH_UP_S = 0.8        // never trail the received text by more than about this
const FRAME_MS = 33           // ~30 renders a second: smooth, and cheap on long answers
const STALL_MS = 600          // frames stalled this long -> show the rest at once

const reducedMotion = () => {
  try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches }
  catch { return false }
}

// Hold back Markdown that is still open at the end of the shown text.
export function heal(text) {
  let t = text
  // a citation or link being written: "[3", "[1, 4–", "[see"
  t = t.replace(/\[[^\]\n]{0,40}$/, '')
  // an unclosed bold / code span / display math
  for (const mark of ['**', '`', '$$']) {
    const n = t.split(mark).length - 1
    if (n % 2 === 1) t = t.slice(0, t.lastIndexOf(mark))
  }
  // a table: show it once its header and separator are in, and never a half row
  const lines = t.split('\n')
  let start = lines.length
  while (start > 0 && /^\s*\|/.test(lines[start - 1])) start--
  const tableLines = lines.length - start
  if (tableLines > 0) {
    const complete = /\|\s*$/.test(lines[lines.length - 1])
    const pipes = (s) => (s.match(/\|/g) || []).length
    const sep = lines[start + 1] || ''
    const hasSep = tableLines >= 2 && /^\s*\|[\s:|-]+\|\s*$/.test(sep)
      && pipes(sep) === pipes(lines[start])     // every column's separator is in
    if (!hasSep) t = lines.slice(0, start).join('\n')
    else if (!complete) t = lines.slice(0, -1).join('\n')
  }
  // a list marker or heading with nothing after it yet
  t = t.replace(/(^|\n)\s*(?:[-*+]|\d+\.|#{1,6})\s*$/, '$1')
  return t
}

// `animate`: this is a NEW answer, arriving now. Not the same as `streaming`: an answer
// can arrive whole in one network read (the text AND its 'done' in one batch), and then
// it is already finished at its first render - which is exactly when pacing matters most.
//
// When there is nothing to animate - an older message, a background tab, a flow that was
// cut short - the whole text is returned straight from render, with NO state update. The
// first version set state from an effect on every arriving chunk in a background tab (224
// times in one answer), which is wasted work and trips React's nested-update guard.
export function useSmoothText(full, streaming, animate = streaming) {
  const done = useRef(!animate || reducedMotion())   // flow finished, or never needed
  const pos = useRef(0)
  const [shown, setShown] = useState('')
  const fullRef = useRef(full)
  const raf = useRef(0)
  const lastTick = useRef(0)
  fullRef.current = full

  // Show everything from now on: once, and only if a flow was still running.
  const finish = () => {
    if (done.current) return
    done.current = true
    cancelAnimationFrame(raf.current); raf.current = 0
    setShown(fullRef.current)               // one render, so the full text appears
  }

  useEffect(() => {
    if (done.current || document.hidden || raf.current) return
    let last = performance.now(), lastPaint = 0
    lastTick.current = last
    const tick = (now) => {
      lastTick.current = now
      const target = fullRef.current.length
      const backlog = target - pos.current
      if (backlog <= 0) { raf.current = 0; setShown(fullRef.current); return }
      const cps = Math.max(BASE_CPS, backlog / CATCH_UP_S)
      pos.current = Math.min(target, pos.current + cps * (now - last) / 1000)
      last = now
      if (now - lastPaint >= FRAME_MS || pos.current >= target) {
        lastPaint = now
        // end on a word boundary, so words appear whole
        let n = Math.floor(pos.current)
        const sp = fullRef.current.slice(n, n + 16).search(/\s/)
        if (sp > 0 && n + sp <= target) n += sp
        setShown(fullRef.current.slice(0, n))
      }
      raf.current = requestAnimationFrame(tick)
    }
    raf.current = requestAnimationFrame(tick)
  }, [full])

  useEffect(() => {
    // A tab in the background gets no animation frames: the reader who switched away
    // comes back to the answer finished, not to a replay.
    const onVis = () => { if (document.hidden) finish() }
    document.addEventListener('visibilitychange', onVis)
    // Watchdog: frames can stall without the page being "hidden" (a throttled embedded
    // view, a busy machine). If the flow has not moved for STALL_MS while text is waiting,
    // show it all - an answer must never sit unseen behind an animation.
    const dog = setInterval(() => {
      if (raf.current && performance.now() - lastTick.current > STALL_MS) finish()
    }, STALL_MS / 2)
    return () => {
      document.removeEventListener('visibilitychange', onVis); clearInterval(dog)
      // Clear the handle too: a cancelled loop whose handle survives looks like a running
      // one, and the next mount (React dev mode mounts twice) would never start the flow.
      cancelAnimationFrame(raf.current); raf.current = 0
    }
  }, [])

  const still = done.current || document.hidden
  const caughtUp = still || shown.length >= full.length
  return {
    text: caughtUp ? full : heal(shown),
    caughtUp,
    live: streaming || !caughtUp,
  }
}
