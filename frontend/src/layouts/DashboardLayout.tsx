import { useState, type ReactNode } from 'react'
import {
  Activity,
  BrainCircuit,
  Compass,
  LayoutDashboard,
  Menu,
  MessageSquareCode,
  Sparkles,
  X,
} from 'lucide-react'

interface DashboardLayoutProps {
  children: ReactNode
  backendStatusLabel: string
  backendHealthy: boolean | null
}

const NAV_ITEMS = [
  { label: 'Overview', icon: LayoutDashboard, active: true, badge: 'Shell' },
  { label: 'Learning Roadmap', icon: Compass, active: false, badge: 'Phase 2' },
  { label: 'Practice Arena', icon: MessageSquareCode, active: false, badge: 'Phase 2' },
  { label: 'Memory & Adaptation', icon: BrainCircuit, active: false, badge: 'Phase 3' },
]

export function DashboardLayout({
  children,
  backendStatusLabel,
  backendHealthy,
}: DashboardLayoutProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const statusDotClass =
    backendHealthy === true
      ? 'bg-cyan-400 shadow-[0_0_8px_rgba(34,211,238,0.8)]'
      : backendHealthy === false
        ? 'bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.7)]'
        : 'bg-slate-500 animate-pulse'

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

        <nav className="flex-1 space-y-1.5 px-3 py-5" aria-label="Primary navigation">
          <p className="px-3 pb-2 text-[11px] font-medium uppercase tracking-wider text-slate-500">
            Workspace
          </p>
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            return (
              <div
                key={item.label}
                className={`flex items-center justify-between rounded-xl px-3 py-2.5 text-sm transition-colors ${
                  item.active
                    ? 'bg-gradient-to-r from-blue-600/20 via-purple-600/15 to-cyan-500/10 text-white border border-blue-500/30'
                    : 'text-slate-400 border border-transparent opacity-70 cursor-not-allowed'
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon
                    className={`h-4 w-4 ${item.active ? 'text-cyan-400' : 'text-slate-500'}`}
                  />
                  <span className="font-medium">{item.label}</span>
                </span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${
                    item.active
                      ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'
                      : 'bg-slate-800/80 text-slate-500'
                  }`}
                >
                  {item.badge}
                </span>
              </div>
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
            <p className="mt-1.5 text-xs text-slate-400">{backendStatusLabel}</p>
          </div>
        </div>
      </aside>

      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-800/80 bg-[#070B19]/85 px-4 sm:px-6 backdrop-blur-md">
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
              <h1 className="text-sm sm:text-base font-semibold text-white">
                SkillPilot AI Platform Shell
              </h1>
              <p className="text-xs text-slate-400">
                Vlinder AI Agent Hackathon · Track 2: Sidekick
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <span className="inline-flex items-center gap-2 rounded-full border border-purple-500/30 bg-purple-500/10 px-3 py-1 text-xs font-medium text-purple-200">
              <span className={`h-1.5 w-1.5 rounded-full ${statusDotClass}`} />
              Phase 1 Initialized
            </span>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-6xl">{children}</div>
        </main>
      </div>
    </div>
  )
}
