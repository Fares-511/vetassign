import type {
  AssignmentRequest,
  CoverPageConfig,
  CuratedImage,
  DepartmentTemplate,
  FormattingConfig,
  GeneratedSection,
  HealthStatus,
  JobRecord,
  OutlineSection,
  Citation,
  SamplePrompt,
  SpeciesOption,
  SSEProgressEvent,
} from '../types/assignment'

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) {
    let message = `HTTP ${res.status}`
    try {
      const errData = await res.json()
      if (errData?.detail) {
        message = typeof errData.detail === 'string' ? errData.detail : JSON.stringify(errData.detail)
      }
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(message)
  }
  return res.json() as Promise<T>
}

export async function fetchHealth(): Promise<HealthStatus> {
  return requestJson<HealthStatus>('/api/health')
}

export async function fetchDepartments(): Promise<{
  departments: DepartmentTemplate[]
  species_options: SpeciesOption[]
  sample_prompts: SamplePrompt[]
}> {
  return requestJson('/api/departments')
}

export async function uploadLogo(file: File): Promise<{
  logo_id: string
  preview_url: string
  width: number
  height: number
}> {
  const form = new FormData()
  form.append('file', file)
  return requestJson('/api/uploads/logo', { method: 'POST', body: form })
}

export async function startPlanPhaseA(payload: AssignmentRequest): Promise<{
  job_id: string
  status: string
  stream_url: string
}> {
  return requestJson('/api/assignments/plan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function getJobRecord(jobId: string): Promise<JobRecord> {
  return requestJson(`/api/assignments/${encodeURIComponent(jobId)}`)
}

export async function startGeneratePhaseB(
  jobId: string,
  payload: {
    outline: OutlineSection[]
    citations: Citation[]
    images: CuratedImage[]
    cover?: CoverPageConfig
    formatting?: FormattingConfig
  },
): Promise<{ job_id: string; status: string; stream_url: string }> {
  return requestJson(`/api/assignments/${encodeURIComponent(jobId)}/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function swapCuratedImage(
  jobId: string,
  payload: { section_id: string; image_id?: string; custom_query?: string },
): Promise<{ image: CuratedImage; rebuilt_documents: boolean }> {
  return requestJson(`/api/assignments/${encodeURIComponent(jobId)}/swap-image`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function regenerateSingleSection(
  jobId: string,
  payload: { section_id: string; instruction?: string },
): Promise<{
  section: GeneratedSection
  formatted_references: string[]
  docx_url: string
  pdf_url: string
  pdf_engine_used?: string | null
}> {
  return requestJson(`/api/assignments/${encodeURIComponent(jobId)}/regenerate-section`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export function subscribeToJobStream(
  jobId: string,
  handlers: {
    onProgress: (evt: SSEProgressEvent) => void
    onPhaseAComplete?: (evt: SSEProgressEvent) => void
    onPhaseBComplete?: (evt: SSEProgressEvent) => void
    onError: (message: string) => void
  },
  afterId = 0,
): () => void {
  const query = afterId > 0 ? `?after_id=${encodeURIComponent(String(afterId))}` : ''
  const es = new EventSource(`/api/assignments/${encodeURIComponent(jobId)}/stream${query}`)
  let settled = false

  const parseData = (raw: MessageEvent): SSEProgressEvent | null => {
    try {
      return JSON.parse(raw.data) as SSEProgressEvent
    } catch {
      return null
    }
  }

  es.addEventListener('progress', (e) => {
    const parsed = parseData(e as MessageEvent)
    if (parsed) handlers.onProgress(parsed)
  })

  if (handlers.onPhaseAComplete) {
    es.addEventListener('phase_a_complete', (e) => {
      settled = true
      const parsed = parseData(e as MessageEvent)
      if (parsed) {
        handlers.onProgress(parsed)
        handlers.onPhaseAComplete?.(parsed)
      }
      es.close()
    })
  }

  if (handlers.onPhaseBComplete) {
    es.addEventListener('phase_b_complete', (e) => {
      settled = true
      const parsed = parseData(e as MessageEvent)
      if (parsed) {
        handlers.onProgress(parsed)
        handlers.onPhaseBComplete?.(parsed)
      }
      es.close()
    })
  }

  es.addEventListener('error', (e) => {
    const msgEvent = e as MessageEvent
    if (msgEvent.data) {
      settled = true
      const parsed = parseData(msgEvent)
      handlers.onError(parsed?.message || 'Pipeline error occurred.')
      es.close()
      return
    }
    if (!settled && es.readyState === EventSource.CLOSED) {
      handlers.onError('Lost connection to server stream.')
    }
  })

  return () => {
    settled = true
    es.close()
  }
}
