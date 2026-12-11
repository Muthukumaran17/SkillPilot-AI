import { useState, type FormEvent } from 'react'
import { CheckCircle2, FileQuestion, Plus, Trash2, XCircle } from 'lucide-react'
import {
  createQuestionAttempt,
  deleteQuestionAttempt,
  listQuestionAttempts,
} from '../api/attempts'
import { ApiError } from '../api/client'
import type {
  DifficultyLevel,
  LearningSession,
  QuestionAttempt,
  QuestionCategory,
  Student,
} from '../api/types'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { EmptyState } from '../components/EmptyState'
import { FeedbackBanner } from '../components/FeedbackBanner'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import type { NavSection } from '../hooks/useStudentWorkspace'
import { formatDateTime, formatLabel } from '../utils/format'

interface AttemptsPageProps {
  activeStudent: Student | null
  loading: boolean
  attempts: QuestionAttempt[]
  setAttempts: React.Dispatch<React.SetStateAction<QuestionAttempt[]>>
  sessions: LearningSession[]
  onNavigate: (section: NavSection) => void
}

export function AttemptsPage({
  activeStudent,
  loading,
  attempts,
  setAttempts,
  sessions,
  onNavigate,
}: AttemptsPageProps) {
  const [banner, setBanner] = useState<{ type: 'success' | 'error'; message: string } | null>(
    null,
  )
  const [sessionFilter, setSessionFilter] = useState<string>('')
  const [filtering, setFiltering] = useState(false)

  const [sessionId, setSessionId] = useState<string>('')
  const [topic, setTopic] = useState('')
  const [category, setCategory] = useState<QuestionCategory>('aptitude')
  const [difficulty, setDifficulty] = useState<DifficultyLevel>('medium')
  const [questionText, setQuestionText] = useState('')
  const [studentAnswer, setStudentAnswer] = useState('')
  const [isCorrect, setIsCorrect] = useState(true)
  const [score, setScore] = useState(100)
  const [evaluationFeedback, setEvaluationFeedback] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const [deleteTarget, setDeleteTarget] = useState<QuestionAttempt | null>(null)
  const [deleting, setDeleting] = useState(false)

  if (loading) {
    return <LoadingSkeleton cards={3} rows={4} />
  }

  if (!activeStudent) {
    return (
      <EmptyState
        icon={FileQuestion}
        title="No Student Profile Selected"
        description="Select or register a student profile to record and review question attempts."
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

  const handleFilterChange = async (nextSessionId: string) => {
    setSessionFilter(nextSessionId)
    setFiltering(true)
    setBanner(null)
    try {
      const filtered = await listQuestionAttempts(activeStudent.id, {
        session_id: nextSessionId ? Number(nextSessionId) : undefined,
      })
      setAttempts(filtered)
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to filter attempts.',
      })
    } finally {
      setFiltering(false)
    }
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setBanner(null)
    const trimmedTopic = topic.trim()
    const trimmedQuestion = questionText.trim()
    if (!trimmedTopic || !trimmedQuestion) {
      setBanner({ type: 'error', message: 'Topic and question text are required.' })
      return
    }
    if (score < 0 || score > 100) {
      setBanner({ type: 'error', message: 'Score must be between 0 and 100.' })
      return
    }

    setSubmitting(true)
    try {
      const created = await createQuestionAttempt(activeStudent.id, {
        session_id: sessionId ? Number(sessionId) : null,
        topic: trimmedTopic,
        category,
        difficulty,
        question_text: trimmedQuestion,
        student_answer: studentAnswer.trim() || null,
        is_correct: isCorrect,
        score,
        evaluation_feedback: evaluationFeedback.trim() || null,
      })
      setAttempts((prev) => [created, ...prev])
      setTopic('')
      setQuestionText('')
      setStudentAnswer('')
      setEvaluationFeedback('')
      setBanner({
        type: 'success',
        message: `Recorded question attempt for "${created.topic}".`,
      })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to record question attempt.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  const handleConfirmDelete = async () => {
    if (!deleteTarget) {
      return
    }
    setDeleting(true)
    setBanner(null)
    try {
      await deleteQuestionAttempt(activeStudent.id, deleteTarget.id)
      setAttempts((prev) => prev.filter((item) => item.id !== deleteTarget.id))
      setDeleteTarget(null)
      setBanner({ type: 'success', message: 'Deleted question attempt.' })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to delete question attempt.',
      })
    } finally {
      setDeleting(false)
    }
  }

  const correctCount = attempts.filter((item) => item.is_correct).length
  const incorrectCount = attempts.length - correctCount
  const avgScore =
    attempts.length > 0
      ? Math.round(attempts.reduce((sum, item) => sum + item.score, 0) / attempts.length)
      : null

  return (
    <div className="space-y-6">
      {banner && (
        <FeedbackBanner
          type={banner.type}
          message={banner.message}
          onDismiss={() => setBanner(null)}
        />
      )}

      {/* Performance Summary */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-4">
          <p className="text-xs uppercase tracking-wider text-slate-400">Total Attempts</p>
          <p className="mt-2 text-2xl font-semibold text-white">{attempts.length}</p>
        </div>
        <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-4">
          <p className="text-xs uppercase tracking-wider text-slate-400">Correct / Incorrect</p>
          <p className="mt-2 text-2xl font-semibold text-white">
            <span className="text-emerald-300">{correctCount}</span> /{' '}
            <span className="text-rose-300">{incorrectCount}</span>
          </p>
        </div>
        <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-4">
          <p className="text-xs uppercase tracking-wider text-slate-400">Average Score</p>
          <p className="mt-2 text-2xl font-semibold text-cyan-300">
            {avgScore !== null ? `${avgScore}%` : '—'}
          </p>
        </div>
      </div>

      {/* Record Attempt Form */}
      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <h2 className="border-b border-slate-800/80 pb-4 text-base font-semibold text-white">
          Record Question Attempt
        </h2>
        <form onSubmit={(e) => void handleSubmit(e)} className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label htmlFor="att-session" className="block text-xs font-medium text-slate-300">
              Linked Session
            </label>
            <select
              id="att-session"
              value={sessionId}
              onChange={(e) => setSessionId(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="">No linked session</option>
              {sessions.map((sess) => (
                <option key={sess.id} value={sess.id}>
                  Session #{sess.session_number} ({sess.focus_topic ?? 'General'})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="att-topic" className="block text-xs font-medium text-slate-300">
              Topic *
            </label>
            <input
              id="att-topic"
              type="text"
              required
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g. Probability"
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="att-category" className="block text-xs font-medium text-slate-300">
              Category
            </label>
            <select
              id="att-category"
              value={category}
              onChange={(e) => setCategory(e.target.value as QuestionCategory)}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="aptitude">Aptitude</option>
              <option value="programming">Programming</option>
            </select>
          </div>

          <div>
            <label htmlFor="att-difficulty" className="block text-xs font-medium text-slate-300">
              Difficulty
            </label>
            <select
              id="att-difficulty"
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value as DifficultyLevel)}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="att-question" className="block text-xs font-medium text-slate-300">
              Question Text *
            </label>
            <textarea
              id="att-question"
              rows={2}
              required
              value={questionText}
              onChange={(e) => setQuestionText(e.target.value)}
              placeholder="Enter aptitude or coding prompt"
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="att-answer" className="block text-xs font-medium text-slate-300">
              Student Answer
            </label>
            <textarea
              id="att-answer"
              rows={2}
              value={studentAnswer}
              onChange={(e) => setStudentAnswer(e.target.value)}
              placeholder="Answer submitted by the student"
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="att-score" className="block text-xs font-medium text-slate-300">
              Score (0-100)
            </label>
            <input
              id="att-score"
              type="number"
              min={0}
              max={100}
              value={score}
              onChange={(e) => setScore(Number(e.target.value))}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div className="flex items-end pb-2">
            <label className="inline-flex items-center gap-2 text-sm text-slate-200 cursor-pointer">
              <input
                type="checkbox"
                checked={isCorrect}
                onChange={(e) => setIsCorrect(e.target.checked)}
                className="h-4 w-4 rounded border-slate-600 bg-[#070B19] text-cyan-500"
              />
              Marked Correct
            </label>
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="att-eval" className="block text-xs font-medium text-slate-300">
              Evaluation Feedback
            </label>
            <input
              id="att-eval"
              type="text"
              value={evaluationFeedback}
              onChange={(e) => setEvaluationFeedback(e.target.value)}
              placeholder="Feedback or reasoning summary"
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div className="sm:col-span-2 lg:col-span-4 flex justify-end">
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-4 py-2 text-sm font-medium text-cyan-200 transition hover:bg-cyan-500/25 disabled:opacity-50"
            >
              <Plus className="h-4 w-4" />
              {submitting ? 'Recording...' : 'Record Attempt'}
            </button>
          </div>
        </form>
      </section>

      {/* Attempt History */}
      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="text-base font-semibold text-white">Question History</h2>
          <select
            aria-label="Filter attempts by session"
            value={sessionFilter}
            onChange={(e) => void handleFilterChange(e.target.value)}
            className="rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-1.5 text-xs text-white focus:border-cyan-400 focus:outline-none"
          >
            <option value="">All Sessions</option>
            {sessions.map((sess) => (
              <option key={sess.id} value={sess.id}>
                Session #{sess.session_number} ({sess.focus_topic ?? 'General'})
              </option>
            ))}
          </select>
        </div>

        <div className="mt-4">
          {filtering ? (
            <LoadingSkeleton rows={3} />
          ) : attempts.length === 0 ? (
            <EmptyState
              icon={FileQuestion}
              title="No Question Attempts Found"
              description="Record a question attempt above or switch the session filter."
            />
          ) : (
            <div className="space-y-3">
              {attempts.map((attempt) => (
                <div
                  key={attempt.id}
                  className="rounded-xl border border-slate-800 bg-[#070B19] p-4 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"
                >
                  <div className="space-y-1.5 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      {attempt.is_correct ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-medium text-emerald-300">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Correct
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/15 px-2.5 py-0.5 text-xs font-medium text-rose-300">
                          <XCircle className="h-3.5 w-3.5" />
                          Incorrect
                        </span>
                      )}
                      <span className="rounded-md border border-purple-500/30 bg-purple-500/10 px-2 py-0.5 text-xs text-purple-200">
                        {formatLabel(attempt.category)} · {formatLabel(attempt.difficulty)}
                      </span>
                      <span className="text-sm font-semibold text-white">{attempt.topic}</span>
                      <span className="text-xs font-medium text-cyan-300">
                        Score: {Math.round(attempt.score)}%
                      </span>
                      {attempt.session_id && (
                        <span className="text-xs text-slate-400">
                          Session ID #{attempt.session_id}
                        </span>
                      )}
                    </div>
                    <p className="text-sm text-slate-200">{attempt.question_text}</p>
                    {attempt.student_answer && (
                      <p className="text-xs text-slate-400">Answer: {attempt.student_answer}</p>
                    )}
                    {attempt.evaluation_feedback && (
                      <p className="text-xs text-cyan-200/90">
                        Evaluation: {attempt.evaluation_feedback}
                      </p>
                    )}
                    <p className="text-[11px] text-slate-500">
                      Recorded {formatDateTime(attempt.created_at)}
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => setDeleteTarget(attempt)}
                    className="inline-flex items-center gap-1 self-start rounded-lg border border-rose-500/30 bg-rose-500/10 px-2.5 py-1.5 text-xs text-rose-300 hover:bg-rose-500/20"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Delete Question Attempt"
        description="Delete this question attempt record from MySQL?"
        busy={deleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  )
}
