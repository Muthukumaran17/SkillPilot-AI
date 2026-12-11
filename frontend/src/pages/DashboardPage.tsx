import {
  Award,
  BrainCircuit,
  CheckCircle2,
  Clock,
  Compass,
  FileQuestion,
  MessageSquareHeart,
  TrendingUp,
  UserCircle2,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type {
  AgentMemory,
  LearningSession,
  QuestionAttempt,
  RoadmapItem,
  Student,
  TopicMastery,
  UserFeedback,
} from '../api/types'
import { EmptyState } from '../components/EmptyState'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import type { NavSection } from '../hooks/useStudentWorkspace'
import { clampPercentage, formatDateTime, formatDuration, formatLabel } from '../utils/format'

interface DashboardPageProps {
  students: Student[]
  activeStudent: Student | null
  loading: boolean
  roadmapItems: RoadmapItem[]
  topicMasteries: TopicMastery[]
  sessions: LearningSession[]
  attempts: QuestionAttempt[]
  memories: AgentMemory[]
  feedbackEntries: UserFeedback[]
  onSelectStudent: (studentId: number) => void
  onNavigate: (section: NavSection) => void
}

export function DashboardPage({
  students,
  activeStudent,
  loading,
  roadmapItems,
  topicMasteries,
  sessions,
  attempts,
  memories,
  feedbackEntries,
  onSelectStudent,
  onNavigate,
}: DashboardPageProps) {
  if (loading) {
    return <LoadingSkeleton cards={4} rows={4} />
  }

  if (!activeStudent) {
    return (
      <div className="space-y-6">
        <EmptyState
          icon={UserCircle2}
          title={
            students.length > 0
              ? 'Select a Student Profile to View Dashboard'
              : 'Welcome to SkillPilot AI'
          }
          description={
            students.length > 0
              ? 'Choose a registered student profile below or create a new student in My Profile to load personalized MySQL analytics.'
              : 'No students are registered yet. Create your student profile to start tracking roadmaps, mastery, sessions, and memories.'
          }
          action={
            <button
              type="button"
              onClick={() => onNavigate('profile')}
              className="rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-4 py-2.5 text-sm font-medium text-cyan-200 transition hover:bg-cyan-500/25"
            >
              {students.length > 0 ? 'Manage or Register Student' : 'Register Student Profile'}
            </button>
          }
        />

        {students.length > 0 && (
          <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
            <h2 className="text-sm font-semibold text-white">Available Student Profiles</h2>
            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {students.map((student) => (
                <button
                  key={student.id}
                  type="button"
                  onClick={() => onSelectStudent(student.id)}
                  className="rounded-xl border border-slate-800 bg-[#070B19] p-4 text-left transition hover:border-cyan-400/60"
                >
                  <p className="font-medium text-white">{student.name}</p>
                  <p className="mt-0.5 text-xs text-slate-400">{student.email}</p>
                  <p className="mt-2 text-xs text-cyan-300">
                    {formatLabel(student.current_level)} · {student.target_role ?? 'Placement Prep'}
                  </p>
                </button>
              ))}
            </div>
          </section>
        )}
      </div>
    )
  }

  const completedRoadmap = roadmapItems.filter((item) => item.status === 'completed').length
  const pendingRoadmap = roadmapItems.filter((item) => item.status !== 'completed').length

  const avgMastery =
    topicMasteries.length > 0
      ? Math.round(
          topicMasteries.reduce((acc, item) => acc + item.mastery_score, 0) /
            topicMasteries.length,
        )
      : null

  const correctAttempts = attempts.filter((item) => item.is_correct).length
  const attemptAccuracy =
    attempts.length > 0 ? Math.round((correctAttempts / attempts.length) * 100) : null
  const avgScore =
    attempts.length > 0
      ? Math.round(attempts.reduce((acc, item) => acc + item.score, 0) / attempts.length)
      : null

  const strongCount = topicMasteries.filter((item) => item.classification === 'strong').length
  const weakCount = topicMasteries.filter((item) => item.classification === 'weak').length

  const recentSessions = [...sessions].reverse().slice(0, 4)
  const recentAttempts = attempts.slice(0, 4)

  const chartData = topicMasteries.map((item) => ({
    topic: item.topic.length > 16 ? `${item.topic.slice(0, 14)}…` : item.topic,
    mastery: clampPercentage(item.mastery_score),
    classification: item.classification,
  }))

  return (
    <div className="space-y-6">
      {/* Student Profile Summary Banner */}
      <section className="relative overflow-hidden rounded-2xl border border-slate-800/90 bg-gradient-to-br from-[#0F172A] via-[#0B1124] to-[#111936] p-6">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-0.5 text-xs font-medium text-cyan-300">
                Student #{activeStudent.id}
              </span>
              <span className="rounded-full border border-purple-500/30 bg-purple-500/10 px-2.5 py-0.5 text-xs font-medium text-purple-200">
                {formatLabel(activeStudent.current_level)}
              </span>
              <span className="rounded-full border border-blue-500/30 bg-blue-500/10 px-2.5 py-0.5 text-xs font-medium text-blue-200">
                Style: {formatLabel(activeStudent.preferred_style)}
              </span>
            </div>
            <h2 className="text-xl sm:text-2xl font-semibold text-white">{activeStudent.name}</h2>
            <p className="text-xs sm:text-sm text-slate-300">
              {activeStudent.email}
              {activeStudent.target_role ? ` · Target: ${activeStudent.target_role}` : ''}
              {activeStudent.target_companies?.length
                ? ` (${activeStudent.target_companies.join(', ')})`
                : ''}
            </p>
            {activeStudent.learning_goal && (
              <p className="text-xs text-slate-400">Goal: {activeStudent.learning_goal}</p>
            )}
          </div>

          <div className="flex flex-wrap gap-2 self-start">
            <button
              type="button"
              onClick={() => onNavigate('assistant')}
              className="rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-4 py-2 text-xs font-medium text-cyan-200 transition hover:bg-cyan-500/25"
            >
              Open AI Assistant
            </button>
            <button
              type="button"
              onClick={() => onNavigate('comparison')}
              className="rounded-xl border border-purple-500/40 bg-purple-500/15 px-4 py-2 text-xs font-medium text-purple-200 transition hover:bg-purple-500/25"
            >
              Session 1 vs 5
            </button>
            <button
              type="button"
              onClick={() => onNavigate('profile')}
              className="rounded-xl border border-slate-700 bg-slate-800/60 px-4 py-2 text-xs font-medium text-slate-200 transition hover:border-cyan-400"
            >
              Edit Profile
            </button>
          </div>
        </div>
      </section>

      {/* KPI Metrics */}
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
            <span>Learning Sessions</span>
            <Clock className="h-4 w-4 text-blue-400" />
          </div>
          <p className="mt-3 text-2xl font-semibold text-white">{sessions.length}</p>
          <p className="mt-1 text-xs text-slate-400">
            {sessions.filter((s) => !s.ended_at).length} active now
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
            <span>Roadmap Tasks</span>
            <Compass className="h-4 w-4 text-cyan-400" />
          </div>
          <p className="mt-3 text-2xl font-semibold text-white">
            {completedRoadmap} / {roadmapItems.length}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            {completedRoadmap} completed · {pendingRoadmap} pending
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
            <span>Topic Mastery</span>
            <TrendingUp className="h-4 w-4 text-purple-400" />
          </div>
          <p className="mt-3 text-2xl font-semibold text-white">
            {avgMastery !== null ? `${avgMastery}%` : '—'}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            {strongCount} strong · {weakCount} weak topics
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
            <span>Attempt Performance</span>
            <Award className="h-4 w-4 text-emerald-400" />
          </div>
          <p className="mt-3 text-2xl font-semibold text-white">
            {attemptAccuracy !== null ? `${attemptAccuracy}%` : '—'}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            {attempts.length > 0
              ? `${correctAttempts}/${attempts.length} correct · Avg ${avgScore}%`
              : 'No question attempts recorded'}
          </p>
        </div>
      </section>

      {/* Mastery Chart + Performance Summary */}
      <div className="grid gap-6 lg:grid-cols-3">
        <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6 lg:col-span-2">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-base font-semibold text-white">Topic Mastery Progress</h3>
              <p className="text-xs text-slate-400">
                Real-time scores persisted in topic_masteries
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('mastery')}
              className="text-xs font-medium text-cyan-300 hover:underline"
            >
              Manage Mastery
            </button>
          </div>

          <div className="mt-4 h-64">
            {chartData.length === 0 ? (
              <EmptyState
                icon={TrendingUp}
                title="No Topic Mastery Data Yet"
                description="Add topic mastery records to visualize strengths and focus areas."
              />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 12, left: -16, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="topic" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#070B19',
                      borderColor: '#334155',
                      borderRadius: '12px',
                      color: '#f8fafc',
                    }}
                  />
                  <Bar dataKey="mastery" radius={[6, 6, 0, 0]} isAnimationActive={false}>
                    {chartData.map((entry, idx) => (
                      <Cell
                        key={idx}
                        fill={
                          entry.classification === 'strong'
                            ? '#22d3ee'
                            : entry.classification === 'weak'
                              ? '#f43f5e'
                              : '#8b5cf6'
                        }
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </section>

        <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6 space-y-4">
          <h3 className="text-base font-semibold text-white">Learning Summary</h3>
          <div className="space-y-3 text-sm">
            <div className="flex items-center justify-between rounded-xl border border-slate-800 bg-[#070B19] p-3">
              <span className="flex items-center gap-2 text-slate-300">
                <CheckCircle2 className="h-4 w-4 text-cyan-400" />
                Strong Topics
              </span>
              <span className="font-semibold text-white">{strongCount}</span>
            </div>
            <div className="flex items-center justify-between rounded-xl border border-slate-800 bg-[#070B19] p-3">
              <span className="flex items-center gap-2 text-slate-300">
                <BrainCircuit className="h-4 w-4 text-purple-400" />
                Stored Memories
              </span>
              <span className="font-semibold text-white">{memories.length}</span>
            </div>
            <div className="flex items-center justify-between rounded-xl border border-slate-800 bg-[#070B19] p-3">
              <span className="flex items-center gap-2 text-slate-300">
                <MessageSquareHeart className="h-4 w-4 text-blue-400" />
                Feedback Entries
              </span>
              <span className="font-semibold text-white">{feedbackEntries.length}</span>
            </div>
          </div>
        </section>
      </div>

      {/* Recent Learning Activity & Recent Attempts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-white">Recent Learning Activity</h3>
            <button
              type="button"
              onClick={() => onNavigate('sessions')}
              className="text-xs font-medium text-cyan-300 hover:underline"
            >
              All Sessions
            </button>
          </div>
          <div className="mt-4">
            {recentSessions.length === 0 ? (
              <EmptyState
                icon={Clock}
                title="No Sessions Started"
                description="Start a learning session to begin recording adaptive progress."
              />
            ) : (
              <ul className="space-y-3">
                {recentSessions.map((session) => (
                  <li
                    key={session.id}
                    className="rounded-xl border border-slate-800 bg-[#070B19] p-3.5"
                  >
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-medium text-white">
                        Session #{session.session_number}
                        {session.focus_topic ? ` · ${session.focus_topic}` : ''}
                      </p>
                      <span className="text-xs text-cyan-300">
                        {formatDuration(session.started_at, session.ended_at)}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-400">
                      {formatLabel(session.difficulty_level)} ·{' '}
                      {formatLabel(session.teaching_strategy)} · Started{' '}
                      {formatDateTime(session.started_at)}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-white">Recent Question Attempts</h3>
            <button
              type="button"
              onClick={() => onNavigate('attempts')}
              className="text-xs font-medium text-cyan-300 hover:underline"
            >
              Question History
            </button>
          </div>
          <div className="mt-4">
            {recentAttempts.length === 0 ? (
              <EmptyState
                icon={FileQuestion}
                title="No Attempts Recorded"
                description="Record aptitude or programming practice attempts to view accuracy and scores."
              />
            ) : (
              <ul className="space-y-3">
                {recentAttempts.map((attempt) => (
                  <li
                    key={attempt.id}
                    className="rounded-xl border border-slate-800 bg-[#070B19] p-3.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-medium text-white truncate">{attempt.topic}</p>
                      <span
                        className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ${
                          attempt.is_correct
                            ? 'bg-emerald-500/15 text-emerald-300'
                            : 'bg-rose-500/15 text-rose-300'
                        }`}
                      >
                        {attempt.is_correct ? 'Correct' : 'Incorrect'} · {Math.round(attempt.score)}%
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-400 line-clamp-1">
                      {attempt.question_text}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      </div>
    </div>
  )
}
