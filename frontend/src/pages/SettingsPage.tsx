import { useEffect, useState } from 'react'
import { Bot, Database, RefreshCw, Server, ShieldAlert } from 'lucide-react'
import { getApiBaseUrl } from '../api/client'
import type { DatabaseDetailedHealth } from '../api/types'
import { FeedbackBanner } from '../components/FeedbackBanner'
import {
  fetchDatabaseHealthStatus,
  selectSafeLlmProvider,
  testExternalLlmConnection,
} from '../services/healthService'
import type { HealthResponse, LLMHealthStatus } from '../types/health'

interface SettingsPageProps {
  health: HealthResponse | null
  healthError: string | null
  onRefreshHealth: () => Promise<void>
}

function formatOllamaBadge(llmCheck: LLMHealthStatus | null): { label: string; className: string } {
  if (llmCheck?.external_connected && llmCheck.generation_verified !== false) {
    return {
      label: 'Qwen 2.5 Local Verified (₹0 External API Cost)',
      className: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200',
    }
  }
  switch (llmCheck?.status_code) {
    case 'ollama_unavailable':
      return {
        label: 'Ollama Offline — Fallback Active',
        className: 'border-amber-500/50 bg-amber-500/15 text-amber-200',
      }
    case 'model_missing':
      return {
        label: 'qwen2.5:1.5b Missing in Ollama',
        className: 'border-rose-500/50 bg-rose-500/15 text-rose-200',
      }
    case 'model_blocked':
    case 'provider_blocked':
      return {
        label: 'Non-Allowed Model/Provider Blocked',
        className: 'border-rose-500/40 bg-rose-500/10 text-rose-200',
      }
    case 'timeout':
      return {
        label: 'Generation Timed Out — Fallback Active',
        className: 'border-amber-500/40 bg-amber-500/10 text-amber-200',
      }
    default:
      return {
        label: 'Deterministic Fallback Active',
        className: 'border-slate-700 bg-slate-800/70 text-slate-300',
      }
  }
}

