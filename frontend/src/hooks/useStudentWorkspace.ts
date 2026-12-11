import { useCallback, useEffect, useState } from 'react'
import { listQuestionAttempts } from '../api/attempts'
import { ApiError } from '../api/client'
import { listUserFeedback } from '../api/feedback'
import { listTopicMasteries } from '../api/mastery'
import { listAgentMemories } from '../api/memories'
import { listRoadmapItems } from '../api/roadmap'
import { listLearningSessions } from '../api/sessions'
import { getStudent, listStudents } from '../api/students'
import type {
  AgentMemory,
  LearningSession,
  QuestionAttempt,
  RoadmapItem,
  Student,
  TopicMastery,
  UserFeedback,
} from '../api/types'

export type NavSection =
  | 'dashboard'
  | 'assistant'
  | 'comparison'
  | 'profile'
  | 'roadmap'
  | 'mastery'
  | 'sessions'
  | 'attempts'
  | 'memory'
  | 'feedback'
  | 'settings'

const VALID_SECTIONS = new Set<NavSection>([
  'dashboard',
  'assistant',
  'comparison',
  'profile',
  'roadmap',
  'mastery',
  'sessions',
  'attempts',
  'memory',
  'feedback',
  'settings',
])

function readUrlState(): { studentId: number | null; section: NavSection } {
  if (typeof window === 'undefined') {
    return { studentId: null, section: 'dashboard' }
  }
  const params = new URLSearchParams(window.location.search)
  const rawId = params.get('studentId')
  const parsedId = rawId && /^\d+$/.test(rawId) ? Number(rawId) : null
  const rawTab = params.get('tab') as NavSection | null
  const section = rawTab && VALID_SECTIONS.has(rawTab) ? rawTab : 'dashboard'
  return { studentId: parsedId && parsedId > 0 ? parsedId : null, section }
}

function syncUrlState(studentId: number | null, section: NavSection): void {
  if (typeof window === 'undefined') {
    return
  }
  const params = new URLSearchParams(window.location.search)
  if (studentId !== null) {
    params.set('studentId', String(studentId))
  } else {
    params.delete('studentId')
  }
  if (section !== 'dashboard') {
    params.set('tab', section)
  } else {
    params.delete('tab')
  }
  const query = params.toString()
  const nextUrl = `${window.location.pathname}${query ? `?${query}` : ''}`
  window.history.replaceState(null, '', nextUrl)
}

export interface StudentWorkspaceState {
  activeSection: NavSection
  setActiveSection: (section: NavSection) => void
  students: Student[]
  studentsLoading: boolean
  activeStudentId: number | null
  activeStudent: Student | null
  selectStudent: (studentId: number | null) => void
  workspaceLoading: boolean
  workspaceError: string | null
  clearWorkspaceError: () => void
  roadmapItems: RoadmapItem[]
  setRoadmapItems: React.Dispatch<React.SetStateAction<RoadmapItem[]>>
  topicMasteries: TopicMastery[]
  setTopicMasteries: React.Dispatch<React.SetStateAction<TopicMastery[]>>
  sessions: LearningSession[]
  setSessions: React.Dispatch<React.SetStateAction<LearningSession[]>>
  attempts: QuestionAttempt[]
  setAttempts: React.Dispatch<React.SetStateAction<QuestionAttempt[]>>
  memories: AgentMemory[]
  setMemories: React.Dispatch<React.SetStateAction<AgentMemory[]>>
  feedbackEntries: UserFeedback[]
  setFeedbackEntries: React.Dispatch<React.SetStateAction<UserFeedback[]>>
  refreshStudents: () => Promise<Student[]>
  refreshWorkspaceData: (studentIdOverride?: number | null) => Promise<void>
  onStudentCreated: (student: Student) => void
  onStudentUpdated: (student: Student) => void
  onStudentDeleted: (studentId: number) => void
}

