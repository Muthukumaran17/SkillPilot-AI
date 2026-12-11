import { apiRequest } from '../api/client'
import type { DatabaseDetailedHealth } from '../api/types'
import type { HealthResponse, LLMHealthStatus } from '../types/health'

export function fetchHealthStatus(signal?: AbortSignal): Promise<HealthResponse> {
  return apiRequest<HealthResponse>('/api/health', { signal })
}

export function fetchDatabaseHealthStatus(
  signal?: AbortSignal,
): Promise<DatabaseDetailedHealth> {
  return apiRequest<DatabaseDetailedHealth>('/api/health/db', { signal })
}

export function testExternalLlmConnection(signal?: AbortSignal): Promise<LLMHealthStatus> {
  return apiRequest<LLMHealthStatus>('/api/health/llm/test', {
    method: 'POST',
    signal,
  })
}

export function selectSafeLlmProvider(
  provider: 'ollama' | 'fallback',
  signal?: AbortSignal,
): Promise<LLMHealthStatus> {
  return apiRequest<LLMHealthStatus>('/api/health/llm/provider', {
    method: 'POST',
    body: { provider },
    signal,
  })
}
