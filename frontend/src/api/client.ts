const DEFAULT_API_BASE_URL = 'http://127.0.0.1:8000'

export function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL?.trim()
  const normalized = (configured || DEFAULT_API_BASE_URL)
    .trim()
    .replace(/\/+$/, '')
    .replace(/\/api$/i, '')
  return normalized || DEFAULT_API_BASE_URL
}

export class ApiError extends Error {
  readonly status: number
  readonly detail: string | null

  constructor(status: number, message: string, detail: string | null = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

interface ValidationErrorItem {
  loc?: Array<string | number>
  msg?: string
}

function extractFastApiDetail(payload: unknown): string | null {
  if (!payload || typeof payload !== 'object') {
    return null
  }
  const record = payload as { detail?: unknown; error?: unknown }
  if (typeof record.detail === 'string') {
    return typeof record.error === 'string' && record.error
      ? `${record.detail}: ${record.error}`
      : record.detail
  }
  if (Array.isArray(record.detail)) {
    const parts = record.detail
      .map((item) => {
        const entry = item as ValidationErrorItem
        const field = Array.isArray(entry.loc)
          ? entry.loc.filter((part) => part !== 'body').join('.')
          : ''
        return field ? `${field}: ${entry.msg ?? 'invalid value'}` : entry.msg ?? ''
      })
      .filter(Boolean)
    return parts.length > 0 ? parts.join('; ') : null
  }
  return null
}

const STATUS_MESSAGES: Record<number, string> = {
  400: 'Invalid request parameters.',
  401: 'Authentication required. Please sign in to continue.',
  403: 'You do not have permission to access this student resource.',
  404: 'Requested record was not found or belongs to another student.',
  409: 'This record conflicts with an existing entry.',
  422: 'Validation failed. Please review the entered values.',
  503: 'Backend database service is currently unavailable.',
}

export function formatHttpErrorMessage(status: number, detail: string | null): string {
  const fallback = STATUS_MESSAGES[status] ?? `Request failed with HTTP ${status}.`
  if (!detail) {
    return fallback
  }
  if (status === 409 || status === 422 || status === 404 || status === 400) {
    return detail
  }
  return `${fallback} (${detail})`
}

const inflightGetRequests = new Map<string, Promise<unknown>>()

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'
  body?: unknown
  signal?: AbortSignal
  query?: Record<string, string | number | undefined | null>
}

export function buildQueryString(
  query?: Record<string, string | number | undefined | null>,
): string {
  if (!query) {
    return ''
  }
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== '') {
      params.set(key, String(value))
    }
  }
  const serialized = params.toString()
  return serialized ? `?${serialized}` : ''
}

async function executeRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal, query } = options
  const url = `${getApiBaseUrl()}${path}${buildQueryString(query)}`

  const headers: Record<string, string> = {
    Accept: 'application/json',
  }
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
  }

  let response: Response
  try {
    response = await fetch(url, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    })
  } catch (err) {
    if ((err as Error).name === 'AbortError') {
      throw err
    }
    throw new ApiError(
      0,
      'Unable to reach SkillPilot backend API. Verify the FastAPI server is running.',
      err instanceof Error ? `${err.message} (${url})` : url,
    )
  }

  if (response.status === 204) {
    return undefined as T
  }

  let parsedBody: unknown = null
  const contentType = response.headers.get('content-type') ?? ''
  if (contentType.includes('application/json')) {
    try {
      parsedBody = await response.json()
    } catch {
      parsedBody = null
    }
  }

  if (!response.ok) {
    const detail = extractFastApiDetail(parsedBody)
    throw new ApiError(response.status, formatHttpErrorMessage(response.status, detail), detail)
  }

  return parsedBody as T
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const method = options.method ?? 'GET'
  if (method === 'GET' && !options.signal) {
    const key = `${path}${buildQueryString(options.query)}`
    const existing = inflightGetRequests.get(key)
    if (existing) {
      return existing as Promise<T>
    }
    const pending = executeRequest<T>(path, options).finally(() => {
      inflightGetRequests.delete(key)
    })
    inflightGetRequests.set(key, pending)
    return pending
  }

  return executeRequest<T>(path, options)
}

export function clearInflightRequests(): void {
  inflightGetRequests.clear()
}
