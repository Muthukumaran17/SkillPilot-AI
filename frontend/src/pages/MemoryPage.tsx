import { useState, type FormEvent } from 'react'
import { BrainCircuit, Edit2, Plus, Trash2 } from 'lucide-react'
import { ApiError } from '../api/client'
import {
  createAgentMemory,
  deleteAgentMemory,
  listAgentMemories,
  updateAgentMemory,
} from '../api/memories'
import type {
  AgentMemory,
  LearningSession,
  MemoryType,
  Student,
} from '../api/types'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { EmptyState } from '../components/EmptyState'
import { FeedbackBanner } from '../components/FeedbackBanner'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import type { NavSection } from '../hooks/useStudentWorkspace'
import { formatDateTime, formatLabel } from '../utils/format'

interface MemoryPageProps {
  activeStudent: Student | null
  loading: boolean
  memories: AgentMemory[]
  setMemories: React.Dispatch<React.SetStateAction<AgentMemory[]>>
  sessions: LearningSession[]
  onNavigate: (section: NavSection) => void
}

export function MemoryPage({
  activeStudent,
  loading,
  memories,
  setMemories,
  sessions,
  onNavigate,
}: MemoryPageProps) {
  const [banner, setBanner] = useState<{ type: 'success' | 'error'; message: string } | null>(
    null,
  )
  const [typeFilter, setTypeFilter] = useState<MemoryType | ''>('')
  const [filtering, setFiltering] = useState(false)

  const [editingId, setEditingId] = useState<number | null>(null)
  const [memoryType, setMemoryType] = useState<MemoryType>('weakness')
  const [topic, setTopic] = useState('')
  const [sessionId, setSessionId] = useState('')
  const [confidence, setConfidence] = useState(0.85)
  const [content, setContent] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const [deleteTarget, setDeleteTarget] = useState<AgentMemory | null>(null)
  const [deleting, setDeleting] = useState(false)

  if (loading) {
    return <LoadingSkeleton rows={4} />
  }

  if (!activeStudent) {
    return (
      <EmptyState
        icon={BrainCircuit}
        title="No Student Profile Selected"
        description="Select or register a student profile to inspect and manage persisted agent memories."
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
    setMemoryType('weakness')
    setTopic('')
    setSessionId('')
    setConfidence(0.85)
    setContent('')
  }

  const handleFilterChange = async (nextType: MemoryType | '') => {
    setTypeFilter(nextType)
    setFiltering(true)
    setBanner(null)
    try {
      const filtered = await listAgentMemories(activeStudent.id, {
        memory_type: nextType || undefined,
      })
      setMemories(filtered)
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to filter memories.',
      })
    } finally {
      setFiltering(false)
    }
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setBanner(null)
    const trimmedContent = content.trim()
    if (!trimmedContent) {
      setBanner({ type: 'error', message: 'Memory content is required.' })
      return
    }
    if (confidence < 0 || confidence > 1) {
      setBanner({ type: 'error', message: 'Confidence must be between 0.0 and 1.0.' })
      return
    }

    setSubmitting(true)
    try {
      if (editingId !== null) {
        const updated = await updateAgentMemory(activeStudent.id, editingId, {
          memory_type: memoryType,
          topic: topic.trim() || null,
          session_id: sessionId ? Number(sessionId) : null,
          confidence,
          content: trimmedContent,
        })
        setMemories((prev) => prev.map((item) => (item.id === updated.id ? updated : item)))
        setBanner({ type: 'success', message: `Updated memory #${updated.id}.` })
      } else {
        const created = await createAgentMemory(activeStudent.id, {
          memory_type: memoryType,
          topic: topic.trim() || null,
          session_id: sessionId ? Number(sessionId) : null,
          confidence,
          content: trimmedContent,
        })
        setMemories((prev) => [created, ...prev])
        setBanner({
          type: 'success',
          message: `Persisted new ${formatLabel(created.memory_type)} memory in MySQL.`,
        })
      }
      resetForm()
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to save memory.',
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
      await deleteAgentMemory(activeStudent.id, deleteTarget.id)
      setMemories((prev) => prev.filter((item) => item.id !== deleteTarget.id))
      if (editingId === deleteTarget.id) {
        resetForm()
      }
      setDeleteTarget(null)
      setBanner({ type: 'success', message: 'Deleted memory record.' })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to delete memory.',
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

      {/* Create / Edit Memory Form */}
      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <div className="flex items-center justify-between border-b border-slate-800/80 pb-4">
          <h2 className="text-base font-semibold text-white">
            {editingId !== null ? `Edit Memory #${editingId}` : 'Store Agent Memory'}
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
          <div>
            <label htmlFor="mem-type" className="block text-xs font-medium text-slate-300">
              Memory Type
            </label>
            <select
              id="mem-type"
              value={memoryType}
              onChange={(e) => setMemoryType(e.target.value as MemoryType)}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="weakness">Weakness</option>
              <option value="strength">Strength</option>
              <option value="preference">Preference</option>
              <option value="milestone">Milestone</option>
              <option value="adaptation_rule">Adaptation Rule</option>
            </select>
          </div>

          <div>
            <label htmlFor="mem-topic" className="block text-xs font-medium text-slate-300">
              Associated Topic
            </label>
            <input
              id="mem-topic"
              type="text"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g. Dynamic Programming"
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="mem-session" className="block text-xs font-medium text-slate-300">
              Session Association
            </label>
            <select
              id="mem-session"
              value={sessionId}
              onChange={(e) => setSessionId(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            >
              <option value="">Cross-session (general)</option>
              {sessions.map((sess) => (
                <option key={sess.id} value={sess.id}>
                  Session #{sess.session_number} ({sess.focus_topic ?? 'General'})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="mem-confidence" className="block text-xs font-medium text-slate-300">
              Confidence (0.0 - 1.0)
            </label>
            <input
              id="mem-confidence"
              type="number"
              min={0}
              max={1}
              step={0.05}
              value={confidence}
              onChange={(e) => setConfidence(Number(e.target.value))}
              className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div className="sm:col-span-2 lg:col-span-4">
            <label htmlFor="mem-content" className="block text-xs font-medium text-slate-300">
              Memory Content *
            </label>
            <textarea
              id="mem-content"
              rows={2}
              required
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="Observed pattern, preference, or adaptation insight"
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
                  ? 'Update Memory'
                  : 'Save Memory'}
            </button>
          </div>
        </form>
      </section>

      {/* Memory List */}
      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="text-base font-semibold text-white">
            Persisted Agent Memories ({memories.length})
          </h2>
          <select
            aria-label="Filter memories by type"
            value={typeFilter}
            onChange={(e) => void handleFilterChange(e.target.value as MemoryType | '')}
            className="rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-1.5 text-xs text-white focus:border-cyan-400 focus:outline-none"
          >
            <option value="">All Memory Types</option>
            <option value="weakness">Weakness</option>
            <option value="strength">Strength</option>
            <option value="preference">Preference</option>
            <option value="milestone">Milestone</option>
            <option value="adaptation_rule">Adaptation Rule</option>
          </select>
        </div>

        <div className="mt-4">
          {filtering ? (
            <LoadingSkeleton rows={3} />
          ) : memories.length === 0 ? (
            <EmptyState
              icon={BrainCircuit}
              title="No Agent Memories Stored"
              description="Create a memory record above to track strengths, weaknesses, and adaptation rules across sessions."
            />
          ) : (
            <div className="space-y-3">
              {memories.map((memory) => (
                <div
                  key={memory.id}
                  className="rounded-xl border border-slate-800 bg-[#070B19] p-4 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"
                >
                  <div className="space-y-1.5 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          memory.memory_type === 'weakness'
                            ? 'bg-rose-500/15 text-rose-300'
                            : memory.memory_type === 'strength'
                              ? 'bg-cyan-500/15 text-cyan-300'
                              : memory.memory_type === 'adaptation_rule'
                                ? 'bg-purple-500/15 text-purple-200'
                                : 'bg-blue-500/15 text-blue-200'
                        }`}
                      >
                        {formatLabel(memory.memory_type)}
                      </span>
                      {memory.topic && (
                        <span className="text-sm font-semibold text-white">{memory.topic}</span>
                      )}
                      <span className="text-xs text-cyan-300">
                        Confidence: {Math.round(memory.confidence * 100)}%
                      </span>
                      {memory.session_id && (
                        <span className="text-xs text-slate-400">
                          Session ID #{memory.session_id}
                        </span>
                      )}
                    </div>
                    <p className="text-sm text-slate-200">{memory.content}</p>
                    <p className="text-[11px] text-slate-500">
                      Stored {formatDateTime(memory.created_at)}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => {
                        setEditingId(memory.id)
                        setMemoryType(memory.memory_type)
                        setTopic(memory.topic ?? '')
                        setSessionId(memory.session_id ? String(memory.session_id) : '')
                        setConfidence(memory.confidence)
                        setContent(memory.content)
                      }}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800/70 px-2.5 py-1.5 text-xs text-slate-200 hover:border-cyan-400"
                    >
                      <Edit2 className="h-3 w-3" />
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeleteTarget(memory)}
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
        title="Delete Agent Memory"
        description="Permanently delete this persisted memory record from MySQL?"
        busy={deleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  )
}
