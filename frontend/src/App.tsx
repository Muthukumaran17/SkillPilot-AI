import { useEffect, useState } from 'react'
import { CheckCircle2, Database, RefreshCw, Server, Sparkles, XCircle } from 'lucide-react'
import { DashboardLayout } from './layouts/DashboardLayout'
import { fetchHealthStatus } from './services/healthService'
import type { HealthResponse } from './types/health'

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  const loadHealth = async (signal?: AbortSignal) => {
    setLoading(true)
    setError(null)
    try {
      const data = await fetchHealthStatus(signal)
      setHealth(data)
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        setError(err instanceof Error ? err.message : 'Unable to reach backend API')
        setHealth(null)
      }
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    void loadHealth(controller.signal)
    return () => controller.abort()
  }, [])

  const backendHealthy = error ? false : health ? health.status === 'healthy' : null
  const backendStatusLabel = loading
    ? 'Checking API connection...'
    : error
      ? 'Backend unreachable'
      : health?.database.status === 'connected'
        ? `API & MySQL connected (v${health.version})`
        : `API degraded · DB ${health?.database.status ?? 'unknown'}`

  return (
    <DashboardLayout backendStatusLabel={backendStatusLabel} backendHealthy={backendHealthy}>
      <section className="relative overflow-hidden rounded-2xl border border-slate-800/90 bg-gradient-to-br from-[#0F172A] via-[#0B1124] to-[#111936] p-6 sm:p-8 shadow-2xl">
        <div className="pointer-events-none absolute -right-24 -top-24 h-64 w-64 rounded-full bg-purple-600/15 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 left-1/3 h-64 w-64 rounded-full bg-cyan-500/10 blur-3xl" />

        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl space-y-3">
            <span className="inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3 py-1 text-xs font-medium text-cyan-300">
              <Sparkles className="h-3.5 w-3.5" />
              Adaptive Personal Learning Agent
            </span>
            <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-white">
              Campus Placement Companion Architecture Ready
            </h2>
            <p className="text-sm sm:text-base leading-relaxed text-slate-300">
              Phase 1 initializes the React + Vite + TypeScript dashboard shell, FastAPI service
              layer, MySQL persistence boundary, and modular multi-agent workspace.
            </p>
          </div>

          <button
            type="button"
            onClick={() => void loadHealth()}
            disabled={loading}
            className="inline-flex items-center justify-center gap-2 self-start rounded-xl border border-blue-500/40 bg-blue-600/20 px-4 py-2.5 text-sm font-medium text-blue-200 transition hover:bg-blue-600/30 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Verify Health Check
          </button>
        </div>
      </section>

      <section className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Backend API
            </span>
            <Server className="h-4 w-4 text-blue-400" />
          </div>
          <div className="mt-3 flex items-center gap-2.5">
            {error ? (
              <XCircle className="h-5 w-5 text-rose-400" />
            ) : (
              <CheckCircle2
                className={`h-5 w-5 ${health ? 'text-cyan-400' : 'text-slate-500'}`}
              />
            )}
            <p className="text-lg font-semibold text-white">
              {loading ? 'Connecting...' : error ? 'Offline' : health?.status ?? 'Unknown'}
            </p>
          </div>
          <p className="mt-2 text-xs text-slate-400">
            {error
              ? error
              : health
                ? `${health.app_name} v${health.version} (${health.environment})`
                : 'Awaiting /api/health response'}
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
              MySQL Persistence
            </span>
            <Database className="h-4 w-4 text-cyan-400" />
          </div>
          <div className="mt-3 flex items-center gap-2.5">
            {health?.database.status === 'connected' ? (
              <CheckCircle2 className="h-5 w-5 text-cyan-400" />
            ) : (
              <XCircle
                className={`h-5 w-5 ${loading ? 'text-slate-500' : 'text-amber-400'}`}
              />
            )}
            <p className="text-lg font-semibold text-white">
              {loading ? 'Checking...' : health?.database.status ?? 'Unavailable'}
            </p>
          </div>
          <p className="mt-2 text-xs text-slate-400">
            {health?.database.detail
              ? health.database.detail
              : `Target schema: ${health?.database.database ?? 'skillpilot_db'}`}
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5 sm:col-span-2 lg:col-span-1">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Agent Runtime Mode
            </span>
            <Sparkles className="h-4 w-4 text-purple-400" />
          </div>
          <p className="mt-3 text-lg font-semibold text-white">
            {health?.llm_provider ?? 'Configurable LLM'}
          </p>
          <p className="mt-2 text-xs text-slate-400">
            Orchestrator, Planning, Learning, Memory &amp; Adaptation modules scaffolded for Phase 2.
          </p>
        </div>
      </section>
    </DashboardLayout>
  )
}

export default App
