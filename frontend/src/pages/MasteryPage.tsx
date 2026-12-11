import { useState, type FormEvent } from 'react'
import { AlertTriangle, BarChart3, Edit2, Plus, ShieldCheck, Trash2 } from 'lucide-react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ApiError } from '../api/client'
import {
  createTopicMastery,
  deleteTopicMastery,
  updateTopicMastery,
} from '../api/mastery'
import type {
  MasteryCategory,
  MasteryClassification,
  QuestionAttempt,
  Student,
  TopicMastery,
} from '../api/types'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { EmptyState } from '../components/EmptyState'
import { FeedbackBanner } from '../components/FeedbackBanner'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import type { NavSection } from '../hooks/useStudentWorkspace'
import { clampPercentage, formatDateTime, formatLabel } from '../utils/format'

interface MasteryPageProps {
  activeStudent: Student | null
  loading: boolean
  masteries: TopicMastery[]
  setMasteries: React.Dispatch<React.SetStateAction<TopicMastery[]>>
  attempts: QuestionAttempt[]
  onNavigate: (section: NavSection) => void
}

export function MasteryPage({
  activeStudent,
  loading,
  masteries,
  setMasteries,
  attempts,
  onNavigate,
}: MasteryPageProps) {
  const [banner, setBanner] = useState<{ type: 'success' | 'error'; message: string } | null>(
    null,
  )

  const [editingId, setEditingId] = useState<number | null>(null)
  const [topic, setTopic] = useState('')
  const [category, setCategory] = useState<MasteryCategory>('aptitude')
  const [attemptsCount, setAttemptsCount] = useState(0)
  const [correctCount, setCorrectCount] = useState(0)
  const [masteryScore, setMasteryScore] = useState(0)
  const [classification, setClassification] = useState<MasteryClassification>('developing')
  const [submitting, setSubmitting] = useState(false)

  const [deleteTarget, setDeleteTarget] = useState<TopicMastery | null>(null)
  const [deleting, setDeleting] = useState(false)

  if (loading) {
    return <LoadingSkeleton cards={2} rows={4} />
  }

  if (!activeStudent) {
    return (
      <EmptyState
        icon={BarChart3}
        title="No Student Profile Selected"
        description="Select or register a student profile to inspect and update topic mastery."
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
    setTopic('')
    setCategory('aptitude')
    setAttemptsCount(0)
    setCorrectCount(0)
    setMasteryScore(0)
    setClassification('developing')
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setBanner(null)
    const trimmedTopic = topic.trim()
    if (!trimmedTopic) {
      setBanner({ type: 'error', message: 'Topic name is required.' })
      return
    }
    if (attemptsCount < 0 || correctCount < 0) {
      setBanner({ type: 'error', message: 'Attempt and correct counts cannot be negative.' })
      return
    }
    if (correctCount > attemptsCount) {
      setBanner({
        type: 'error',
        message: 'Correct answers count cannot exceed total attempts count.',
      })
      return
    }
    if (masteryScore < 0 || masteryScore > 100) {
      setBanner({ type: 'error', message: 'Mastery percentage must be between 0 and 100.' })
      return
    }

    setSubmitting(true)
    try {
      if (editingId !== null) {
        const updated = await updateTopicMastery(activeStudent.id, editingId, {
          topic: trimmedTopic,
          category,
          attempts_count: attemptsCount,
          correct_count: correctCount,
          mastery_score: masteryScore,
          classification,
        })
        setMasteries((prev) => prev.map((item) => (item.id === updated.id ? updated : item)))
        setBanner({ type: 'success', message: `Updated mastery for "${updated.topic}".` })
      } else {
        const created = await createTopicMastery(activeStudent.id, {
          topic: trimmedTopic,
          category,
          attempts_count: attemptsCount,
          correct_count: correctCount,
          mastery_score: masteryScore,
          classification,
        })
        setMasteries((prev) => [...prev, created])
        setBanner({ type: 'success', message: `Created mastery record for "${created.topic}".` })
      }
      resetForm()
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to save topic mastery.',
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
      await deleteTopicMastery(activeStudent.id, deleteTarget.id)
      setMasteries((prev) => prev.filter((item) => item.id !== deleteTarget.id))
      if (editingId === deleteTarget.id) {
        resetForm()
      }
      setBanner({ type: 'success', message: `Deleted topic mastery "${deleteTarget.topic}".` })
      setDeleteTarget(null)
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to delete topic mastery.',
      })
    } finally {
      setDeleting(false)
    }
  }

  const weakTopics = masteries.filter((item) => item.classification === 'weak')
  const strongTopics = masteries.filter((item) => item.classification === 'strong')

  const orderedAttempts = [...attempts].reverse()
  const scoreHistory = orderedAttempts.map((attempt, index) => ({
    label: `#${index + 1} (${attempt.topic})`,
    score: Math.round(attempt.score),
  }))

  return (
    <div className="space-y-6">
      {banner && (
        <FeedbackBanner
          type={banner.type}
          message={banner.message}
          onDismiss={() => setBanner(null)}
        />
      )}

      {/* Weak vs Strong Topics */}
      <div className="grid gap-4 md:grid-cols-2">
        <section className="rounded-2xl border border-rose-500/25 bg-[#0B1124] p-5">
          <div className="flex items-center gap-2 text-rose-300">
            <AlertTriangle className="h-4 w-4" />
            <h2 className="text-sm font-semibold">Weak Topics ({weakTopics.length})</h2>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {weakTopics.length === 0 ? (
              <p className="text-xs text-slate-400">No weak topics classified.</p>
            ) : (
              weakTopics.map((item) => (
                <span
                  key={item.id}
                  className="rounded-full border border-rose-500/30 bg-rose-500/10 px-3 py-1 text-xs font-medium text-rose-200"
                >
                  {item.topic} ({clampPercentage(item.mastery_score)}%)
                </span>
              ))
            )}
          </div>
        </section>

        <section className="rounded-2xl border border-cyan-500/25 bg-[#0B1124] p-5">
          <div className="flex items-center gap-2 text-cyan-300">
            <ShieldCheck className="h-4 w-4" />
            <h2 className="text-sm font-semibold">Strong Topics ({strongTopics.length})</h2>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {strongTopics.length === 0 ? (
              <p className="text-xs text-slate-400">No strong topics classified yet.</p>
            ) : (
              strongTopics.map((item) => (
                <span
                  key={item.id}
                  className="rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3 py-1 text-xs font-medium text-cyan-200"
                >
                  {item.topic} ({clampPercentage(item.mastery_score)}%)
                </span>
              ))
            )}
          </div>
        </section>
      </div>

      {/* Create / Update Mastery Form */}
      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <div className="flex items-center justify-between border-b border-slate-800/80 pb-4">
          <h2 className="text-base font-semibold text-white">
            {editingId !== null ? `Update Mastery #${editingId}` : 'Add Topic Mastery Record'}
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
            <label htmlFor="tm-topic" className="block text-xs font-medium text-slate-300">
              Topic *
            </label>
            <input
              id="tm-topic"
              type="text"
              required
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g. Time & Work"
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="tm-category" className="block text-xs font-medium text-slate-300">
              Category
            </label>
            <select
              id="tm-category"
              value={category}
              onChange={(e) => setCategory(e.target.value as MasteryCategory)}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="aptitude">Aptitude</option>
              <option value="dsa">DSA</option>
              <option value="core_cs">Core CS</option>
              <option value="coding">Coding</option>
              <option value="programming">Programming</option>
            </select>
          </div>

          <div>
            <label htmlFor="tm-class" className="block text-xs font-medium text-slate-300">
              Classification
            </label>
            <select
              id="tm-class"
              value={classification}
              onChange={(e) => setClassification(e.target.value as MasteryClassification)}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="weak">Weak</option>
              <option value="developing">Developing</option>
              <option value="strong">Strong</option>
            </select>
          </div>

          <div>
            <label htmlFor="tm-attempts" className="block text-xs font-medium text-slate-300">
              Attempts Count
            </label>
            <input
              id="tm-attempts"
              type="number"
              min={0}
              value={attemptsCount}
              onChange={(e) => setAttemptsCount(Number(e.target.value))}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="tm-correct" className="block text-xs font-medium text-slate-300">
              Correct Answers
            </label>
            <input
              id="tm-correct"
              type="number"
              min={0}
              value={correctCount}
              onChange={(e) => setCorrectCount(Number(e.target.value))}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="tm-score" className="block text-xs font-medium text-slate-300">
              Mastery Percentage (0-100)
            </label>
            <input
              id="tm-score"
              type="number"
              min={0}
              max={100}
              step={0.5}
              value={masteryScore}
              onChange={(e) => setMasteryScore(Number(e.target.value))}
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
                  ? 'Update Mastery'
                  : 'Create Mastery Record'}
            </button>
          </div>
        </form>
      </section>

      {/* Topic Mastery Table */}
      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <h2 className="text-base font-semibold text-white">Topic Mastery Breakdown</h2>
        <div className="mt-4">
          {masteries.length === 0 ? (
            <EmptyState
              icon={BarChart3}
              title="No Topic Masteries Recorded"
              description="Create a topic mastery record above to track attempts, accuracy, and weak/strong areas."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-800 text-xs uppercase tracking-wider text-slate-400">
                    <th className="py-3 pr-4">Topic</th>
                    <th className="py-3 pr-4">Category</th>
                    <th className="py-3 pr-4">Correct / Attempts</th>
                    <th className="py-3 pr-4">Mastery</th>
                    <th className="py-3 pr-4">Status</th>
                    <th className="py-3 pr-4">Last Practiced</th>
                    <th className="py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {masteries.map((item) => {
                    const pct = clampPercentage(item.mastery_score)
                    return (
                      <tr key={item.id} className="hover:bg-slate-800/25">
                        <td className="py-3 pr-4 font-medium text-white">{item.topic}</td>
                        <td className="py-3 pr-4 text-slate-300">{formatLabel(item.category)}</td>
                        <td className="py-3 pr-4 text-slate-300">
                          {item.correct_count} / {item.attempts_count}
                        </td>
                        <td className="py-3 pr-4">
                          <div className="flex items-center gap-2">
                            <div className="h-2 w-24 overflow-hidden rounded-full bg-slate-800">
                              <div
                                className="h-full rounded-full bg-gradient-to-r from-blue-500 to-cyan-400"
                                style={{ width: `${pct}%` }}
                              />
                            </div>
                            <span className="text-xs text-slate-200">{pct}%</span>
                          </div>
                        </td>
                        <td className="py-3 pr-4">
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                              item.classification === 'strong'
                                ? 'bg-cyan-500/15 text-cyan-300'
                                : item.classification === 'weak'
                                  ? 'bg-rose-500/15 text-rose-300'
                                  : 'bg-purple-500/15 text-purple-200'
                            }`}
                          >
                            {formatLabel(item.classification)}
                          </span>
                        </td>
                        <td className="py-3 pr-4 text-xs text-slate-400">
                          {formatDateTime(item.last_practiced_at)}
                        </td>
                        <td className="py-3 text-right space-x-2">
                          <button
                            type="button"
                            onClick={() => {
                              setEditingId(item.id)
                              setTopic(item.topic)
                              setCategory(item.category)
                              setAttemptsCount(item.attempts_count)
                              setCorrectCount(item.correct_count)
                              setMasteryScore(item.mastery_score)
                              setClassification(item.classification)
                            }}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800/70 px-2.5 py-1 text-xs text-slate-200 hover:border-cyan-400"
                          >
                            <Edit2 className="h-3 w-3" />
                            Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => setDeleteTarget(item)}
                            className="inline-flex items-center gap-1 rounded-lg border border-rose-500/30 bg-rose-500/10 px-2.5 py-1 text-xs text-rose-300 hover:bg-rose-500/20"
                          >
                            <Trash2 className="h-3 w-3" />
                            Delete
                          </button>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>

      {/* Progress Over Time (only shown when sufficient historical attempt data exists) */}
      {scoreHistory.length >= 2 && (
        <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
          <h2 className="text-base font-semibold text-white">Score Progression Over Attempts</h2>
          <p className="text-xs text-slate-400">
            Historical scores across {scoreHistory.length} recorded question attempts
          </p>
          <div className="mt-4 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={scoreHistory} margin={{ top: 8, right: 16, left: -16, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="label" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#070B19',
                    borderColor: '#334155',
                    borderRadius: '12px',
                    color: '#f8fafc',
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="score"
                  stroke="#22d3ee"
                  strokeWidth={2.5}
                  dot={{ fill: '#8b5cf6', r: 4 }}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Delete Topic Mastery Record"
        description={
          deleteTarget
            ? `Remove mastery tracking for "${deleteTarget.topic}"?`
            : ''
        }
        busy={deleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  )
}
