import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import {
  ApiError,
  getAtlas,
  getExamples,
  simulate,
  type Atlas,
  type Example,
  type RegionInfo,
  type RunResult,
  type SimulateRequest,
} from './api'
import { BrainView } from './BrainView'
import { usePlayback } from './usePlayback'

const MAX_PROMPT = 500
const LIST_LENGTH = 10
const NOTICE =
  'Simplified educational model. Not a brain scan, and not medical advice. Timing is slowed down, and connection strengths are estimates.'

interface Failure {
  error: ApiError
  retry: () => void
}

const asApiError = (error: unknown) =>
  error instanceof ApiError ? error : new ApiError('unknown', 'Something went wrong.', true)

const signed = (value: number) => {
  const text = Math.abs(value * 100).toFixed(0)
  return text === '0' ? '0' : `${value < 0 ? '−' : '+'}${text}`
}

export function App() {
  const [atlas, setAtlas] = useState<Atlas | null>(null)
  const [examples, setExamples] = useState<Example[]>([])
  const [prompt, setPrompt] = useState('')
  const [loading, setLoading] = useState(false)
  const [failure, setFailure] = useState<Failure | null>(null)
  const [run, setRun] = useState<{ title: string; result: RunResult } | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const busy = useRef(false)
  const playback = usePlayback(run?.result.steps ?? 0)

  const load = useCallback(async () => {
    try {
      const [regions, list] = await Promise.all([getAtlas(), getExamples()])
      setAtlas(regions)
      setExamples(list)
      setFailure(null)
    } catch (error) {
      setFailure({ error: asApiError(error), retry: () => void load() })
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  async function start(request: SimulateRequest, title: string) {
    if (busy.current) return
    busy.current = true
    setLoading(true)
    setFailure(null)
    try {
      const result = await simulate(request)
      setRun({ title, result })
      playback.restart()
    } catch (error) {
      // Do not leave an earlier result on screen next to a prompt it does not belong to.
      setRun(null)
      setFailure({ error: asApiError(error), retry: () => void start(request, title) })
    } finally {
      busy.current = false
      setLoading(false)
    }
  }

  const text = prompt.trim()
  const length = [...text].length
  const canRun = length > 0 && length <= MAX_PROMPT && !loading && atlas !== null

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (canRun) void start({ prompt: text }, text)
  }

  const region = atlas?.regions.find((item) => item.id === selected)

  return (
    <div className="app">
      <header>
        <h1>BrainScope</h1>
        <form onSubmit={handleSubmit}>
          <label htmlFor="prompt">Describe an action, situation or thought</label>
          <div className="entry">
            <textarea
              id="prompt"
              rows={2}
              value={prompt}
              placeholder="Playing guitar while nervous"
              aria-describedby="counter"
              aria-invalid={length > MAX_PROMPT}
              onChange={(event) => setPrompt(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                  handleSubmit(event)
                }
              }}
            />
            <button type="submit" className="primary" disabled={!canRun}>
              {loading ? 'Running…' : 'Run'}
            </button>
          </div>
          <p id="counter" className={length > MAX_PROMPT ? 'counter over' : 'counter'}>
            {length} / {MAX_PROMPT}
            {length > MAX_PROMPT && ' characters. Shorten the text to run it.'}
          </p>
        </form>
        <div className="examples" role="group" aria-label="Example situations">
          {examples.map((example) => (
            <button
              key={example.id}
              type="button"
              disabled={loading}
              onClick={() => {
                setPrompt(example.text)
                void start({ example_id: example.id }, example.text)
              }}
            >
              {example.text}
            </button>
          ))}
        </div>
      </header>

      {failure && (
        <div
          className={failure.error.code === 'self_harm' ? 'message support' : 'message'}
          role="alert"
        >
          <p>{failure.error.message}</p>
          {failure.error.code === 'self_harm' && (
            <p>
              <a href="https://findahelpline.com" target="_blank" rel="noreferrer">
                Find a helpline
              </a>
            </p>
          )}
          {failure.error.retryable && (
            <button type="button" onClick={failure.retry}>
              Retry
            </button>
          )}
        </div>
      )}

      <main>
        <section className="stage" aria-label="Brain">
          {atlas && (
            <BrainView
              atlas={atlas}
              run={run?.result ?? null}
              selected={selected}
              position={playback.position}
              onSelect={setSelected}
            />
          )}
          <p className="key">
            <span className="rise">Larger, orange: above resting level</span>
            <span className="fall">Smaller, blue: below resting level</span>
          </p>
          {run && <Timeline run={run.result} playback={playback} />}
        </section>

        <aside>
          {run && atlas ? (
            <>
              <section>
                <h2>Summary</h2>
                <p className="title">{run.title}</p>
                <p>{run.result.summary}</p>
              </section>
              <RegionList
                atlas={atlas}
                run={run.result}
                step={playback.step}
                selected={selected}
                onSelect={setSelected}
              />
            </>
          ) : (
            <section>
              <p>Choose an example or describe a situation to see which parts of the brain respond.</p>
            </section>
          )}
          {atlas && (
            <section>
              <h2>Region</h2>
              <label htmlFor="region">Look at</label>
              <select
                id="region"
                value={selected ?? ''}
                onChange={(event) => setSelected(event.target.value || null)}
              >
                <option value="">Choose a region…</option>
                {atlas.regions.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
              {region && <RegionDetails region={region} run={run?.result ?? null} />}
            </section>
          )}
        </aside>
      </main>

      <footer>{NOTICE}</footer>
    </div>
  )
}

function Timeline({ run, playback }: { run: RunResult; playback: ReturnType<typeof usePlayback> }) {
  const time = (playback.step + 1) * run.step_ms
  return (
    <div className="timeline">
      <button type="button" onClick={playback.toggle}>
        {playback.playing ? 'Pause' : 'Play'}
      </button>
      <input
        type="range"
        aria-label="Timeline"
        aria-valuetext={`${time} milliseconds`}
        min={0}
        max={run.steps - 1}
        value={playback.step}
        onChange={(event) => playback.scrub(Number(event.target.value))}
      />
      <output>{time} ms</output>
    </div>
  )
}

interface ListProps {
  atlas: Atlas
  run: RunResult
  step: number
  selected: string | null
  onSelect: (id: string) => void
}

function RegionList({ atlas, run, step, selected, onSelect }: ListProps) {
  return (
    <section>
      <h2>Largest changes</h2>
      <p className="hint">
        Ranked by average change over the whole run. Numbers are points above or below resting level, on a
        0 to 100 scale.
      </p>
      <ol className="regions">
        {run.regions.slice(0, LIST_LENGTH).map((item) => {
          const column = run.region_ids.indexOf(item.id) * 2 + (item.right > item.left ? 1 : 0)
          const info = atlas.regions.find((entry) => entry.id === item.id)!
          const now = run.activity[step][column] - info.baseline
          return (
            <li key={item.id}>
              <button
                type="button"
                aria-pressed={selected === item.id}
                onClick={() => onSelect(item.id)}
              >
                <span className="name">
                  {info.name}
                  {item.score < 0 && <em> decrease</em>}
                </span>
                <span className="numbers">
                  now {signed(now)} · average {signed(item.score)}
                </span>
                <span className="track" aria-hidden="true">
                  <span
                    className={now < 0 ? 'bar fall' : 'bar rise'}
                    style={{ width: `${Math.min(100, Math.abs(now) * 100)}%` }}
                  />
                </span>
              </button>
            </li>
          )
        })}
      </ol>
    </section>
  )
}

function RegionDetails({ region, run }: { region: RegionInfo; run: RunResult | null }) {
  const result = run?.regions.find((item) => item.id === region.id)
  return (
    <div className="details" aria-live="polite">
      <h3>{region.name}</h3>
      <p>{region.job}</p>
      {result && (
        <>
          <h4>Why, for this situation</h4>
          <p>{result.why}</p>
          <p className="hint">
            Average change: left {signed(result.left)}, right {signed(result.right)}
          </p>
        </>
      )}
      <h4>Sources</h4>
      <ul>
        {region.sources.map((source) => (
          <li key={source.id}>
            <a href={source.url} target="_blank" rel="noreferrer">
              {source.title}
            </a>
          </li>
        ))}
      </ul>
    </div>
  )
}
