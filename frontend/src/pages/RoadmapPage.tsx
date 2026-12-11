import { useState, type FormEvent } from 'react'
import { CheckCircle2, Compass, Edit2, Plus, Trash2 } from 'lucide-react'
import { ApiError } from '../api/client'
import {
  createRoadmapItem,
  deleteRoadmapItem,
  listRoadmapItems,
  updateRoadmapItem,
} from '../api/roadmap'
import type { RoadmapCategory, RoadmapItem, RoadmapStatus, Student } from '../api/types'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { EmptyState } from '../components/EmptyState'
import { FeedbackBanner } from '../components/FeedbackBanner'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import type { NavSection } from '../hooks/useStudentWorkspace'
import { clampPercentage, formatDateTime, formatLabel } from '../utils/format'

interface RoadmapPageProps {
  activeStudent: Student | null
  loading: boolean
  items: RoadmapItem[]
  setItems: React.Dispatch<React.SetStateAction<RoadmapItem[]>>
  onNavigate: (section: NavSection) => void
}

export function RoadmapPage({
  activeStudent,
  loading,
  items,
  setItems,
  onNavigate,
}: RoadmapPageProps) {
  const [banner, setBanner] = useState<{ type: 'success' | 'error'; message: string } | null>(
    null,
  )
  const [categoryFilter, setCategoryFilter] = useState<RoadmapCategory | ''>('')
  const [statusFilter, setStatusFilter] = useState<RoadmapStatus | ''>('')
  const [filtering, setFiltering] = useState(false)

  // Form state (used for both create and edit)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [topic, setTopic] = useState('')
  const [category, setCategory] = useState<RoadmapCategory>('dsa')
  const [priority, setPriority] = useState(1)
  const [status, setStatus] = useState<RoadmapStatus>('pending')
  const [masteryScore, setMasteryScore] = useState(0)
  const [notes, setNotes] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const [deleteTarget, setDeleteTarget] = useState<RoadmapItem | null>(null)
  const [deleting, setDeleting] = useState(false)

  if (loading) {
    return <LoadingSkeleton cards={2} rows={4} />
  }

  if (!activeStudent) {
    return (
      <EmptyState
        icon={Compass}
        title="No Student Profile Selected"
        description="Select or register a student profile to build and track a personalized learning roadmap."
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
    setCategory('dsa')
    setPriority(1)
    setStatus('pending')
    setMasteryScore(0)
    setNotes('')
  }

  const applyServerFilter = async (
    nextCategory: RoadmapCategory | '',
    nextStatus: RoadmapStatus | '',
  ) => {
    setCategoryFilter(nextCategory)
    setStatusFilter(nextStatus)
    setFiltering(true)
    setBanner(null)
    try {
      const filtered = await listRoadmapItems(activeStudent.id, {
        category: nextCategory || undefined,
        status: nextStatus || undefined,
      })
      setItems(filtered)
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to filter roadmap items.',
      })
    } finally {
      setFiltering(false)
    }
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setBanner(null)
    const trimmedTopic = topic.trim()
    if (!trimmedTopic) {
      setBanner({ type: 'error', message: 'Topic name is required.' })
      return
    }
    if (priority < 1 || priority > 10) {
      setBanner({ type: 'error', message: 'Priority must be between 1 and 10.' })
      return
    }
    if (masteryScore < 0 || masteryScore > 100) {
      setBanner({ type: 'error', message: 'Mastery score must be between 0 and 100.' })
      return
    }

    setSubmitting(true)
    try {
      if (editingId !== null) {
        const updated = await updateRoadmapItem(activeStudent.id, editingId, {
          topic: trimmedTopic,
          category,
          priority,
          status,
          mastery_score: masteryScore,
          notes: notes.trim() || null,
        })
        setItems((prev) => prev.map((item) => (item.id === updated.id ? updated : item)))
        setBanner({ type: 'success', message: `Updated roadmap item "${updated.topic}".` })
      } else {
        const created = await createRoadmapItem(activeStudent.id, {
          topic: trimmedTopic,
          category,
          priority,
          status,
          mastery_score: masteryScore,
          notes: notes.trim() || null,
        })
        setItems((prev) => [...prev, created])
        setBanner({ type: 'success', message: `Added "${created.topic}" to learning roadmap.` })
      }
      resetForm()
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to save roadmap item.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  const handleQuickStatus = async (item: RoadmapItem, nextStatus: RoadmapStatus) => {
    setBanner(null)
    try {
      const updated = await updateRoadmapItem(activeStudent.id, item.id, { status: nextStatus })
      setItems((prev) => prev.map((row) => (row.id === updated.id ? updated : row)))
      setBanner({
        type: 'success',
        message: `Marked "${updated.topic}" as ${formatLabel(updated.status)}.`,
      })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to update status.',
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
      await deleteRoadmapItem(activeStudent.id, deleteTarget.id)
      setItems((prev) => prev.filter((item) => item.id !== deleteTarget.id))
      if (editingId === deleteTarget.id) {
        resetForm()
      }
      setBanner({ type: 'success', message: `Deleted roadmap item "${deleteTarget.topic}".` })
      setDeleteTarget(null)
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to delete roadmap item.',
      })
    } finally {
      setDeleting(false)
    }
  }

  const completedCount = items.filter((item) => item.status === 'completed').length
  const pendingCount = items.filter((item) => item.status !== 'completed').length

  return (
    <div className="space-y-6">
      {banner && (
        <FeedbackBanner
          type={banner.type}
          message={banner.message}
          onDismiss={() => setBanner(null)}
        />
      )}

      {/* Summary Counts */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-4">
          <p className="text-xs uppercase tracking-wider text-slate-400">Visible Milestones</p>
          <p className="mt-2 text-2xl font-semibold text-white">{items.length}</p>
        </div>
        <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-4">
          <p className="text-xs uppercase tracking-wider text-slate-400">Completed</p>
          <p className="mt-2 text-2xl font-semibold text-cyan-300">{completedCount}</p>
        </div>
        <div className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-4">
          <p className="text-xs uppercase tracking-wider text-slate-400">Pending / Active</p>
          <p className="mt-2 text-2xl font-semibold text-purple-300">{pendingCount}</p>
        </div>
      </div>

      {/* Create / Edit Form */}
      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <div className="flex items-center justify-between border-b border-slate-800/80 pb-4">
          <h2 className="text-base font-semibold text-white">
            {editingId !== null ? `Edit Roadmap Item #${editingId}` : 'Add Roadmap Milestone'}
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

        <form onSubmit={(e) => void handleSubmit(e)} className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="sm:col-span-2">
            <label htmlFor="rm-topic" className="block text-xs font-medium text-slate-300">
              Topic *
            </label>
            <input
              id="rm-topic"
              type="text"
              required
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g. Dynamic Programming"
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="rm-category" className="block text-xs font-medium text-slate-300">
              Category
            </label>
            <select
              id="rm-category"
              value={category}
              onChange={(e) => setCategory(e.target.value as RoadmapCategory)}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="dsa">DSA</option>
              <option value="aptitude">Aptitude</option>
              <option value="core_cs">Core CS</option>
              <option value="coding">Coding</option>
            </select>
          </div>

          <div>
            <label htmlFor="rm-status" className="block text-xs font-medium text-slate-300">
              Status
            </label>
            <select
              id="rm-status"
              value={status}
              onChange={(e) => setStatus(e.target.value as RoadmapStatus)}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="pending">Pending</option>
              <option value="in_progress">In Progress</option>
              <option value="completed">Completed</option>
            </select>
          </div>

          <div>
            <label htmlFor="rm-priority" className="block text-xs font-medium text-slate-300">
              Priority (1-10)
            </label>
            <input
              id="rm-priority"
              type="number"
              min={1}
              max={10}
              value={priority}
              onChange={(e) => setPriority(Number(e.target.value))}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="rm-mastery" className="block text-xs font-medium text-slate-300">
              Mastery % (0-100)
            </label>
            <input
              id="rm-mastery"
              type="number"
              min={0}
              max={100}
              step={1}
              value={masteryScore}
              onChange={(e) => setMasteryScore(Number(e.target.value))}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="rm-notes" className="block text-xs font-medium text-slate-300">
              Notes
            </label>
            <input
              id="rm-notes"
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Focus areas or practice notes"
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
              {submitting
                ? 'Saving...'
                : editingId !== null
                  ? 'Update Milestone'
                  : 'Add Milestone'}
            </button>
          </div>
        </form>
      </section>

      {/* Filters & List */}
      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="text-base font-semibold text-white">Roadmap Milestones</h2>
          <div className="flex flex-wrap gap-3">
            <select
              aria-label="Filter by category"
              value={categoryFilter}
              onChange={(e) =>
                void applyServerFilter(e.target.value as RoadmapCategory | '', statusFilter)
              }
              className="rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-1.5 text-xs text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="">All Categories</option>
              <option value="dsa">DSA</option>
              <option value="aptitude">Aptitude</option>
              <option value="core_cs">Core CS</option>
              <option value="coding">Coding</option>
            </select>

            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) =>
                void applyServerFilter(categoryFilter, e.target.value as RoadmapStatus | '')
              }
              className="rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-1.5 text-xs text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="">All Statuses</option>
              <option value="pending">Pending</option>
              <option value="in_progress">In Progress</option>
              <option value="completed">Completed</option>
            </select>
          </div>
        </div>

        <div className="mt-4">
          {filtering ? (
            <LoadingSkeleton rows={3} />
          ) : items.length === 0 ? (
            <EmptyState
              icon={Compass}
              title="No Roadmap Items Found"
              description="Add a topic milestone above or adjust your category/status filters."
            />
          ) : (
            <div className="space-y-3">
              {items.map((item) => {
                const pct = clampPercentage(item.mastery_score)
                return (
                  <div
                    key={item.id}
                    className="rounded-xl border border-slate-800 bg-[#070B19] p-4 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between"
                  >
                    <div className="space-y-1.5 flex-1 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-md border border-blue-500/30 bg-blue-500/10 px-2 py-0.5 text-[11px] font-medium text-blue-300">
                          P{item.priority}
                        </span>
                        <span className="rounded-md border border-purple-500/30 bg-purple-500/10 px-2 py-0.5 text-[11px] font-medium text-purple-200">
                          {formatLabel(item.category)}
                        </span>
                        <span
                          className={`rounded-md px-2 py-0.5 text-[11px] font-medium ${
                            item.status === 'completed'
                              ? 'bg-emerald-500/15 text-emerald-300'
                              : item.status === 'in_progress'
                                ? 'bg-cyan-500/15 text-cyan-300'
                                : 'bg-slate-800 text-slate-300'
                          }`}
                        >
                          {formatLabel(item.status)}
                        </span>
                        <h3 className="text-sm font-semibold text-white">{item.topic}</h3>
                      </div>

                      {item.notes && <p className="text-xs text-slate-400">{item.notes}</p>}

                      <div className="flex items-center gap-3 pt-1">
                        <div className="h-2 flex-1 max-w-xs overflow-hidden rounded-full bg-slate-800">
                          <div
                            className="h-full rounded-full bg-gradient-to-r from-blue-500 via-purple-500 to-cyan-400"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                        <span className="text-xs font-medium text-slate-300">{pct}% mastery</span>
                        <span className="text-[11px] text-slate-500 hidden sm:inline">
                          Updated {formatDateTime(item.updated_at)}
                        </span>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 shrink-0">
                      {item.status !== 'completed' && (
                        <button
                          type="button"
                          onClick={() => void handleQuickStatus(item, 'completed')}
                          className="inline-flex items-center gap-1 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1.5 text-xs font-medium text-emerald-300 hover:bg-emerald-500/20"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Complete
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => {
                          setEditingId(item.id)
                          setTopic(item.topic)
                          setCategory(item.category)
                          setPriority(item.priority)
                          setStatus(item.status)
                          setMasteryScore(item.mastery_score)
                          setNotes(item.notes ?? '')
                        }}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800/70 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:border-cyan-400"
                      >
                        <Edit2 className="h-3.5 w-3.5" />
                        Edit
                      </button>
                      <button
                        type="button"
                        onClick={() => setDeleteTarget(item)}
                        className="inline-flex items-center gap-1 rounded-lg border border-rose-500/30 bg-rose-500/10 px-2.5 py-1.5 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Delete
                      </button>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </section>

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Delete Roadmap Milestone"
        description={
          deleteTarget
            ? `Delete "${deleteTarget.topic}" from ${activeStudent.name}'s learning roadmap?`
            : ''
        }
        busy={deleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  )
}
