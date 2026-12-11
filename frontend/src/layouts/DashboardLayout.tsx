import { useState, type ReactNode } from 'react'
import {
  Activity,
  BarChart3,
  BrainCircuit,
  Clock,
  Compass,
  FileQuestion,
  GitCompareArrows,
  LayoutDashboard,
  Menu,
  MessageSquareHeart,
  Settings,
  Sparkles,
  UserCircle2,
  X,
} from 'lucide-react'
import type { Student } from '../api/types'
import type { NavSection } from '../hooks/useStudentWorkspace'

interface DashboardLayoutProps {
  children: ReactNode
  activeSection: NavSection
  onNavigate: (section: NavSection) => void
  students: Student[]
  activeStudentId: number | null
  onSelectStudent: (studentId: number | null) => void
  backendStatusLabel: string
  backendHealthy: boolean | null
  mysqlStatusLabel?: string
  aiProviderLabel: string
  llmMetaLabel?: string
  llmDetailLabel?: string | null
  onRetryConnection?: () => void
}

const NAV_ITEMS: Array<{
  id: NavSection
  label: string
  icon: typeof LayoutDashboard
}> = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'assistant', label: 'AI Assistant', icon: Sparkles },
  { id: 'comparison', label: 'Session 1 vs 5', icon: GitCompareArrows },
  { id: 'profile', label: 'My Profile', icon: UserCircle2 },
  { id: 'roadmap', label: 'Learning Roadmap', icon: Compass },
  { id: 'mastery', label: 'Topic Mastery', icon: BarChart3 },
  { id: 'sessions', label: 'Learning Sessions', icon: Clock },
  { id: 'attempts', label: 'Question History', icon: FileQuestion },
  { id: 'memory', label: 'Agent Memory', icon: BrainCircuit },
  { id: 'feedback', label: 'Feedback', icon: MessageSquareHeart },
  { id: 'settings', label: 'Settings', icon: Settings },
]

export function DashboardLayout({
  children,
  activeSection,
  onNavigate,
  students,
  activeStudentId,
  onSelectStudent,
  backendStatusLabel,
  backendHealthy,
  mysqlStatusLabel,
  aiProviderLabel,
  llmMetaLabel,
  llmDetailLabel,
  onRetryConnection,
}: DashboardLayoutProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const statusDotClass =
    backendHealthy === true
      ? 'bg-cyan-400 shadow-[0_0_8px_rgba(34,211,238,0.8)]'
      : backendHealthy === false
        ? 'bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.7)]'
        : 'bg-slate-500 animate-pulse'

  const activeNav = NAV_ITEMS.find((item) => item.id === activeSection) ?? NAV_ITEMS[0]

  return (
    <div className="min-h-screen bg-[#070B19] text-slate-100 flex">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/70 backdrop-blur-xs lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 w-68 flex flex-col border-r border-slate-800/80 bg-[#0B1124]/95 backdrop-blur-md transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-16 items-center justify-between px-5 border-b border-slate-800/80">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 via-purple-500 to-cyan-400 p-[1px]">
              <div className="flex h-full w-full items-center justify-center rounded-[11px] bg-[#0B1124]">
                <Sparkles className="h-4 w-4 text-cyan-300" />
              </div>
            </div>
            <div>
              <p className="text-sm font-semibold tracking-tight text-white">SkillPilot AI</p>
              <p className="text-[11px] text-slate-400">Adaptive Learning Agent</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800/70 hover:text-white lg:hidden"
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-4 overflow-y-auto" aria-label="Primary navigation">
          <p className="px-3 pb-2 text-[11px] font-medium uppercase tracking-wider text-slate-500">
            Learning Workspace
          </p>
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const isActive = item.id === activeSection
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onNavigate(item.id)
                  setSidebarOpen(false)
                }}
                aria-current={isActive ? 'page' : undefined}
                className={`w-full flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-left transition-colors ${
                  isActive
                    ? 'bg-gradient-to-r from-blue-600/20 via-purple-600/15 to-cyan-500/10 text-white border border-blue-500/30'
                    : 'text-slate-400 border border-transparent hover:bg-slate-800/40 hover:text-slate-200'
                }`}
              >
                <Icon className={`h-4 w-4 ${isActive ? 'text-cyan-400' : 'text-slate-500'}`} />
                <span className="font-medium">{item.label}</span>
              </button>
            )
          })}
        </nav>

        <div className="border-t border-slate-800/80 p-4">
          <div className="rounded-xl border border-slate-800 bg-[#070B19]/90 p-3.5">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-xs font-medium text-slate-300">
                <Activity className="h-3.5 w-3.5 text-purple-400" />
                System Link
              </span>
              <span className={`h-2 w-2 rounded-full ${statusDotClass}`} />
            </div>
            <p className="mt-1.5 text-xs text-slate-300">{backendStatusLabel}</p>
            {mysqlStatusLabel && (
              <p className="mt-0.5 text-[11px] text-cyan-300/90">{mysqlStatusLabel}</p>
            )}
            <p className="mt-0.5 text-[11px] text-purple-300">AI: {aiProviderLabel}</p>
            {llmMetaLabel && (
              <p className="mt-0.5 text-[10px] text-slate-400 break-words">{llmMetaLabel}</p>
            )}
            {llmDetailLabel && (
              <p className="mt-0.5 text-[10px] text-amber-300/90 break-words">{llmDetailLabel}</p>
            )}
            {onRetryConnection && backendHealthy === false && (
              <button
                type="button"
                onClick={onRetryConnection}
                className="mt-2 w-full rounded-lg border border-cyan-500/40 bg-cyan-500/10 px-2.5 py-1 text-[11px] font-medium text-cyan-200 hover:bg-cyan-500/20"
              >
                Retry Connection
              </button>
            )}
          </div>
        </div>
      </aside>

      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-20 flex min-h-16 flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 bg-[#070B19]/90 px-4 py-2.5 sm:px-6 backdrop-blur-md">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded-lg border border-slate-800 bg-[#0B1124] p-2 text-slate-300 hover:border-slate-700 hover:text-white lg:hidden"
              aria-label="Open sidebar"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-sm sm:text-base font-semibold text-white">{activeNav.label}</h1>
              <p className="text-xs text-slate-400">
                SkillPilot AI · MySQL-Backed Personalized Learning
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2">
              <label htmlFor="active-student-select" className="text-xs text-slate-400 hidden sm:inline">
                Student Profile:
              </label>
              <select
                id="active-student-select"
                value={activeStudentId ?? ''}
                onChange={(event) => {
                  const raw = event.target.value
                  onSelectStudent(raw ? Number(raw) : null)
                }}
                className="rounded-xl border border-slate-700/80 bg-[#0B1124] px-3 py-1.5 text-xs font-medium text-slate-100 focus:border-cyan-400 focus:outline-none"
              >
                <option value="">Select or register student...</option>
                {students.map((student) => (
                  <option key={student.id} value={student.id}>
                    {student.name} (#{student.id})
                  </option>
                ))}
              </select>
            </div>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-6xl space-y-6">{children}</div>
        </main>
      </div>
    </div>
  )
}