export function SettingsPage({
  health,
  healthError,
  onRefreshHealth,
}: SettingsPageProps) {
  const [dbHealth, setDbHealth] = useState<DatabaseDetailedHealth | null>(null)
  const [dbError, setDbError] = useState<string | null>(null)
  const [llmCheck, setLlmCheck] = useState<LLMHealthStatus | null>(health?.llm_status ?? null)
  const [testingLlm, setTestingLlm] = useState(false)
  const [switchingProvider, setSwitchingProvider] = useState(false)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (health?.llm_status) {
      setLlmCheck(health.llm_status)
    }
  }, [health?.llm_status])

  const handleTestQwen = async () => {
    setTestingLlm(true)
    setDbError(null)
    try {
      const checked = await testExternalLlmConnection()
      setLlmCheck(checked)
      await onRefreshHealth()
    } catch (err) {
      setDbError(err instanceof Error ? err.message : 'Unable to test Qwen 2.5 via Ollama')
    } finally {
      setTestingLlm(false)
    }
  }

  const handleProviderSelect = async (provider: 'ollama' | 'fallback') => {
    setSwitchingProvider(true)
    setDbError(null)
    try {
      const updated = await selectSafeLlmProvider(provider)
      setLlmCheck(updated)
      await onRefreshHealth()
    } catch (err) {
      setDbError(err instanceof Error ? err.message : 'Unable to update provider selection')
    } finally {
      setSwitchingProvider(false)
    }
  }

  const loadDiagnostics = async (signal?: AbortSignal) => {
    setLoading(true)
    setDbError(null)
    try {
      const details = await fetchDatabaseHealthStatus(signal)
      setDbHealth(details)
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        setDbError(err instanceof Error ? err.message : 'Unable to fetch DB diagnostics')
      }
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    void loadDiagnostics(controller.signal)
    return () => controller.abort()
  }, [])

  const handleRefreshAll = async () => {
    await Promise.all([onRefreshHealth(), loadDiagnostics()])
  }

  const configuredProvider = llmCheck?.configured_provider ?? health?.llm_provider ?? 'fallback'
  const selectedProvider: 'ollama' | 'fallback' =
    configuredProvider === 'ollama' ? 'ollama' : 'fallback'
  const statusBadge = formatOllamaBadge(llmCheck)
  const isOllamaConnected = Boolean(llmCheck?.external_connected)
  const ollamaServiceLabel =
    selectedProvider === 'fallback'
      ? 'Paused (Fallback Selected)'
      : llmCheck?.ollama_connected
        ? 'Connected (Running)'
        : 'Unavailable'
  const modelAvailabilityLabel =
    selectedProvider === 'fallback'
      ? 'Not Checked (Fallback Mode)'
      : llmCheck?.model_available
        ? 'qwen2.5:1.5b Installed'
        : 'qwen2.5:1.5b Missing / Unreachable'

  return (
    <div className="space-y-6">
      {(healthError || dbError) && (
        <FeedbackBanner type="error" message={healthError ?? dbError ?? ''} />
      )}

      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between border-b border-slate-800/80 pb-4">
          <div>
            <h2 className="text-base font-semibold text-white">
              Backend &amp; MySQL System Diagnostics
            </h2>
            <p className="text-xs text-slate-400">
              Configured API Base URL: <code className="text-cyan-300">{getApiBaseUrl()}</code>
            </p>
          </div>
          <button
            type="button"
            onClick={() => void handleRefreshAll()}
            disabled={loading}
            className="inline-flex items-center gap-2 self-start rounded-xl border border-blue-500/40 bg-blue-600/20 px-4 py-2 text-xs font-medium text-blue-200 hover:bg-blue-600/30 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh Diagnostics
          </button>
        </div>

        <div className="mt-5 grid gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-slate-800 bg-[#070B19] p-4 space-y-2">
            <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-slate-400">
              <Server className="h-4 w-4 text-blue-400" />
              FastAPI Service
            </div>
            <p className="text-base font-semibold text-white">
              {health ? `${health.app_name} v${health.version}` : 'Unavailable'}
            </p>
            <p className="text-xs text-slate-400">
              Status: {health?.status ?? 'offline'} · Environment:{' '}
              {health?.environment ?? 'unknown'} · Active Mode: {health?.llm_provider ?? '—'}
            </p>
          </div>

          <div className="rounded-xl border border-slate-800 bg-[#070B19] p-4 space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-slate-400">
                <Bot className="h-4 w-4 text-purple-400" />
                Qwen 2.5 / Ollama Status
              </span>
              <button
                type="button"
                disabled={testingLlm || switchingProvider}
                onClick={() => void handleTestQwen()}
                className="rounded-lg border border-purple-500/40 bg-purple-500/10 px-2.5 py-0.5 text-[11px] font-medium text-purple-200 hover:bg-purple-500/20 disabled:opacity-50"
              >
                {testingLlm ? 'Testing...' : 'Test Qwen Connection'}
              </button>
            </div>

            <p
              className={`text-base font-semibold ${
                isOllamaConnected ? 'text-emerald-300' : 'text-amber-200'
              }`}
            >
              {isOllamaConnected
                ? 'Active provider: Ollama Local'
                : 'Fallback Active'}
            </p>

            <div className="space-y-1 text-xs text-slate-400">
              <p>
                Model:{' '}
                <span className="font-mono text-cyan-200">
                  {llmCheck?.model ?? 'deterministic-educational-engine'}
                </span>
              </p>
              <p>
                Local API address:{' '}
                <code className="text-slate-200">
                  {llmCheck?.base_url ?? 'http://127.0.0.1:11434'}
                </code>
              </p>
              <p>
                Ollama connection: <span className="text-slate-200">{ollamaServiceLabel}</span>
              </p>
              <p>
                Model availability: <span className="text-slate-200">{modelAvailabilityLabel}</span>
              </p>
            </div>

            <div className={`inline-flex rounded-md border px-2 py-0.5 text-[11px] ${statusBadge.className}`}>
              {statusBadge.label}
            </div>

            <div className="pt-1">
              <label htmlFor="safe-provider-select" className="block text-[11px] text-slate-400 mb-1">
                Provider Mode (Local Only)
              </label>
              <select
                id="safe-provider-select"
                aria-label="Provider Mode"
                disabled={switchingProvider || testingLlm}
                value={selectedProvider}
                onChange={(e) => void handleProviderSelect(e.target.value as 'ollama' | 'fallback')}
                className="w-full rounded-lg border border-slate-700/80 bg-[#0B1124] px-2.5 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none disabled:opacity-50"
              >
                <option value="ollama">Qwen 2.5 Local</option>
                <option value="fallback">Deterministic Fallback</option>
              </select>
            </div>

            {llmCheck?.detail && (
              <p className="text-[11px] text-slate-300 break-words">
                {isOllamaConnected ? 'Generation Test: ' : 'Fallback Reason: '}
                {llmCheck.detail}
              </p>
            )}
          </div>

          <div className="rounded-xl border border-slate-800 bg-[#070B19] p-4 space-y-2">
            <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-slate-400">
              <Database className="h-4 w-4 text-cyan-400" />
              MySQL Persistence
            </div>
            <p className="text-base font-semibold text-white">
              {dbHealth ? `${dbHealth.database} (${dbHealth.status})` : 'Checking...'}
            </p>
            <p className="text-xs text-slate-400">
              Driver: {dbHealth?.driver ?? 'mysql+pymysql'} · Tables:{' '}
              {dbHealth?.tables.length ?? 0}
            </p>
            {dbHealth && dbHealth.tables.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {dbHealth.tables.map((table) => (
                  <span
                    key={table}
                    className="rounded-md border border-slate-700 bg-slate-800/70 px-2 py-0.5 font-mono text-[11px] text-cyan-200"
                  >
                    {table}
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Step 12 Authentication & Authorization Notice */}
      <section className="rounded-2xl border border-amber-500/30 bg-amber-500/5 p-6">
        <div className="flex items-start gap-3">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-300" />
          <div className="space-y-2">
            <h2 className="text-base font-semibold text-white">
              Authentication &amp; Authorization Prerequisite
            </h2>
            <p className="text-sm leading-relaxed text-slate-300">
              The current backend enforces student-specific data isolation at the database query
              and route layer (<code className="text-cyan-300">/api/students/&#123;student_id&#125;/...</code>)
              and validates cross-student session ownership. However, token-based authentication
              (login, password hashing, and JWT/session verification) is not yet implemented on the
              backend.
            </p>
            <p className="text-xs text-amber-200/90">
              Prerequisite for production deployment: add user authentication and derive{' '}
              <code>student_id</code> from verified server-side credentials rather than URL/profile
              selection alone.
            </p>
          </div>
        </div>
      </section>
    </div>
  )
}
