export interface LLMHealthStatus {
  configured_provider: string
  active_provider: string
  model: string
  base_url?: string
  ollama_connected?: boolean
  model_available?: boolean
  generation_verified?: boolean
  external_connected: boolean
  fallback_active: boolean
  status_code?: string
  available_providers?: string[]
  detail?: string | null
  checked_at?: string | null
}

export interface HealthResponse {
  status: 'healthy' | 'degraded'
  app_name: string
  version: string
  environment: string
  database: {
    status: 'connected' | 'disconnected'
    database: string
    detail?: string | null
  }
  llm_provider: string
  llm_status?: LLMHealthStatus | null
}
