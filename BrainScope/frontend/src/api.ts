export interface Source {
  id: string
  title: string
  url: string
}

export interface RegionInfo {
  id: string
  name: string
  job: string
  baseline: number
  sources: Source[]
}

export interface Connection {
  source: string
  target: string
  type: 'excitatory' | 'inhibitory'
  crossing: 'same' | 'opposite'
  modulatory: boolean
}

export interface Atlas {
  regions: RegionInfo[]
  connections: Connection[]
}

export interface Example {
  id: string
  text: string
}

export interface RegionResult {
  id: string
  score: number
  left: number
  right: number
  why: string
}

export interface RunResult {
  step_ms: number
  steps: number
  region_ids: string[]
  /** activity[step][region * 2 + side], side 0 = left, 1 = right */
  activity: number[][]
  /** connection_signals[step][connection * 2 + side of the target] */
  connection_signals: number[][]
  /** Sorted by largest average change from baseline. */
  regions: RegionResult[]
  summary: string
}

export type SimulateRequest = { prompt: string } | { example_id: string }

export class ApiError extends Error {
  readonly code: string
  readonly retryable: boolean

  constructor(code: string, message: string, retryable: boolean) {
    super(message)
    this.code = code
    this.retryable = retryable
  }
}

const BASE = (import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000').replace(/\/$/, '')

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  let body
  try {
    response = await fetch(BASE + path, init)
    body = await response.json()
  } catch {
    throw new ApiError(
      'server_unreachable',
      'The BrainScope server cannot be reached. Check that it is running, then retry.',
      true,
    )
  }
  if (!response.ok) {
    const { code, message, retryable } = body.error ?? {}
    throw new ApiError(code ?? 'unknown', message ?? 'Something went wrong.', retryable ?? true)
  }
  return body
}

export const getAtlas = () => request<Atlas>('/api/regions')
export const getExamples = () => request<Example[]>('/api/examples')
export const simulate = (body: SimulateRequest) =>
  request<RunResult>('/api/simulate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
