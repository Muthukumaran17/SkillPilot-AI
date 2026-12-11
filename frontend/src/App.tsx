import { Suspense, lazy, useCallback, useEffect, useState } from 'react'
import { ApiError, getApiBaseUrl } from './api/client'
import { FeedbackBanner } from './components/FeedbackBanner'
import { LoadingSkeleton } from './components/LoadingSkeleton'
import { useStudentWorkspace } from './hooks/useStudentWorkspace'
import { DashboardLayout } from './layouts/DashboardLayout'
import { fetchHealthStatus } from './services/healthService'
import type { HealthResponse } from './types/health'

const AttemptsPage = lazy(() =>
  import('./pages/AttemptsPage').then((m) => ({ default: m.AttemptsPage })),
)
const AssistantPage = lazy(() =>
  import('./pages/AssistantPage').then((m) => ({ default: m.AssistantPage })),
)
const DashboardPage = lazy(() =>
  import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage })),
)
const FeedbackPage = lazy(() =>
  import('./pages/FeedbackPage').then((m) => ({ default: m.FeedbackPage })),
)
const MasteryPage = lazy(() =>
  import('./pages/MasteryPage').then((m) => ({ default: m.MasteryPage })),
)
const MemoryPage = lazy(() =>
  import('./pages/MemoryPage').then((m) => ({ default: m.MemoryPage })),
)
const ProfilePage = lazy(() =>
  import('./pages/ProfilePage').then((m) => ({ default: m.ProfilePage })),
)
const RoadmapPage = lazy(() =>
  import('./pages/RoadmapPage').then((m) => ({ default: m.RoadmapPage })),
)
const SessionComparisonPage = lazy(() =>
  import('./pages/SessionComparisonPage').then((m) => ({ default: m.SessionComparisonPage })),
)
const SessionsPage = lazy(() =>
  import('./pages/SessionsPage').then((m) => ({ default: m.SessionsPage })),
)
const SettingsPage = lazy(() =>
  import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage })),
)

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [healthError, setHealthError] = useState<string | null>(null)
  const [healthDetail, setHealthDetail] = useState<string | null>(null)
  const [healthLoading, setHealthLoading] = useState(true)

  const workspace = useStudentWorkspace()

  const loadHealth = useCallback(async (signal?: AbortSignal): Promise<boolean> => {
    setHealthLoading(true)
    setHealthError(null)
    setHealthDetail(null)
    try {
      const data = await fetchHealthStatus(signal)
      setHealth(data)
      return true
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        setHealthError(err instanceof Error ? err.message : 'Unable to reach backend API')
        setHealthDetail(err instanceof ApiError ? err.detail : null)
        setHealth(null)
      }
      return false
    } finally {
      setHealthLoading(false)
    }
  }, [])

  const retryConnection = useCallback(async () => {
    const [healthy] = await Promise.all([
      loadHealth(),
      workspace.refreshStudents(),
    ])
    if (healthy && workspace.activeStudentId !== null) {
      await workspace.refreshWorkspaceData(workspace.activeStudentId)
    }
  }, [loadHealth, workspace.activeStudentId, workspace.refreshStudents, workspace.refreshWorkspaceData])

  useEffect(() => {
    const controller = new AbortController()
    void loadHealth(controller.signal)
    return () => controller.abort()
  }, [loadHealth])

  const backendHealthy = healthLoading
    ? null
    : !healthError && health !== null && health.database.status === 'connected'
  const backendStatusLabel = healthLoading
    ? 'Checking API...'
    : healthError
      ? 'API unreachable (check Uvicorn)'
      : `API online (v${health?.version ?? '0.1.0'})`
  const mysqlStatusLabel = healthLoading
    ? 'MySQL: Checking...'
    : healthError
      ? 'MySQL: Unknown (API unreachable)'
      : health?.database.status === 'connected'
        ? `MySQL: Connected (${health.database.database})`
        : `MySQL: Disconnected (${health?.database.database ?? 'skillpilot_db'})`
  const llmStatus = health?.llm_status ?? null
  const aiProviderLabel = healthError
    ? 'Unavailable'
    : !health
      ? 'Checking...'
      : llmStatus?.external_connected
        ? 'Ollama Local: Connected'
        : llmStatus && llmStatus.configured_provider !== 'fallback'
          ? 'Fallback Active (Ollama Offline)'
          : health.llm_provider === 'fallback'
            ? 'Deterministic Fallback'
            : health.llm_provider
  const llmMetaLabel =
    health && !healthError
      ? llmStatus
        ? `Provider: ${llmStatus.active_provider === 'ollama' ? 'Ollama Local' : llmStatus.active_provider} · ${llmStatus.model}`
        : `Provider: ${health.llm_provider}`
      : undefined
  const llmDetailLabel =
    llmStatus && !llmStatus.external_connected && llmStatus.configured_provider !== 'fallback'
      ? llmStatus.detail ?? null
      : null
  const healthDiagnosticSuffix =
    import.meta.env.DEV && typeof window !== 'undefined'
      ? ` Target: ${getApiBaseUrl()}/api/health · Origin: ${window.location.origin}${
          healthDetail ? ` · Detail: ${healthDetail}` : ''
        }`
      : ''
  const showSeparateWorkspaceError =
    Boolean(workspace.workspaceError) && workspace.workspaceError !== healthError

  const renderSection = () => {
    switch (workspace.activeSection) {
      case 'dashboard':
        return (
          <DashboardPage
            students={workspace.students}
            activeStudent={workspace.activeStudent}
            loading={workspace.studentsLoading || workspace.workspaceLoading}
            roadmapItems={workspace.roadmapItems}
            topicMasteries={workspace.topicMasteries}
            sessions={workspace.sessions}
            attempts={workspace.attempts}
            memories={workspace.memories}
            feedbackEntries={workspace.feedbackEntries}
            onSelectStudent={workspace.selectStudent}
            onNavigate={workspace.setActiveSection}
          />
        )
      case 'assistant':
        return (
          <AssistantPage
            activeStudent={workspace.activeStudent}
            loading={
              workspace.studentsLoading ||
              (workspace.workspaceLoading && !workspace.activeStudent)
            }
            roadmapItems={workspace.roadmapItems}
            topicMasteries={workspace.topicMasteries}
            sessions={workspace.sessions}
            memories={workspace.memories}
            onRefreshWorkspace={() => workspace.refreshWorkspaceData()}
            onNavigate={workspace.setActiveSection}
          />
        )
      case 'comparison':
        return (
          <SessionComparisonPage
            activeStudent={workspace.activeStudent}
            onNavigate={workspace.setActiveSection}
          />
        )
      case 'profile':
        return (
          <ProfilePage
            students={workspace.students}
            studentsLoading={workspace.studentsLoading}
            activeStudent={workspace.activeStudent}
            onSelectStudent={workspace.selectStudent}
            onStudentCreated={workspace.onStudentCreated}
            onStudentUpdated={workspace.onStudentUpdated}
            onStudentDeleted={workspace.onStudentDeleted}
          />
        )
      case 'roadmap':
        return (
          <RoadmapPage
            activeStudent={workspace.activeStudent}
            loading={workspace.workspaceLoading}
            items={workspace.roadmapItems}
            setItems={workspace.setRoadmapItems}
            onNavigate={workspace.setActiveSection}
          />
        )
      case 'mastery':
        return (
          <MasteryPage
            activeStudent={workspace.activeStudent}
            loading={workspace.workspaceLoading}
            masteries={workspace.topicMasteries}
            setMasteries={workspace.setTopicMasteries}
            attempts={workspace.attempts}
            onNavigate={workspace.setActiveSection}
          />
        )
      case 'sessions':
        return (
          <SessionsPage
            activeStudent={workspace.activeStudent}
            loading={workspace.workspaceLoading}
            sessions={workspace.sessions}
            setSessions={workspace.setSessions}
            onNavigate={workspace.setActiveSection}
          />
        )
      case 'attempts':
        return (
          <AttemptsPage
            activeStudent={workspace.activeStudent}
            loading={workspace.workspaceLoading}
            attempts={workspace.attempts}
            setAttempts={workspace.setAttempts}
            sessions={workspace.sessions}
            onNavigate={workspace.setActiveSection}
          />
        )
      case 'memory':
        return (
          <MemoryPage
            activeStudent={workspace.activeStudent}
            loading={workspace.workspaceLoading}
            memories={workspace.memories}
            setMemories={workspace.setMemories}
            sessions={workspace.sessions}
            onNavigate={workspace.setActiveSection}
          />
        )
      case 'feedback':
        return (
          <FeedbackPage
            activeStudent={workspace.activeStudent}
            loading={workspace.workspaceLoading}
            feedbackEntries={workspace.feedbackEntries}
            setFeedbackEntries={workspace.setFeedbackEntries}
            sessions={workspace.sessions}
            onNavigate={workspace.setActiveSection}
          />
        )
      case 'settings':
        return (
          <SettingsPage
            health={health}
            healthError={healthError}
            onRefreshHealth={retryConnection}
          />
        )
    }
  }

  return (
    <DashboardLayout
      activeSection={workspace.activeSection}
      onNavigate={workspace.setActiveSection}
      students={workspace.students}
      activeStudentId={workspace.activeStudentId}
      onSelectStudent={workspace.selectStudent}
      backendStatusLabel={backendStatusLabel}
      backendHealthy={backendHealthy}
      mysqlStatusLabel={mysqlStatusLabel}
      aiProviderLabel={aiProviderLabel}
      llmMetaLabel={llmMetaLabel}
      llmDetailLabel={llmDetailLabel}
      onRetryConnection={() => void retryConnection()}
    >
      {healthError && (
        <FeedbackBanner
          type="error"
          message={`Backend API unavailable: ${healthError} Start FastAPI on port 8000 and retry.${healthDiagnosticSuffix}`}
          actionLabel="Retry Connection"
          onAction={() => void retryConnection()}
        />
      )}
      {health && health.database.status !== 'connected' && (
        <FeedbackBanner
          type="error"
          message={`MySQL connection degraded (${health.database.database}): ${health.database.detail ?? 'Verify MySQL service and backend/.env.'}`}
          actionLabel="Retry Connection"
          onAction={() => void retryConnection()}
        />
      )}
      {showSeparateWorkspaceError && workspace.workspaceError && (
        <FeedbackBanner
          type="error"
          message={workspace.workspaceError}
          onDismiss={workspace.clearWorkspaceError}
        />
      )}
      <Suspense fallback={<LoadingSkeleton cards={2} rows={4} />}>
        {renderSection()}
      </Suspense>
    </DashboardLayout>
  )
}

export default App
