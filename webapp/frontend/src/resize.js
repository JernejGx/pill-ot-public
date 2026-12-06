// resize.js — draggable panel sizing, remembered between visits.
//
// Sizes go in localStorage, NOT sessionStorage: a layout you tuned is a UI preference
// like the theme, not session work. The session-only rule in PATHWAYS_PLAN.md is about
// lists — the user's curated judgement — and deliberately does not extend to chrome.

import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * @param storageKey  localStorage key
 * @param initial     default size in px
 * @param min,max     clamp
 * @param axis        'x' (width) or 'y' (height)
 * @param invert      true when dragging TOWARD the origin should grow the panel
 *                    (the references panel is anchored right, so leftward = wider)
 */
export function useResizable(storageKey, initial, { min, max, axis = 'x', invert = false }) {
  const [size, setSize] = useState(() => {
    const v = Number(localStorage.getItem(storageKey))
    return Number.isFinite(v) && v >= min && v <= max ? v : initial
  })
  const from = useRef(null)

  useEffect(() => {
    try { localStorage.setItem(storageKey, String(Math.round(size))) } catch { /* private mode */ }
  }, [storageKey, size])

  const onPointerDown = useCallback((e) => {
    e.preventDefault()
    from.current = { at: axis === 'x' ? e.clientX : e.clientY, size }
    // Pointer events cover mouse, pen and touch with one path. Listening on window (not
    // the handle) means the drag survives the cursor outrunning a 6px target.
    const move = (ev) => {
      if (!from.current) return
      const now = axis === 'x' ? ev.clientX : ev.clientY
      const delta = (now - from.current.at) * (invert ? -1 : 1)
      setSize(Math.min(max, Math.max(min, from.current.size + delta)))
    }
    const up = () => {
      from.current = null
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', up)
      // While dragging, the whole document keeps the resize cursor and stops selecting
      // text — otherwise a fast drag highlights the conversation instead of resizing.
      document.body.classList.remove('is-resizing')
    }
    document.body.classList.add('is-resizing')
    window.addEventListener('pointermove', move)
    window.addEventListener('pointerup', up)
  }, [size, min, max, axis, invert])

  // Double-click a handle to return it to the shipped default.
  const reset = useCallback(() => setSize(initial), [initial])

  return { size, onPointerDown, reset }
}

/**
 * Drag-to-dismiss for the mobile bottom sheets.
 *
 * The grab handle LOOKED draggable and only responded to a tap, which is worse than
 * having no handle at all: the affordance promised something the sheet did not do.
 * Dragging down now moves the sheet with the finger, and releasing past a threshold
 * closes it; anything less snaps back, so a hesitant drag never loses your place.
 *
 * Returns { dy, onPointerDown, dragging } — apply dy as a transform on the sheet.
 */
export function useSheetDrag(onClose, threshold = 90) {
  const [dy, setDy] = useState(0)
  const [dragging, setDragging] = useState(false)
  const from = useRef(null)

  const onPointerDown = useCallback((e) => {
    // Only a primary pointer, and never with a mouse — this is a touch affordance.
    if (e.button != null && e.button !== 0) return
    from.current = e.clientY
    setDragging(true)
    const move = (ev) => {
      if (from.current == null) return
      // Downward only. Rubber-banding upward would imply the sheet can grow, and it
      // cannot — its height is fixed.
      setDy(Math.max(0, ev.clientY - from.current))
    }
    const up = (ev) => {
      const travelled = from.current == null ? 0 : Math.max(0, ev.clientY - from.current)
      from.current = null
      setDragging(false)
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', up)
      window.removeEventListener('pointercancel', up)
      if (travelled > threshold) onClose()
      setDy(0)
    }
    window.addEventListener('pointermove', move, { passive: true })
    window.addEventListener('pointerup', up)
    window.addEventListener('pointercancel', up)
  }, [onClose, threshold])

  return { dy, dragging, onPointerDown }
}
