import { useEffect, useState, type FormEvent } from 'react'
import { Clock, Edit2, Play, Square, Trash2 } from 'lucide-react'
import { ApiError } from '../api/client'
import {
  createLearningSession,
  deleteLearningSession,
  updateLearningSession,
} from '../api/sessions'
import type {
  DifficultyLevel,
  LearningSession,
  Student,
  TeachingStyle,
} from '../api/types'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { EmptyState } from '../components/EmptyState'
import { FeedbackBanner } from '../components/FeedbackBanner'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import type { NavSection } from '../hooks/useStudentWorkspace'
import { formatDateTime, formatDuration, formatLabel } from '../utils/format'

interface SessionsPageProps {
  activeStudent: Student | null
  loading: boolean
  sessions: LearningSession[]
  setSessions: React.Dispatch<React.SetStateAction<LearningSession[]>>
  onNavigate: (section: NavSection) => void
}

export function SessionsPage({
  activeStudent,
  loading,
  sessions,
  setSessions,
  onNavigate,
}: SessionsPageProps) {
  const [banner, setBanner] = useState<{ type: 'success' | 'error'; message: string } | null>(
    null,
  )

  const [editingId, setEditingId] = useState<number | null>(null)
  const [focusTopic, setFocusTopic] = useState('')
  const [difficultyLevel, setDifficultyLevel] = useState<DifficultyLevel>('medium')
  const [teachingStrategy, setTeachingStrategy] = useState<TeachingStyle>('balanced')
  const [summary, setSummary] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const [deleteTarget, setDeleteTarget] = useState<LearningSession | null>(null)
  const [deleting, setDeleting] = useState(false)

  useEffect(() => {
    if (!activeStudent || editingId !== null) {
      return
    }
    const mappedDifficulty: DifficultyLevel =
      activeStudent.current_level === 'beginner'
        ? 'easy'
        : activeStudent.current_level === 'advanced'
          ? 'hard'
          : 'medium'
    setDifficultyLevel(mappedDifficulty)
    setTeachingStrategy(activeStudent.preferred_style)
  }, [activeStudent, editingId])

  if (loading) {
    return <LoadingSkeleton cards={2} rows={4} />
  }

  if (!activeStudent) {
    return (
      <EmptyState
        icon={Clock}
        title="No Student Profile Selected"
        description="Select or register a student profile to start and track learning sessions."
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

  const activeSessions = sessions.filter((item) => !item.ended_at)
  const previousSessions = [...sessions].reverse()

  const resetForm = () => {
    setEditingId(null)
    setFocusTopic('')
    setDifficultyLevel('medium')
    setTeachingStrategy(activeStudent.preferred_style)
    setSummary('')
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setBanner(null)
    setSubmitting(true)
    try {
      if (editingId !== null) {
        const updated = await updateLearningSession(activeStudent.id, editingId, {
          focus_topic: focusTopic.trim() || null,
          difficulty_level: difficultyLevel,
          teaching_strategy: teachingStrategy,
          summary: summary.trim() || null,
        })
        setSessions((prev) => prev.map((item) => (item.id === updated.id ? updated : item)))
        setBanner({
          type: 'success',
          message: `Updated Session #${updated.session_number}.`,
        })
      } else {
        const created = await createLearningSession(activeStudent.id, {
          focus_topic: focusTopic.trim() || null,
          difficulty_level: difficultyLevel,
          teaching_strategy: teachingStrategy,
          summary: summary.trim() || null,
        })
        setSessions((prev) => [...prev, created])
        setBanner({
          type: 'success',
          message: `Started Session #${created.session_number}.`,
        })
      }
      resetForm()
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to save learning session.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  const handleEndSession = async (session: LearningSession) => {
    setBanner(null)
    try {
      const updated = await updateLearningSession(activeStudent.id, session.id, {
        ended_at: new Date().toISOString(),
      })
      setSessions((prev) => prev.map((item) => (item.id === updated.id ? updated : item)))
      setBanner({
        type: 'success',
        message: `Ended Session #${updated.session_number}.`,
      })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to end learning session.',
      })
    }
  }

  const handleConfirmDelete = async () => {
    if (!deleteTarget) {
      return
    }
    setDeleting(true)
    setBanner(null)
    try {
      await deleteLearningSession(activeStudent.id, deleteTarget.id)
      setSessions((prev) => prev.filter((item) => item.id !== deleteTarget.id))
      if (editingId === deleteTarget.id) {
        resetForm()
      }
      setBanner({
        type: 'success',
        message: `Deleted Session #${deleteTarget.session_number}.`,
      })
      setDeleteTarget(null)
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to delete session.',
      })
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="space-y-6">
      {banner && (
        <FeedbackBanner
          type={banner.type}
          message={banner.message}
          onDismiss={() => setBanner(null)}
        />
      )}

      {/* Active Session Banner */}
      {activeSessions.length > 0 && (
        <section className="rounded-2xl border border-cyan-500/35 bg-gradient-to-r from-cyan-500/10 via-blue-600/10 to-purple-600/10 p-5">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-500/40 bg-cyan-500/15 px-2.5 py-0.5 text-xs font-medium text-cyan-200">
                Active Session
              </span>
              <h2 className="mt-2 text-base font-semibold text-white">
                Session #{activeSessions[activeSessions.length - 1].session_number}
                {activeSessions[activeSessions.length - 1].focus_topic
                  ? ` · ${activeSessions[activeSessions.length - 1].focus_topic}`
                  : ''}
              </h2>
              <p className="text-xs text-slate-300">
                Started {formatDateTime(activeSessions[activeSessions.length - 1].started_at)} ·{' '}
                {formatLabel(activeSessions[activeSessions.length - 1].difficulty_level)} ·{' '}
                {formatLabel(activeSessions[activeSessions.length - 1].teaching_strategy)}
              </p>
            </div>
            <button
              type="button"
              onClick={() => void handleEndSession(activeSessions[activeSessions.length - 1])}
              className="inline-flex items-center gap-2 self-start rounded-xl border border-amber-500/40 bg-amber-500/15 px-4 py-2 text-xs font-medium text-amber-200 hover:bg-amber-500/25"
            >
              <Square className="h-3.5 w-3.5" />
              End Active Session
            </button>
          </div>
        </section>
      )}

      {/* Start or Edit Session Form */}
      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <div className="flex items-center justify-between border-b border-slate-800/80 pb-4">
          <h2 className="text-base font-semibold text-white">
            {editingId !== null ? `Update Session #${editingId}` : 'Start a Learning Session'}
          </h2>
          {editingId !== null && (
            <button
              type="button"
              onClick={resetForm}
              className="text-xs text-slate-400 hover:text-white"
            >
              Cancel Edit
            </button>
          )}
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="mt-4 grid gap-4 sm:grid-cols-3">
          <div>
            <label htmlFor="sess-topic" className="block text-xs font-medium text-slate-300">
              Focus Topic
            </label>
            <input
              id="sess-topic"
              type="text"
              value={focusTopic}
              onChange={(e) => setFocusTopic(e.target.value)}
              placeholder="e.g. Time & Work"
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="sess-difficulty" className="block text-xs font-medium text-slate-300">
              Difficulty Level
            </label>
            <select
              id="sess-difficulty"
              value={difficultyLevel}
              onChange={(e) => setDifficultyLevel(e.target.value as DifficultyLevel)}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </div>

          <div>
            <label htmlFor="sess-strategy" className="block text-xs font-medium text-slate-300">
              Teaching Strategy
            </label>
            <select
              id="sess-strategy"
              value={teachingStrategy}
              onChange={(e) => setTeachingStrategy(e.target.value as TeachingStyle)}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="balanced">Balanced</option>
              <option value="step_by_step">Step by Step</option>
              <option value="example_driven">Example Driven</option>
              <option value="concise">Concise</option>
            </select>
          </div>

          <div className="sm:col-span-3">
            <label htmlFor="sess-summary" className="block text-xs font-medium text-slate-300">
              Session Summary / Notes
            </label>
            <textarea
              id="sess-summary"
              rows={2}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="Learning objectives or session summary"
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div className="sm:col-span-3 flex justify-end">
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-4 py-2 text-sm font-medium text-cyan-200 transition hover:bg-cyan-500/25 disabled:opacity-50"
            >
              <Play className="h-4 w-4" />
              {submitting
                ? 'Saving...'
                : editingId !== null
                  ? 'Save Session Updates'
                  : 'Start Learning Session'}
            </button>
          </div>
        </form>
      </section>

      {/* Session History */}
      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <h2 className="text-base font-semibold text-white">
          Session History ({sessions.length})
        </h2>
        <div className="mt-4">
          {previousSessions.length === 0 ? (
            <EmptyState
              icon={Clock}
              title="No Learning Sessions Yet"
              description="Start your first learning session above. Session numbers increment automatically per student."
            />
          ) : (
            <div className="space-y-3">
              {previousSessions.map((session) => (
                <div
                  key={session.id}
                  className="rounded-xl border border-slate-800 bg-[#070B19] p-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-md border border-blue-500/30 bg-blue-500/10 px-2 py-0.5 text-xs font-medium text-blue-200">
                        Session #{session.session_number}
                      </span>
                      <span className="text-sm font-semibold text-white">
                        {session.focus_topic ?? 'General Placement Practice'}
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                          session.ended_at
                            ? 'bg-slate-800 text-slate-300'
                            : 'bg-cyan-500/15 text-cyan-300'
                        }`}
                      >
                        {formatDuration(session.started_at, session.ended_at)}
                      </span>
                    </div>
                    <p className="text-xs text-slate-400">
                      {formatLabel(session.difficulty_level)} ·{' '}
                      {formatLabel(session.teaching_strategy)} · Started{' '}
                      {formatDateTime(session.started_at)}
                      {session.ended_at ? ` · Ended ${formatDateTime(session.ended_at)}` : ''}
                    </p>
                    {session.summary && (
                      <p className="text-xs text-slate-300">{session.summary}</p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    {!session.ended_at && (
                      <button
                        type="button"
                        onClick={() => void handleEndSession(session)}
                        className="inline-flex items-center gap-1 rounded-lg border border-amber-500/30 bg-amber-500/10 px-2.5 py-1.5 text-xs text-amber-200 hover:bg-amber-500/20"
                      >
                        <Square className="h-3 w-3" />
                        End
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => {
                        setEditingId(session.id)
                        setFocusTopic(session.focus_topic ?? '')
                        setDifficultyLevel(session.difficulty_level)
                        setTeachingStrategy(session.teaching_strategy)
                        setSummary(session.summary ?? '')
                      }}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800/70 px-2.5 py-1.5 text-xs text-slate-200 hover:border-cyan-400"
                    >
                      <Edit2 className="h-3 w-3" />
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeleteTarget(session)}
                      className="inline-flex items-center gap-1 rounded-lg border border-rose-500/30 bg-rose-500/10 px-2.5 py-1.5 text-xs text-rose-300 hover:bg-rose-500/20"
                    >
                      <Trash2 className="h-3 w-3" />
                      Delete
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Delete Learning Session"
        description={
          deleteTarget
            ? `Delete Session #${deleteTarget.session_number}? Any linked attempts or memories will remain with session_id cleared.`
            : ''
        }
        busy={deleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  )
}
