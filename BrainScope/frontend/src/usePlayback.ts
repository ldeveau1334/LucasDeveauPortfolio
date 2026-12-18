import { useEffect, useRef, useState } from 'react'

export const PLAY_SECONDS = 10

/** Moves through the steps of a run over PLAY_SECONDS. */
export function usePlayback(steps: number) {
  const position = useRef(0)
  const [step, setStep] = useState(0)
  const [playing, setPlaying] = useState(false)
  const last = Math.max(0, steps - 1)

  useEffect(() => {
    if (!playing) return
    let frame = 0
    let before: number | null = null
    const tick = (now: number) => {
      const elapsed = before === null ? 0 : now - before
      before = now
      position.current = Math.min(last, position.current + (elapsed / 1000) * (last / PLAY_SECONDS))
      setStep(Math.floor(position.current))
      if (position.current >= last) setPlaying(false)
      else frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [playing, last])

  function seek(to: number) {
    position.current = to
    setStep(to)
  }

  function toggle() {
    if (!playing && position.current >= last) seek(0)
    setPlaying(!playing)
  }

  function restart() {
    seek(0)
    setPlaying(true)
  }

  function scrub(to: number) {
    setPlaying(false)
    seek(to)
  }

  return { position, step, playing, toggle, restart, scrub }
}
