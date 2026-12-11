import { useEffect, useState, type FormEvent } from 'react'
import { Edit3, Plus, Trash2, UserCheck, UserPlus } from 'lucide-react'
import { ApiError } from '../api/client'
import { createStudent, deleteStudent, updateStudent } from '../api/students'
import type { LearningLevel, Student, TeachingStyle } from '../api/types'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { EmptyState } from '../components/EmptyState'
import { FeedbackBanner } from '../components/FeedbackBanner'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import { formatDateTime, formatLabel } from '../utils/format'

interface ProfilePageProps {
  students: Student[]
  studentsLoading: boolean
  activeStudent: Student | null
  onSelectStudent: (studentId: number) => void
  onStudentCreated: (student: Student) => void
  onStudentUpdated: (student: Student) => void
  onStudentDeleted: (studentId: number) => void
}

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export function ProfilePage({
  students,
  studentsLoading,
  activeStudent,
  onSelectStudent,
  onStudentCreated,
  onStudentUpdated,
  onStudentDeleted,
}: ProfilePageProps) {
  const [banner, setBanner] = useState<{ type: 'success' | 'error'; message: string } | null>(
    null,
  )

  // Registration state
  const [regName, setRegName] = useState('')
  const [regEmail, setRegEmail] = useState('')
  const [regRole, setRegRole] = useState('')
  const [regCompanies, setRegCompanies] = useState('')
  const [regGoal, setRegGoal] = useState('')
  const [regLevel, setRegLevel] = useState<LearningLevel>('beginner')
  const [regStyle, setRegStyle] = useState<TeachingStyle>('balanced')
  const [creating, setCreating] = useState(false)

  // Edit active student state
  const [editName, setEditName] = useState('')
  const [editEmail, setEditEmail] = useState('')
  const [editRole, setEditRole] = useState('')
  const [editCompanies, setEditCompanies] = useState('')
  const [editGoal, setEditGoal] = useState('')
  const [editLevel, setEditLevel] = useState<LearningLevel>('beginner')
  const [editStyle, setEditStyle] = useState<TeachingStyle>('balanced')
  const [saving, setSaving] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [deleting, setDeleting] = useState(false)

  useEffect(() => {
    if (!activeStudent) {
      return
    }
    setEditName(activeStudent.name)
    setEditEmail(activeStudent.email)
    setEditRole(activeStudent.target_role ?? '')
    setEditCompanies((activeStudent.target_companies ?? []).join(', '))
    setEditGoal(activeStudent.learning_goal ?? '')
    setEditLevel(activeStudent.current_level)
    setEditStyle(activeStudent.preferred_style)
  }, [activeStudent])

  const parseCompanies = (raw: string): string[] | null => {
    const items = raw
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)
    return items.length > 0 ? items : null
  }

  const handleRegister = async (event: FormEvent) => {
    event.preventDefault()
    setBanner(null)

    const trimmedName = regName.trim()
    const trimmedEmail = regEmail.trim().toLowerCase()
    if (!trimmedName) {
      setBanner({ type: 'error', message: 'Student name is required.' })
      return
    }
    if (!EMAIL_PATTERN.test(trimmedEmail)) {
      setBanner({ type: 'error', message: 'Please enter a valid email address.' })
      return
    }

    setCreating(true)
    try {
      const created = await createStudent({
        name: trimmedName,
        email: trimmedEmail,
        target_role: regRole.trim() || null,
        target_companies: parseCompanies(regCompanies),
        learning_goal: regGoal.trim() || null,
        current_level: regLevel,
        preferred_style: regStyle,
      })
      onStudentCreated(created)
      setRegName('')
      setRegEmail('')
      setRegRole('')
      setRegCompanies('')
      setRegGoal('')
      setBanner({
        type: 'success',
        message: `Registered ${created.name} (#${created.id}) and set as active profile.`,
      })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to register student.',
      })
    } finally {
      setCreating(false)
    }
  }

  const handleUpdate = async (event: FormEvent) => {
    event.preventDefault()
    if (!activeStudent) {
      return
    }
    setBanner(null)

    const trimmedName = editName.trim()
    const trimmedEmail = editEmail.trim().toLowerCase()
    if (!trimmedName) {
      setBanner({ type: 'error', message: 'Student name cannot be empty.' })
      return
    }
    if (!EMAIL_PATTERN.test(trimmedEmail)) {
      setBanner({ type: 'error', message: 'Please enter a valid email address.' })
      return
    }

    setSaving(true)
    try {
      const updated = await updateStudent(activeStudent.id, {
        name: trimmedName,
        email: trimmedEmail,
        target_role: editRole.trim() || null,
        target_companies: parseCompanies(editCompanies),
        learning_goal: editGoal.trim() || null,
        current_level: editLevel,
        preferred_style: editStyle,
      })
      onStudentUpdated(updated)
      setBanner({ type: 'success', message: `Updated profile for ${updated.name}.` })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to update student profile.',
      })
    } finally {
      setSaving(false)
    }
  }

  const handleConfirmDelete = async () => {
    if (!activeStudent) {
      return
    }
    setDeleting(true)
    setBanner(null)
    try {
      const deletedId = activeStudent.id
      const deletedName = activeStudent.name
      await deleteStudent(deletedId)
      onStudentDeleted(deletedId)
      setDeleteOpen(false)
      setBanner({
        type: 'success',
        message: `Deleted student profile ${deletedName} (#${deletedId}) from MySQL.`,
      })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to delete student profile.',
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

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Student Registration */}
        <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
          <div className="flex items-center gap-2.5 border-b border-slate-800/80 pb-4">
            <UserPlus className="h-5 w-5 text-cyan-400" />
            <div>
              <h2 className="text-base font-semibold text-white">Register New Student</h2>
              <p className="text-xs text-slate-400">
                Create a persistent student record in MySQL via POST /api/students
              </p>
            </div>
          </div>

          <form onSubmit={(e) => void handleRegister(e)} className="mt-5 space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="reg-name" className="block text-xs font-medium text-slate-300">
                  Full Name *
                </label>
                <input
                  id="reg-name"
                  type="text"
                  required
                  value={regName}
                  onChange={(e) => setRegName(e.target.value)}
                  placeholder="e.g. Priya Sharma"
                  className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="reg-email" className="block text-xs font-medium text-slate-300">
                  Email Address *
                </label>
                <input
                  id="reg-email"
                  type="email"
                  required
                  value={regEmail}
                  onChange={(e) => setRegEmail(e.target.value)}
                  placeholder="priya@college.edu"
                  className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="reg-role" className="block text-xs font-medium text-slate-300">
                  Target Role
                </label>
                <input
                  id="reg-role"
                  type="text"
                  value={regRole}
                  onChange={(e) => setRegRole(e.target.value)}
                  placeholder="Software Engineer"
                  className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="reg-companies" className="block text-xs font-medium text-slate-300">
                  Target Companies (comma-separated)
                </label>
                <input
                  id="reg-companies"
                  type="text"
                  value={regCompanies}
                  onChange={(e) => setRegCompanies(e.target.value)}
                  placeholder="Zoho, TCS, Amazon"
                  className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="reg-level" className="block text-xs font-medium text-slate-300">
                  Current Level
                </label>
                <select
                  id="reg-level"
                  value={regLevel}
                  onChange={(e) => setRegLevel(e.target.value as LearningLevel)}
                  className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
                >
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                </select>
              </div>
              <div>
                <label htmlFor="reg-style" className="block text-xs font-medium text-slate-300">
                  Preferred Teaching Style
                </label>
                <select
                  id="reg-style"
                  value={regStyle}
                  onChange={(e) => setRegStyle(e.target.value as TeachingStyle)}
                  className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
                >
                  <option value="balanced">Balanced</option>
                  <option value="step_by_step">Step by Step</option>
                  <option value="example_driven">Example Driven</option>
                  <option value="concise">Concise</option>
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="reg-goal" className="block text-xs font-medium text-slate-300">
                Learning Goal
              </label>
              <textarea
                id="reg-goal"
                rows={2}
                value={regGoal}
                onChange={(e) => setRegGoal(e.target.value)}
                placeholder="Master DSA and aptitude for campus placements"
                className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={creating}
              className="inline-flex items-center gap-2 rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-4 py-2.5 text-sm font-medium text-cyan-200 transition hover:bg-cyan-500/25 disabled:opacity-50"
            >
              <Plus className="h-4 w-4" />
              {creating ? 'Registering...' : 'Register Student'}
            </button>
          </form>
        </section>

        {/* Active Profile Editor */}
        <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
          <div className="flex items-center justify-between border-b border-slate-800/80 pb-4">
            <div className="flex items-center gap-2.5">
              <Edit3 className="h-5 w-5 text-purple-400" />
              <div>
                <h2 className="text-base font-semibold text-white">Active Student Profile</h2>
                <p className="text-xs text-slate-400">
                  {activeStudent
                    ? `Student #${activeStudent.id} · Updated ${formatDateTime(activeStudent.updated_at)}`
                    : 'Select a registered student to view or edit'}
                </p>
              </div>
            </div>
            {activeStudent && (
              <button
                type="button"
                onClick={() => setDeleteOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-300 transition hover:bg-rose-500/20"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Delete
              </button>
            )}
          </div>

          {!activeStudent ? (
            <div className="mt-6">
              <EmptyState
                icon={UserCheck}
                title="No Student Profile Selected"
                description="Register a new student on the left or choose an existing student below to manage their profile."
              />
            </div>
          ) : (
            <form onSubmit={(e) => void handleUpdate(e)} className="mt-5 space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="edit-name" className="block text-xs font-medium text-slate-300">
                    Full Name *
                  </label>
                  <input
                    id="edit-name"
                    type="text"
                    required
                    value={editName}
                    onChange={(e) => setEditName(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
                  />
                </div>
                <div>
                  <label htmlFor="edit-email" className="block text-xs font-medium text-slate-300">
                    Email Address *
                  </label>
                  <input
                    id="edit-email"
                    type="email"
                    required
                    value={editEmail}
                    onChange={(e) => setEditEmail(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="edit-role" className="block text-xs font-medium text-slate-300">
                    Target Role
                  </label>
                  <input
                    id="edit-role"
                    type="text"
                    value={editRole}
                    onChange={(e) => setEditRole(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
                  />
                </div>
                <div>
                  <label
                    htmlFor="edit-companies"
                    className="block text-xs font-medium text-slate-300"
                  >
                    Target Companies
                  </label>
                  <input
                    id="edit-companies"
                    type="text"
                    value={editCompanies}
                    onChange={(e) => setEditCompanies(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="edit-level" className="block text-xs font-medium text-slate-300">
                    Current Level
                  </label>
                  <select
                    id="edit-level"
                    value={editLevel}
                    onChange={(e) => setEditLevel(e.target.value as LearningLevel)}
                    className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
                  >
                    <option value="beginner">Beginner</option>
                    <option value="intermediate">Intermediate</option>
                    <option value="advanced">Advanced</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="edit-style" className="block text-xs font-medium text-slate-300">
                    Preferred Style
                  </label>
                  <select
                    id="edit-style"
                    value={editStyle}
                    onChange={(e) => setEditStyle(e.target.value as TeachingStyle)}
                    className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
                  >
                    <option value="balanced">Balanced</option>
                    <option value="step_by_step">Step by Step</option>
                    <option value="example_driven">Example Driven</option>
                    <option value="concise">Concise</option>
                  </select>
                </div>
              </div>

              <div>
                <label htmlFor="edit-goal" className="block text-xs font-medium text-slate-300">
                  Learning Goal
                </label>
                <textarea
                  id="edit-goal"
                  rows={2}
                  value={editGoal}
                  onChange={(e) => setEditGoal(e.target.value)}
                  className="mt-1.5 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-sm text-white focus:border-cyan-400 focus:outline-none"
                />
              </div>

              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-2 rounded-xl border border-blue-500/40 bg-blue-600/20 px-4 py-2.5 text-sm font-medium text-blue-200 transition hover:bg-blue-600/30 disabled:opacity-50"
              >
                {saving ? 'Saving Changes...' : 'Save Profile Updates'}
              </button>
            </form>
          )}
        </section>
      </div>

      {/* Registered Students Directory */}
      <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6">
        <h2 className="text-base font-semibold text-white">Registered Student Profiles</h2>
        <p className="mt-1 text-xs text-slate-400">
          Loaded from MySQL via GET /api/students ({students.length} total)
        </p>

        <div className="mt-4">
          {studentsLoading ? (
            <LoadingSkeleton rows={3} />
          ) : students.length === 0 ? (
            <EmptyState
              icon={UserPlus}
              title="No Students Registered Yet"
              description="Use the registration form above to create the first student profile in skillpilot_db."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-800 text-xs uppercase tracking-wider text-slate-400">
                    <th className="py-3 pr-4">ID</th>
                    <th className="py-3 pr-4">Name</th>
                    <th className="py-3 pr-4">Email</th>
                    <th className="py-3 pr-4">Level</th>
                    <th className="py-3 pr-4">Target Role</th>
                    <th className="py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {students.map((student) => {
                    const isCurrent = activeStudent?.id === student.id
                    return (
                      <tr key={student.id} className="hover:bg-slate-800/25">
                        <td className="py-3 pr-4 font-mono text-xs text-slate-400">
                          #{student.id}
                        </td>
                        <td className="py-3 pr-4 font-medium text-white">{student.name}</td>
                        <td className="py-3 pr-4 text-slate-300">{student.email}</td>
                        <td className="py-3 pr-4">
                          <span className="rounded-full border border-purple-500/30 bg-purple-500/10 px-2.5 py-0.5 text-xs text-purple-200">
                            {formatLabel(student.current_level)}
                          </span>
                        </td>
                        <td className="py-3 pr-4 text-slate-300">{student.target_role ?? '—'}</td>
                        <td className="py-3 text-right">
                          <button
                            type="button"
                            onClick={() => onSelectStudent(student.id)}
                            disabled={isCurrent}
                            className={`rounded-lg px-3 py-1 text-xs font-medium transition ${
                              isCurrent
                                ? 'border border-cyan-500/30 bg-cyan-500/15 text-cyan-300'
                                : 'border border-slate-700 bg-slate-800/70 text-slate-200 hover:border-cyan-400'
                            }`}
                          >
                            {isCurrent ? 'Active' : 'Select'}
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

      <ConfirmDialog
        open={deleteOpen}
        title="Delete Student Profile"
        description={
          activeStudent
            ? `Are you sure you want to permanently delete ${activeStudent.name} (#${activeStudent.id}) and all associated roadmap items, sessions, attempts, memories, and feedback?`
            : ''
        }
        confirmLabel="Delete Student"
        busy={deleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteOpen(false)}
      />
    </div>
  )
}
