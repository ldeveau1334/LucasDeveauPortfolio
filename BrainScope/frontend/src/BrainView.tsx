import { useEffect, useRef, useState, type KeyboardEvent, type RefObject } from 'react'
import type { Atlas, RunResult } from './api'
import { BrainScene } from './brainScene'

interface Props {
  atlas: Atlas
  run: RunResult | null
  selected: string | null
  /** Current step, including fractions, kept up to date by the playback loop. */
  position: RefObject<number>
  onSelect: (id: string) => void
}

const KEYS: Record<string, [turn: number, tilt: number, zoom: number]> = {
  ArrowLeft: [-0.15, 0, 1],
  ArrowRight: [0.15, 0, 1],
  ArrowUp: [0, -0.15, 1],
  ArrowDown: [0, 0.15, 1],
  '+': [0, 0, 0.9],
  '=': [0, 0, 0.9],
  '-': [0, 0, 1.1],
}

export function BrainView({ atlas, run, selected, position, onSelect }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const scene = useRef<BrainScene | null>(null)
  const current = useRef({ run, onSelect })
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    current.current = { run, onSelect }
  }, [run, onSelect])

  useEffect(() => {
    let frame = 0
    let view: BrainScene
    try {
      view = new BrainScene(container.current!, atlas, (id) => current.current.onSelect(id))
    } catch {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- only known once WebGL is tried
      setFailed(true)
      return
    }
    scene.current = view
    const draw = () => {
      view.render(current.current.run, position.current)
      frame = requestAnimationFrame(draw)
    }
    draw()
    return () => {
      cancelAnimationFrame(frame)
      scene.current = null
      view.dispose()
    }
  }, [atlas, position])

  useEffect(() => scene.current?.select(selected), [selected, atlas])

  function handleKey(event: KeyboardEvent) {
    const move = KEYS[event.key]
    if (!move || event.metaKey || event.ctrlKey) return
    event.preventDefault()
    scene.current?.move(...move)
  }

  if (failed) {
    return (
      <p className="no-3d" role="status">
        The 3D brain needs WebGL, which is not available in this browser. The region list, explanations
        and summary still work.
      </p>
    )
  }
  return (
    <div
      ref={container}
      className="canvas"
      tabIndex={0}
      role="group"
      aria-label="3D brain. Arrow keys turn it, plus and minus zoom. Use the region menu to choose a region by keyboard."
      onKeyDown={handleKey}
    />
  )
}
