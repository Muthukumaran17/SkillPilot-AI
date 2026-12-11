import { useState, type FormEvent } from 'react'
import { Edit2, MessageSquareHeart, Plus, Star, Trash2 } from 'lucide-react'
import { ApiError } from '../api/client'
import {
  createUserFeedback,
  deleteUserFeedback,
  updateUserFeedback,
} from '../api/feedback'
import type {
  LearningSession,
  PaceFeedback,
  Student,
  StylePreference,
  UserFeedback,
} from '../api/types'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { EmptyState } from '../components/EmptyState'
import { FeedbackBanner } from '../components/FeedbackBanner'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import type { NavSection } from '../hooks/useStudentWorkspace'
import { formatDateTime, formatLabel } from '../utils/format'

interface FeedbackPageProps {
  activeStudent: Student | null
  loading: boolean
  feedbackEntries: UserFeedback[]
  setFeedbackEntries: React.Dispatch<React.SetStateAction<UserFeedback[]>>
  sessions: LearningSession[]
  onNavigate: (section: NavSection) => void
}

export function FeedbackPage({
  activeStudent,
  loading,
  feedbackEntries,
  setFeedbackEntries,
  sessions,
  onNavigate,
}: FeedbackPageProps) {
  const [banner, setBanner] = useState<{ type: 'success' | 'error'; message: string } | null>(
    null,
  )

  const [editingId, setEditingId] = useState<number | null>(null)
  const [sessionId, setSessionId] = useState('')
  const [rating, setRating] = useState(5)
  const [paceFeedback, setPaceFeedback] = useState<PaceFeedback | ''>('just_right')
  const [stylePreference, setStylePreference] = useState<StylePreference | ''>('more_examples')
  const [comment, setComment] = useState('')
  const [appliedAdaptation, setAppliedAdaptation] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const [deleteTarget, setDeleteTarget] = useState<UserFeedback | null>(null)
  const [deleting, setDeleting] = useState(false)

  if (loading) {
    return <LoadingSkeleton rows={3} />
  }

  if (!activeStudent) {
    return (
      <EmptyState
        icon={MessageSquareHeart}
        title="No Student Profile Selected"
        description="Select or register a student profile to submit and manage learning feedback."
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

  const resetForm = () => {
    setEditingId(null)
    setSessionId('')
    setRating(5)
    setPaceFeedback('just_right')
    setStylePreference('more_examples')
    setComment('')
    setAppliedAdaptation('')
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setBanner(null)
    if (rating < 1 || rating > 5) {
      setBanner({ type: 'error', message: 'Rating must be between 1 and 5.' })
      return
    }

    setSubmitting(true)
    try {
      const payload = {
        session_id: sessionId ? Number(sessionId) : null,
        rating,
        pace_feedback: paceFeedback || null,
        style_preference: stylePreference || null,
        comment: comment.trim() || null,
        applied_adaptation: appliedAdaptation.trim() || null,
      }

      if (editingId !== null) {
        const updated = await updateUserFeedback(activeStudent.id, editingId, payload)
        setFeedbackEntries((prev) =>
          prev.map((item) => (item.id === updated.id ? updated : item)),
        )
        setBanner({ type: 'success', message: `Updated feedback #${updated.id}.` })
      } else {
        const created = await createUserFeedback(activeStudent.id, payload)
        setFeedbackEntries((prev) => [created, ...prev])
        setBanner({
          type: 'success',
          message: `Thank you! Recorded ${created.rating}/5 feedback in MySQL.`,
        })
      }
      resetForm()
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to submit feedback.',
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
      await deleteUserFeedback(activeStudent.id, deleteTarget.id)
      setFeedbackEntries((prev) => prev.filter((item) => item.id !== deleteTarget.id))
      if (editingId === deleteTarget.id) {
        resetForm()
      }
      setDeleteTarget(null)
      setBanner({ type: 'success', message: 'Deleted feedback entry.' })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to delete feedback.',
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

      {/* Submit Feedback Form */}
      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <div className="flex items-center justify-between border-b border-slate-800/80 pb-4">
          <h2 className="text-base font-semibold text-white">
            {editingId !== null ? `Edit Feedback #${editingId}` : 'Submit Learning Feedback'}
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

        <form onSubmit={(e) => void handleSubmit(e)} className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <span className="block text-xs font-medium text-slate-300">Rating (1-5) *</span>
            <div className="mt-2 flex items-center gap-1.5">
              {[1, 2, 3, 4, 5].map((value) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => setRating(value)}
                  aria-label={`Rate ${value} out of 5`}
                  className={`rounded-lg border p-2 transition ${
                    value <= rating
                      ? 'border-amber-400/50 bg-amber-400/15 text-amber-300'
                      : 'border-slate-800 bg-[#070B19] text-slate-500 hover:text-slate-300'
                  }`}
                >
                  <Star className={`h-4 w-4 ${value <= rating ? 'fill-amber-300' : ''}`} />
                </button>
              ))}
              <span className="ml-2 text-xs font-medium text-slate-300">{rating}/5</span>
            </div>
          </div>

          <div>
            <label htmlFor="fb-pace" className="block text-xs font-medium text-slate-300">
              Pace Feedback
            </label>
            <select
              id="fb-pace"
              value={paceFeedback}
              onChange={(e) => setPaceFeedback(e.target.value as PaceFeedback | '')}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="">Not specified</option>
              <option value="too_fast">Too Fast</option>
              <option value="just_right">Just Right</option>
              <option value="too_slow">Too Slow</option>
            </select>
          </div>

          <div>
            <label htmlFor="fb-style" className="block text-xs font-medium text-slate-300">
              Style Preference
            </label>
            <select
              id="fb-style"
              value={stylePreference}
              onChange={(e) => setStylePreference(e.target.value as StylePreference | '')}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="">Not specified</option>
              <option value="more_examples">More Examples</option>
              <option value="deeper_theory">Deeper Theory</option>
              <option value="concise_hints">Concise Hints</option>
              <option value="step_by_step">Step by Step</option>
            </select>
          </div>

          <div>
            <label htmlFor="fb-session" className="block text-xs font-medium text-slate-300">
              Linked Session
            </label>
            <select
              id="fb-session"
              value={sessionId}
              onChange={(e) => setSessionId(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="">General feedback</option>
              {sessions.map((sess) => (
                <option key={sess.id} value={sess.id}>
                  Session #{sess.session_number} ({sess.focus_topic ?? 'General'})
                </option>
              ))}
            </select>
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="fb-adaptation" className="block text-xs font-medium text-slate-300">
              Applied Adaptation Note
            </label>
            <input
              id="fb-adaptation"
              type="text"
              value={appliedAdaptation}
              onChange={(e) => setAppliedAdaptation(e.target.value)}
              placeholder="Optional adaptation rule triggered by this feedback"
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div className="sm:col-span-2 lg:col-span-3">
            <label htmlFor="fb-comment" className="block text-xs font-medium text-slate-300">
              Comments
            </label>
            <textarea
              id="fb-comment"
              rows={2}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="What worked well or should change in the next session?"
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div className="sm:col-span-2 lg:col-span-3 flex justify-end">
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-4 py-2 text-sm font-medium text-cyan-200 transition hover:bg-cyan-500/25 disabled:opacity-50"
            >
              <Plus className="h-4 w-4" />
              {submitting
                ? 'Saving...'
                : editingId !== null
                  ? 'Update Feedback'
                  : 'Submit Feedback'}
            </button>
          </div>
        </form>
      </section>

      {/* Feedback History */}
      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <h2 className="text-base font-semibold text-white">
          Previous Feedback ({feedbackEntries.length})
        </h2>
        <div className="mt-4">
          {feedbackEntries.length === 0 ? (
            <EmptyState
              icon={MessageSquareHeart}
              title="No Feedback Submitted Yet"
              description="Submit ratings and pace/style preferences above to store feedback in MySQL."
            />
          ) : (
            <div className="space-y-3">
              {feedbackEntries.map((entry) => (
                <div
                  key={entry.id}
                  className="rounded-xl border border-slate-800 bg-[#070B19] p-4 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"
                >
                  <div className="space-y-1.5 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-full bg-amber-400/15 px-2.5 py-0.5 text-xs font-semibold text-amber-300">
                        {entry.rating} / 5 Stars
                      </span>
                      {entry.pace_feedback && (
                        <span className="rounded-md border border-blue-500/30 bg-blue-500/10 px-2 py-0.5 text-xs text-blue-200">
                          Pace: {formatLabel(entry.pace_feedback)}
                        </span>
                      )}
                      {entry.style_preference && (
                        <span className="rounded-md border border-purple-500/30 bg-purple-500/10 px-2 py-0.5 text-xs text-purple-200">
                          Style: {formatLabel(entry.style_preference)}
                        </span>
                      )}
                      {entry.session_id && (
                        <span className="text-xs text-slate-400">
                          Session ID #{entry.session_id}
                        </span>
                      )}
                    </div>
                    {entry.comment && <p className="text-sm text-slate-200">{entry.comment}</p>}
                    {entry.applied_adaptation && (
                      <p className="text-xs text-cyan-300">
                        Adaptation: {entry.applied_adaptation}
                      </p>
                    )}
                    <p className="text-[11px] text-slate-500">
                      Submitted {formatDateTime(entry.created_at)}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => {
                        setEditingId(entry.id)
                        setSessionId(entry.session_id ? String(entry.session_id) : '')
                        setRating(entry.rating)
                        setPaceFeedback(entry.pace_feedback ?? '')
                        setStylePreference(entry.style_preference ?? '')
                        setComment(entry.comment ?? '')
                        setAppliedAdaptation(entry.applied_adaptation ?? '')
                      }}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800/70 px-2.5 py-1.5 text-xs text-slate-200 hover:border-cyan-400"
                    >
                      <Edit2 className="h-3 w-3" />
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeleteTarget(entry)}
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
        title="Delete Feedback Entry"
        description="Delete this student feedback record from MySQL?"
        busy={deleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  )
}
