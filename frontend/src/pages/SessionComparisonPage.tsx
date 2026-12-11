import { useCallback, useEffect, useState } from 'react'
import {
  ArrowRight,
  BrainCircuit,
  CheckCircle2,
  GitCompareArrows,
  MessageSquareHeart,
  RefreshCw,
  Target,
  XCircle,
} from 'lucide-react'
import { getSessionComparison } from '../api/agent'
import { ApiError } from '../api/client'
import type { SessionComparisonResponse, Student } from '../api/types'
import { EmptyState } from '../components/EmptyState'
import { FeedbackBanner } from '../components/FeedbackBanner'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import type { NavSection } from '../hooks/useStudentWorkspace'
import { clampPercentage, formatDateTime, formatLabel } from '../utils/format'

interface SessionComparisonPageProps {
  activeStudent: Student | null
  onNavigate: (section: NavSection) => void
}

export function SessionComparisonPage({
  activeStudent,
  onNavigate,
}: SessionComparisonPageProps) {
  const [data, setData] = useState<SessionComparisonResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadComparison = useCallback(async (studentId: number, signal?: AbortSignal) => {
    setLoading(true)
    setError(null)
    try {
      const result = await getSessionComparison(studentId, signal)
      setData(result)
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        setError(err instanceof ApiError ? err.message : 'Failed to load session comparison.')
      }
    } finally {
      setLoading(false)
    }
  }, [])

  const activeStudentId = activeStudent?.id ?? null

  useEffect(() => {
    if (activeStudentId === null) {
      setData(null)
      return
    }
    const controller = new AbortController()
    void loadComparison(activeStudentId, controller.signal)
    return () => controller.abort()
  }, [activeStudentId, loadComparison])

  if (!activeStudent) {
    return (
      <EmptyState
        icon={GitCompareArrows}
        title="No Student Profile Selected"
        description="Select or register a student profile to compare Session 1 vs Session 5 using persisted MySQL records."
        action={
          <button
            type="button"
            onClick={() => onNavigate('profile')}
            className="rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-4 py-2 text-sm font-medium text-cyan-200"
          >
            Go to My Profile
          </button>
        }
      />
    )
  }

  if (loading && !data) {
    return <LoadingSkeleton cards={3} rows={4} />
  }

  return (
    <div className="space-y-6">
      {error && <FeedbackBanner type="error" message={error} onDismiss={() => setError(null)} />}

      {/* Header Banner */}
      <section className="rounded-2xl border border-slate-800/90 bg-gradient-to-r from-[#0F172A] via-[#0B1124] to-[#111936] p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-0.5 text-xs font-medium text-cyan-300">
                <GitCompareArrows className="h-3.5 w-3.5" />
                Cross-Session Adaptation Proof
              </span>
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                  data?.has_session_5
                    ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                    : 'bg-amber-500/15 text-amber-200 border border-amber-500/30'
                }`}
              >
                {data?.has_session_5
                  ? 'Session 5 Reached'
                  : `${data?.total_sessions ?? 0} Session(s) Recorded`}
              </span>
            </div>
            <h2 className="text-xl font-semibold text-white">
              {data?.has_session_5
                ? `Session 1 vs Session 5 — ${activeStudent.name}`
                : data?.later_session
                  ? `Session 1 vs Session ${data.later_session.session_number} (Latest) — ${activeStudent.name}`
                  : data?.initial_session
                    ? `Session #${data.initial_session.session_number} Baseline Only — ${activeStudent.name}`
                    : `Session Comparison — ${activeStudent.name}`}
            </h2>
            <p className="text-xs sm:text-sm text-slate-300">
              {data?.changes.comparison_note ??
                'Comparing persisted MySQL records across sessions.'}
            </p>
          </div>

          <button
            type="button"
            disabled={loading}
            onClick={() => void loadComparison(activeStudent.id)}
            className="inline-flex items-center gap-2 self-start rounded-xl border border-blue-500/40 bg-blue-600/20 px-4 py-2 text-xs font-medium text-blue-200 hover:bg-blue-600/30 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh MySQL Data
          </button>
        </div>
      </section>

      {data && (
        <>
          {/* Initial Student Goal & Observed Adaptation Deltas */}
          <div className="grid gap-4 lg:grid-cols-4">
            <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5">
              <p className="text-xs uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                <Target className="h-3.5 w-3.5 text-cyan-400" />
                Initial Goal &amp; Level
              </p>
              <p className="mt-2 text-sm font-semibold text-white">
                {data.initial_goal ?? 'Campus placement preparation'}
              </p>
              <p className="mt-1 text-xs text-slate-400">
                Level: {formatLabel(data.current_level)} · Current Style:{' '}
                {formatLabel(data.preferred_style)}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5">
              <p className="text-xs uppercase tracking-wider text-slate-400">Difficulty Change</p>
              <div className="mt-2 flex items-center gap-2 text-sm font-semibold text-white">
                <span>{formatLabel(data.changes.initial_difficulty)}</span>
                <ArrowRight className="h-4 w-4 text-cyan-400" />
                <span className="text-cyan-300">
                  {formatLabel(data.changes.later_difficulty)}
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-400">
                {data.changes.difficulty_changed
                  ? 'Adapted based on performance & pace'
                  : 'Unchanged across recorded sessions'}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5">
              <p className="text-xs uppercase tracking-wider text-slate-400">
                Explanation Style Change
              </p>
              <div className="mt-2 flex items-center gap-2 text-sm font-semibold text-white">
                <span>{formatLabel(data.changes.initial_teaching_style)}</span>
                <ArrowRight className="h-4 w-4 text-purple-400" />
                <span className="text-purple-300">
                  {formatLabel(data.changes.later_teaching_style)}
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-400">
                {data.changes.teaching_style_changed
                  ? 'Adapted from stored preference & feedback'
                  : 'Consistent teaching style'}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5">
              <p className="text-xs uppercase tracking-wider text-slate-400">
                Prioritized Focus Topics
              </p>
              <p className="mt-2 text-sm font-semibold text-white">
                {data.changes.prioritized_topics.join(', ') || 'None prioritized yet'}
              </p>
              <p className="mt-1 text-xs text-slate-400">
                Derived from weak TopicMastery records
              </p>
            </div>
          </div>

          {/* Side-by-Side Session 1 vs Later Session */}
          <div className="grid gap-6 lg:grid-cols-2">
            <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6 space-y-3">
              <h3 className="text-base font-semibold text-white">
                {data.initial_session
                  ? `Session #${data.initial_session.session_number} (Initial Baseline)`
                  : 'Session #1 (Not Recorded Yet)'}
              </h3>
              {!data.initial_session ? (
                <p className="text-xs text-slate-400">
                  Start Session #1 in Learning Sessions or AI Assistant to establish a baseline.
                </p>
              ) : (
                <div className="space-y-3 text-xs">
                  <div className="rounded-xl border border-slate-800 bg-[#070B19] p-3.5 space-y-1">
                    <p className="text-slate-300">
                      <span className="text-slate-400">Focus Topic:</span>{' '}
                      <strong className="text-white">
                        {data.initial_session.focus_topic ?? 'General'}
                      </strong>
                    </p>
                    <p className="text-slate-300">
                      <span className="text-slate-400">Difficulty:</span>{' '}
                      {formatLabel(data.initial_session.difficulty_level)} ·{' '}
                      <span className="text-slate-400">Strategy:</span>{' '}
                      {formatLabel(data.initial_session.teaching_strategy)}
                    </p>
                    <p className="text-slate-400">
                      Started {formatDateTime(data.initial_session.started_at)}
                    </p>
                    {data.initial_session.summary && (
                      <p className="text-slate-300 pt-1">{data.initial_session.summary}</p>
                    )}
                  </div>
                  <div>
                    <p className="font-medium text-slate-300 mb-1.5">
                      Session 1 Agent Decisions &amp; Recommendations
                    </p>
                    {data.initial_session.recommendations.length === 0 ? (
                      <p className="text-slate-500">No agent execution logs linked to Session 1.</p>
                    ) : (
                      <ul className="space-y-1.5">
                        {data.initial_session.recommendations.map((rec, idx) => (
                          <li
                            key={idx}
                            className="rounded-lg border border-slate-800 bg-[#070B19] p-2.5 text-slate-300"
                          >
                            {rec}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              )}
            </section>

            <section className="rounded-2xl border border-cyan-500/30 bg-[#0B1124] p-6 space-y-3">
              <h3 className="text-base font-semibold text-white">
                {data.later_session
                  ? `Session #${data.later_session.session_number} (Adapted Behavior)`
                  : 'Later Session (Session 2–5 Pending)'}
              </h3>
              {!data.later_session ? (
                <div className="space-y-3">
                  <p className="text-xs text-slate-400">
                    Run assessments, submit feedback, and click <strong className="text-slate-200">Start New Session</strong> in AI Assistant or Learning Sessions (up to Session #5) to observe real adapted behavior here.
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => onNavigate('assistant')}
                      className="rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-3 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-500/25"
                    >
                      Open AI Assistant
                    </button>
                    <button
                      type="button"
                      onClick={() => onNavigate('sessions')}
                      className="rounded-xl border border-slate-700 bg-slate-800/60 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-cyan-400"
                    >
                      Manage Sessions
                    </button>
                  </div>
                </div>
              ) : (
                <div className="space-y-3 text-xs">
                  <div className="rounded-xl border border-cyan-500/25 bg-[#070B19] p-3.5 space-y-1">
                    <p className="text-slate-300">
                      <span className="text-slate-400">Focus Topic:</span>{' '}
                      <strong className="text-cyan-200">
                        {data.later_session.focus_topic ?? 'General'}
                      </strong>
                    </p>
                    <p className="text-slate-300">
                      <span className="text-slate-400">Difficulty:</span>{' '}
                      {formatLabel(data.later_session.difficulty_level)} ·{' '}
                      <span className="text-slate-400">Strategy:</span>{' '}
                      {formatLabel(data.later_session.teaching_strategy)}
                    </p>
                    <p className="text-slate-400">
                      Started {formatDateTime(data.later_session.started_at)}
                    </p>
                    {data.later_session.summary && (
                      <p className="text-slate-300 pt-1">{data.later_session.summary}</p>
                    )}
                  </div>
                  <div>
                    <p className="font-medium text-cyan-200 mb-1.5">
                      Session {data.later_session.session_number} Adapted Decisions
                    </p>
                    {data.later_session.recommendations.length === 0 ? (
                      <p className="text-slate-500">
                        No agent execution logs linked to Session #{data.later_session.session_number} yet.
                      </p>
                    ) : (
                      <ul className="space-y-1.5">
                        {data.later_session.recommendations.map((rec, idx) => (
                          <li
                            key={idx}
                            className="rounded-lg border border-cyan-500/25 bg-[#070B19] p-2.5 text-slate-200"
                          >
                            {rec}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              )}
            </section>
          </div>

          {/* Evidence Tables: Topic Mastery, Assessment Results, Feedback & Retrieved Memories */}
          <div className="grid gap-6 lg:grid-cols-2">
            <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6 space-y-3">
              <h3 className="text-base font-semibold text-white">
                Topic Mastery &amp; Assessment Results
              </h3>
              {data.topic_masteries.length === 0 && data.assessment_attempts.length === 0 ? (
                <p className="text-xs text-slate-400">No mastery or assessment records yet.</p>
              ) : (
                <div className="space-y-3">
                  {data.topic_masteries.map((tm) => (
                    <div
                      key={tm.id}
                      className="rounded-xl border border-slate-800 bg-[#070B19] p-3 flex items-center justify-between text-xs"
                    >
                      <div>
                        <p className="font-semibold text-white">{tm.topic}</p>
                        <p className="text-slate-400">
                          {tm.correct_count}/{tm.attempts_count} correct ·{' '}
                          {formatLabel(tm.classification)}
                        </p>
                      </div>
                      <span className="font-semibold text-cyan-300">
                        {clampPercentage(tm.mastery_score)}%
                      </span>
                    </div>
                  ))}
                  {data.assessment_attempts.slice(0, 5).map((att) => (
                    <div
                      key={att.id}
                      className="rounded-xl border border-slate-800 bg-[#070B19] p-3 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1.5 font-medium text-white">
                          {att.is_correct ? (
                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                          ) : (
                            <XCircle className="h-3.5 w-3.5 text-rose-400" />
                          )}
                          {att.topic}
                        </span>
                        <span className="text-slate-300">{Math.round(att.score)}%</span>
                      </div>
                      {att.evaluation_feedback && (
                        <p className="text-slate-400 line-clamp-2">{att.evaluation_feedback}</p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6 space-y-4">
              <div>
                <h3 className="text-base font-semibold text-white flex items-center gap-2">
                  <MessageSquareHeart className="h-4 w-4 text-blue-400" />
                  Student Feedback ({data.feedback_entries.length})
                </h3>
                <div className="mt-2 space-y-2">
                  {data.feedback_entries.length === 0 ? (
                    <p className="text-xs text-slate-400">No feedback submitted yet.</p>
                  ) : (
                    data.feedback_entries.slice(0, 4).map((fb) => (
                      <div
                        key={fb.id}
                        className="rounded-xl border border-slate-800 bg-[#070B19] p-3 text-xs"
                      >
                        <p className="font-medium text-amber-300">
                          {fb.rating}/5 ·{' '}
                          {fb.style_preference ? formatLabel(fb.style_preference) : 'General'} ·{' '}
                          {fb.pace_feedback ? formatLabel(fb.pace_feedback) : 'Pace ok'}
                        </p>
                        {fb.comment && <p className="mt-1 text-slate-300">{fb.comment}</p>}
                      </div>
                    ))
                  )}
                </div>
              </div>

              <div>
                <h3 className="text-base font-semibold text-white flex items-center gap-2">
                  <BrainCircuit className="h-4 w-4 text-purple-400" />
                  Persisted Memories Retrieved ({data.retrieved_memories.length})
                </h3>
                <div className="mt-2 space-y-2 max-h-56 overflow-y-auto pr-1">
                  {data.retrieved_memories.length === 0 ? (
                    <p className="text-xs text-slate-400">No memories stored yet.</p>
                  ) : (
                    data.retrieved_memories.map((mem) => (
                      <div
                        key={mem.id}
                        className="rounded-xl border border-slate-800 bg-[#070B19] p-3 text-xs"
                      >
                        <p className="font-semibold text-purple-200">
                          {formatLabel(mem.memory_type)}
                          {mem.topic ? ` · ${mem.topic}` : ''} ({Math.round(mem.confidence * 100)}%)
                        </p>
                        <p className="mt-1 text-slate-300">{mem.content}</p>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </section>
          </div>
        </>
      )}
    </div>
  )
}