export function useStudentWorkspace(): StudentWorkspaceState {
  const initial = readUrlState()
  const [activeSection, setActiveSectionState] = useState<NavSection>(initial.section)
  const [students, setStudents] = useState<Student[]>([])
  const [studentsLoading, setStudentsLoading] = useState(true)
  const [activeStudentId, setActiveStudentId] = useState<number | null>(initial.studentId)
  const [activeStudent, setActiveStudent] = useState<Student | null>(null)
  const [workspaceLoading, setWorkspaceLoading] = useState(false)
  const [workspaceError, setWorkspaceError] = useState<string | null>(null)

  const [roadmapItems, setRoadmapItems] = useState<RoadmapItem[]>([])
  const [topicMasteries, setTopicMasteries] = useState<TopicMastery[]>([])
  const [sessions, setSessions] = useState<LearningSession[]>([])
  const [attempts, setAttempts] = useState<QuestionAttempt[]>([])
  const [memories, setMemories] = useState<AgentMemory[]>([])
  const [feedbackEntries, setFeedbackEntries] = useState<UserFeedback[]>([])

  const setActiveSection = useCallback(
    (section: NavSection) => {
      setActiveSectionState(section)
      syncUrlState(activeStudentId, section)
    },
    [activeStudentId],
  )

  const selectStudent = useCallback(
    (studentId: number | null) => {
      setActiveStudentId(studentId)
      setWorkspaceError(null)
      syncUrlState(studentId, activeSection)
    },
    [activeSection],
  )

  const clearStudentData = useCallback(() => {
    setActiveStudent(null)
    setRoadmapItems([])
    setTopicMasteries([])
    setSessions([])
    setAttempts([])
    setMemories([])
    setFeedbackEntries([])
  }, [])

  const refreshStudents = useCallback(async (signal?: AbortSignal): Promise<Student[]> => {
    setStudentsLoading(true)
    try {
      const list = await listStudents({ limit: 200 }, signal)
      setStudents(list)
      setWorkspaceError(null)
      return list
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        setWorkspaceError(err instanceof Error ? err.message : 'Failed to load students')
      }
      return []
    } finally {
      setStudentsLoading(false)
    }
  }, [])

  const refreshWorkspaceData = useCallback(
    async (studentIdOverride?: number | null, signal?: AbortSignal) => {
      const targetId = studentIdOverride !== undefined ? studentIdOverride : activeStudentId
      if (targetId === null) {
        clearStudentData()
        return
      }

      setWorkspaceLoading(true)
      setWorkspaceError(null)
      try {
        const student = await getStudent(targetId, signal)
        const [roadmap, masteries, sessionList, attemptList, memoryList, feedbackList] =
          await Promise.all([
            listRoadmapItems(targetId, undefined, signal),
            listTopicMasteries(targetId, undefined, signal),
            listLearningSessions(targetId, signal),
            listQuestionAttempts(targetId, undefined, signal),
            listAgentMemories(targetId, undefined, signal),
            listUserFeedback(targetId, undefined, signal),
          ])

        setActiveStudent(student)
        setRoadmapItems(roadmap)
        setTopicMasteries(masteries)
        setSessions(sessionList)
        setAttempts(attemptList)
        setMemories(memoryList)
        setFeedbackEntries(feedbackList)
      } catch (err) {
        if ((err as Error).name === 'AbortError') {
          return
        }
        clearStudentData()
        if (err instanceof ApiError) {
          setWorkspaceError(err.message)
        } else {
          setWorkspaceError(err instanceof Error ? err.message : 'Failed to load student data')
        }
      } finally {
        setWorkspaceLoading(false)
      }
    },
    [activeStudentId, clearStudentData],
  )

  useEffect(() => {
    const controller = new AbortController()
    void refreshStudents(controller.signal)
    return () => controller.abort()
  }, [refreshStudents])

  useEffect(() => {
    const controller = new AbortController()
    void refreshWorkspaceData(activeStudentId, controller.signal)
    return () => controller.abort()
  }, [activeStudentId, refreshWorkspaceData])

  const onStudentCreated = useCallback(
    (student: Student) => {
      setStudents((prev) => [...prev, student])
      setActiveStudentId(student.id)
      setActiveStudent(student)
      syncUrlState(student.id, activeSection)
    },
    [activeSection],
  )

  const onStudentUpdated = useCallback((student: Student) => {
    setStudents((prev) => prev.map((item) => (item.id === student.id ? student : item)))
    setActiveStudent((prev) => (prev?.id === student.id ? student : prev))
  }, [])

  const onStudentDeleted = useCallback(
    (studentId: number) => {
      setStudents((prev) => prev.filter((item) => item.id !== studentId))
      if (activeStudentId === studentId) {
        setActiveStudentId(null)
        clearStudentData()
        syncUrlState(null, activeSection)
      }
    },
    [activeSection, activeStudentId, clearStudentData],
  )

  return {
    activeSection,
    setActiveSection,
    students,
    studentsLoading,
    activeStudentId,
    activeStudent,
    selectStudent,
    workspaceLoading,
    workspaceError,
    clearWorkspaceError: () => setWorkspaceError(null),
    roadmapItems,
    setRoadmapItems,
    topicMasteries,
    setTopicMasteries,
    sessions,
    setSessions,
    attempts,
    setAttempts,
    memories,
    setMemories,
    feedbackEntries,
    setFeedbackEntries,
    refreshStudents,
    refreshWorkspaceData,
    onStudentCreated,
    onStudentUpdated,
    onStudentDeleted,
  }
}
