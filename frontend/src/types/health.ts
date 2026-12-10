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
}
