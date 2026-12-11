import { useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import {
  Activity,
  ArrowRight,
  Bot,
  BrainCircuit,
  CheckCircle2,
  Compass,
  Lightbulb,
  Loader2,
  PlusCircle,
  Send,
  Sparkles,
  Wrench,
  XCircle,
} from 'lucide-react'
import {
  agentAdapt,
  agentAssess,
  agentChat,
  agentLearn,
  agentPlan,
  getAgentExecutionLogs,
  getAgentHistory,
} from '../api/agent'
import { ApiError } from '../api/client'
import { createUserFeedback } from '../api/feedback'
import { createLearningSession, updateLearningSession } from '../api/sessions'
import type {
  AgentExecutionLogRead,
  AgentMemory,
  AgentOrchestrationResponse,
  AssessPayload,
  DifficultyLevel,
  GeneratedQuestionPublic,
  LearningSession,
  PaceFeedback,
  RoadmapItem,
  Student,
  StylePreference,
  SubjectArea,
  TopicMastery,
} from '../api/types'
import { EmptyState } from '../components/EmptyState'
import { FeedbackBanner } from '../components/FeedbackBanner'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import type { NavSection } from '../hooks/useStudentWorkspace'
import { formatDateTime, formatLabel } from '../utils/format'

interface AssistantPageProps {
  activeStudent: Student | null
  loading: boolean
  roadmapItems: RoadmapItem[]
  topicMasteries: TopicMastery[]
  sessions: LearningSession[]
  memories: AgentMemory[]
  onRefreshWorkspace: () => Promise<void>
  onNavigate: (section: NavSection) => void
}

interface ChatTurn {
  id: string
  role: 'student' | 'agent'
  text: string
  timestamp: string
  response?: AgentOrchestrationResponse
}

const NEXT_QUESTION_PATTERN =
  /^(next|next question|another|another question|one more|one more question|more questions|give me another|give me another one|continue|ask me the next question|skip)[\s.!?]*$/i

const ANSWER_CHAT_PATTERN =
  /\b(my answer|answer is|check my answer|submit answer|grade)\b/i

function mapLevelToDifficulty(level: Student['current_level']): DifficultyLevel {
  if (level === 'beginner') return 'easy'
  if (level === 'advanced') return 'hard'
  return 'medium'
}

export function AssistantPage({
  activeStudent,
  loading,
  roadmapItems,
  topicMasteries,
  sessions,
  memories,
  onRefreshWorkspace,
  onNavigate,
}: AssistantPageProps) {
  const [banner, setBanner] = useState<{ type: 'success' | 'error'; message: string } | null>(
    null,
  )
  const [turns, setTurns] = useState<ChatTurn[]>([])
  const [latestResponse, setLatestResponse] = useState<AgentOrchestrationResponse | null>(null)
  const [executionLogs, setExecutionLogs] = useState<AgentExecutionLogRead[]>([])
  const [busy, setBusy] = useState(false)
  const [lastFailedChat, setLastFailedChat] = useState<string | null>(null)
  const messagesEndRef = useRef<HTMLDivElement | null>(null)

  // Conversational & workflow controls
  const [message, setMessage] = useState('')
  const [subjectArea, setSubjectArea] = useState<SubjectArea>('quantitative_aptitude')
  const [topicInput, setTopicInput] = useState('')
  const [difficultyInput, setDifficultyInput] = useState<DifficultyLevel | ''>('')
  const [studyHours, setStudyHours] = useState(2.0)
  const [timelineDays, setTimelineDays] = useState(30)

  // Active question & queue state
  const [activeQuestion, setActiveQuestion] = useState<GeneratedQuestionPublic | null>(null)
  const [questionQueue, setQuestionQueue] = useState<GeneratedQuestionPublic[]>([])
  const [seenQuestionIds, setSeenQuestionIds] = useState<number[]>([])
  const [latestAssess, setLatestAssess] = useState<AssessPayload | null>(null)
  const [lastPracticeTopic, setLastPracticeTopic] = useState<string | null>(null)
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null)
  const [studentAnswer, setStudentAnswer] = useState('')
  const [revealedHints, setRevealedHints] = useState(0)
  const questionShownAtRef = useRef<number>(Date.now())

  useEffect(() => {
    questionShownAtRef.current = Date.now()
  }, [activeQuestion?.question_id])

  // Inline quick feedback
  const [quickRating, setQuickRating] = useState(5)
  const [quickComment, setQuickComment] = useState('')
  const [sendingFeedback, setSendingFeedback] = useState(false)

  const loadExecutionLogs = useCallback(async (studentId: number, signal?: AbortSignal) => {
    try {
      const logs = await getAgentExecutionLogs(studentId, 15, signal)
      setExecutionLogs(logs)
    } catch {
      // Non-blocking diagnostic history
    }
  }, [])

  const activeStudentId = activeStudent?.id ?? null

  useEffect(() => {
    setTurns([])
    setLatestResponse(null)
    setActiveQuestion(null)
    setQuestionQueue([])
    setSeenQuestionIds([])
    setLatestAssess(null)
    setLastPracticeTopic(null)
    setActiveSessionId(null)
    setStudentAnswer('')
    setRevealedHints(0)
    setLastFailedChat(null)
    if (activeStudentId === null) {
      setExecutionLogs([])
      return
    }
    const controller = new AbortController()
    let cancelled = false

    const hydratePersistedWorkspace = async () => {
      try {
        const history = await getAgentHistory(activeStudentId, controller.signal)
        if (cancelled) return
        if (history && !Array.isArray(history)) {
          if (history.active_session?.id) {
            setActiveSessionId(history.active_session.id)
          } else if (Array.isArray(history.sessions) && history.sessions.length > 0) {
            const openSess = [...history.sessions].reverse().find((s) => !s.ended_at)
            if (openSess) {
              setActiveSessionId(openSess.id)
            }
          }

          if (Array.isArray(history.pending_questions) && history.pending_questions.length > 0) {
            setActiveQuestion(history.pending_questions[0])
            setQuestionQueue(history.pending_questions.slice(1))
            setSeenQuestionIds(history.pending_questions.map((q) => q.question_id))
            setLastPracticeTopic(history.pending_questions[0].topic)
          }

          if (Array.isArray(history.recent_executions) && history.recent_executions.length > 0) {
            setExecutionLogs(history.recent_executions.slice(0, 15))
            const restoredTurns: ChatTurn[] = []
            for (const log of [...history.recent_executions].slice(0, 6).reverse()) {
              restoredTurns.push({
                id: `restored-u-${log.id}`,
                role: 'student',
                text: log.request_summary,
                timestamp: log.created_at,
              })
              restoredTurns.push({
                id: `restored-a-${log.id}`,
                role: 'agent',
                text: log.response_summary,
                timestamp: log.created_at,
              })
            }
            setTurns((prev) => (prev.length === 0 ? restoredTurns : prev))
          }
          return
        }
      } catch {
        // Fallback to execution logs endpoint below
      }
      if (!cancelled) {
        await loadExecutionLogs(activeStudentId, controller.signal)
      }
    }

    void hydratePersistedWorkspace()
    return () => {
      cancelled = true
      controller.abort()
    }
  }, [activeStudentId, loadExecutionLogs])

  useEffect(() => {
    if (turns.length > 0 || busy) {
      messagesEndRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' })
    }
  }, [turns.length, busy])

  if (loading && !activeStudent) {
    return <LoadingSkeleton cards={2} rows={4} />
  }

  if (!activeStudent) {
    return (
      <EmptyState
        icon={Bot}
        title="No Student Profile Selected"
        description="Register or select a student profile to interact with SkillPilot's multi-agent learning companion."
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

  const weakTopics = topicMasteries.filter((m) => m.classification === 'weak')
  const strongTopics = topicMasteries.filter((m) => m.classification === 'strong')

  const appendStudentTurn = (studentPrompt: string) => {
    const now = new Date().toISOString()
    setTurns((prev) => [
      ...prev,
      { id: `u-${Date.now()}-${prev.length}`, role: 'student', text: studentPrompt, timestamp: now },
    ])
  }

  const recordAgentTurn = async (
    studentPrompt: string,
    response: AgentOrchestrationResponse,
    options: { studentAlreadyAppended?: boolean } = {},
  ) => {
    setLatestResponse(response)
    if (response.session_id) {
      setActiveSessionId(response.session_id)
    }

    if (response.selected_agent === 'LearningAgent' && (!response.learn || response.learn.questions.length === 0)) {
      setActiveQuestion(null)
      setQuestionQueue([])
      setBanner({
        type: 'error',
        message:
          response.learn?.bank_limitation_note ??
          response.response_message ??
          'No matching unseen question is available for the requested topic.',
      })
    }

    if (response.learn && response.learn.questions.length > 0) {
      const uniqueQuestions = response.learn.questions.filter(
        (q, index, arr) =>
          arr.findIndex((item) => item.question_id === q.question_id) === index &&
          !seenQuestionIds.includes(q.question_id),
      )
      const chosenList =
        uniqueQuestions.length > 0 ? uniqueQuestions : response.learn.questions
      setActiveQuestion(chosenList[0])
      setQuestionQueue(chosenList.slice(1))
      setSeenQuestionIds((prev) =>
        Array.from(new Set([...prev, ...chosenList.map((q) => q.question_id)])),
      )
      setLatestAssess(null)
      setLastPracticeTopic(response.learn.topic)
      setSubjectArea(chosenList[0].subject_area as SubjectArea)
      setStudentAnswer('')
      setRevealedHints(0)
    }

    if (response.assess) {
      setActiveQuestion(null)
      setLatestAssess(response.assess)
      setLastPracticeTopic(response.assess.topic)
      setStudentAnswer('')
    } else if (
      response.selected_agent === 'AssessmentAgent' &&
      response.response_message.includes('Solution Breakdown')
    ) {
      setActiveQuestion(null)
    }

    const now = new Date().toISOString()
    setTurns((prev) => {
      const base = options.studentAlreadyAppended
        ? prev
        : [
            ...prev,
            {
              id: `u-${Date.now()}-${prev.length}`,
              role: 'student' as const,
              text: studentPrompt,
              timestamp: now,
            },
          ]
      return [
        ...base,
        {
          id: `a-${Date.now()}-${base.length + 1}`,
          role: 'agent' as const,
          text: response.response_message,
          timestamp: now,
          response,
        },
      ]
    })

    await Promise.all([onRefreshWorkspace(), loadExecutionLogs(activeStudent.id)])
  }

  const handleStartNewSession = async () => {
    if (busy) return
    setBanner(null)
    setBusy(true)
    try {
      const currentOpen = sessions.find(
        (s) => (activeSessionId !== null && s.id === activeSessionId && !s.ended_at) || !s.ended_at,
      )
      if (currentOpen) {
        await updateLearningSession(activeStudent.id, currentOpen.id, {
          ended_at: new Date().toISOString(),
        })
      }
      const nextDifficulty = difficultyInput || mapLevelToDifficulty(activeStudent.current_level)
      const created = await createLearningSession(activeStudent.id, {
        focus_topic: topicInput.trim() || lastPracticeTopic || 'Time and Work',
        difficulty_level: nextDifficulty,
        teaching_strategy: activeStudent.preferred_style,
        summary: `Session started from AI Assistant (${formatLabel(activeStudent.preferred_style)} strategy)`,
      })
      setActiveSessionId(created.id)
      setActiveQuestion(null)
      setQuestionQueue([])
      setLatestAssess(null)
      setStudentAnswer('')
      setRevealedHints(0)
      await onRefreshWorkspace()
      setBanner({
        type: 'success',
        message: `Started Session #${created.session_number} (${formatLabel(created.difficulty_level)} · ${formatLabel(created.teaching_strategy)}).`,
      })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to start new learning session.',
      })
    } finally {
      setBusy(false)
    }
  }

  const handleNextQuestion = async (promptText = 'Next question') => {
    if (busy) return
    setBanner(null)

    // Pop from active queue first if multiple questions were already generated
    if (questionQueue.length > 0) {
      const [nextQ, ...remaining] = questionQueue
      setQuestionQueue(remaining)
      setActiveQuestion(nextQ)
      setLatestAssess(null)
      setStudentAnswer('')
      setRevealedHints(0)
      setSeenQuestionIds((prev) =>
        prev.includes(nextQ.question_id) ? prev : [...prev, nextQ.question_id],
      )

      const syntheticTurnResponse: AgentOrchestrationResponse = {
        student_id: activeStudent.id,
        session_id: nextQ.session_id ?? activeSessionId,
        request_type: 'learn',
        selected_agent: 'LearningAgent',
        response_message: `Next queued practice question on ${nextQ.topic} (${nextQ.difficulty}).`,
        recommended_next_actions: ['Submit your answer to evaluate understanding'],
        plan: null,
        assess: null,
        adapt: null,
        learn: {
          topic: nextQ.topic,
          explanation: `Practicing ${nextQ.topic} (${nextQ.difficulty} level) — ${remaining.length} more queued.`,
          complexity_level: nextQ.difficulty,
          teaching_style: activeStudent.preferred_style,
          questions: [nextQ],
          session: null,
        },
        agent_activity: latestResponse?.agent_activity ?? {
          selected_agent: 'LearningAgent',
          request_type: 'learn',
          retrieved_context_summary: `Student=${activeStudent.name}; active queue`,
          tools_executed: [
            {
              tool_name: 'generate_questions',
              status: 'success',
              summary: `Loaded queued question #${nextQ.question_id}`,
            },
          ],
          decision: `Presented next queued question #${nextQ.question_id} on ${nextQ.topic}`,
          rationale: 'Served unseen question from current session batch without duplication.',
          provider_used: 'fallback',
          used_fallback: true,
          execution_time_ms: 0,
        },
      }

      setLatestResponse(syntheticTurnResponse)
      const now = new Date().toISOString()
      setTurns((prev) => [
        ...prev,
        { id: `u-${Date.now()}-${prev.length}`, role: 'student', text: promptText, timestamp: now },
        {
          id: `a-${Date.now()}-${prev.length + 1}`,
          role: 'agent',
          text: syntheticTurnResponse.response_message,
          timestamp: now,
          response: syntheticTurnResponse,
        },
      ])
      return
    }

    // Otherwise call backend LearningAgent to generate a brand-new unseen question
    appendStudentTurn(promptText)
    setBusy(true)
    try {
      const chosenTopic = topicInput.trim() || lastPracticeTopic || undefined
      const response = await agentLearn({
        student_id: activeStudent.id,
        topic: chosenTopic,
        subject_area: subjectArea,
        difficulty: difficultyInput || undefined,
        question_count: 1,
        session_id: activeSessionId,
      })
      await recordAgentTurn(promptText, response, { studentAlreadyAppended: true })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to load next question.',
      })
    } finally {
      setBusy(false)
    }
  }

  const submitChatText = async (rawText: string, options: { skipAppend?: boolean } = {}) => {
    const trimmed = rawText.trim()
    if (!trimmed || busy) {
      return
    }

    if (NEXT_QUESTION_PATTERN.test(trimmed)) {
      setMessage('')
      setLastFailedChat(null)
      await handleNextQuestion(trimmed)
      return
    }

    const historySnapshot = turns.slice(-10).map((turn) => ({
      role: (turn.role === 'student' ? 'user' : 'assistant') as 'user' | 'assistant',
      content: turn.text,
    }))

    setBanner(null)
    setLastFailedChat(null)
    setMessage('')
    if (!options.skipAppend) {
      appendStudentTurn(trimmed)
    }
    setBusy(true)
    try {
      const attachedQuestionId =
        activeQuestion && ANSWER_CHAT_PATTERN.test(trimmed) ? activeQuestion.question_id : undefined
      const elapsedSeconds =
        attachedQuestionId !== undefined
          ? Math.max(0.1, Number(((Date.now() - questionShownAtRef.current) / 1000).toFixed(1)))
          : undefined
      const response = await agentChat({
        student_id: activeStudent.id,
        message: trimmed,
        session_id: activeSessionId,
        question_id: attachedQuestionId,
        conversation_history: historySnapshot,
        study_hours_per_day: studyHours,
        timeline_days: timelineDays,
        response_time_seconds: elapsedSeconds,
        hints_used: attachedQuestionId !== undefined ? revealedHints : 0,
      })
      await recordAgentTurn(trimmed, response, { studentAlreadyAppended: true })
    } catch (err) {
      setLastFailedChat(trimmed)
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Agent request failed.',
      })
    } finally {
      setBusy(false)
    }
  }

  const handleChatSubmit = async (event: FormEvent) => {
    event.preventDefault()
    await submitChatText(message)
  }

  const handleChatKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      void submitChatText(message)
    }
  }

  const handlePlan = async () => {
    if (busy) return
    setBanner(null)
    const promptText = `Generate ${timelineDays}-day placement plan (${studyHours}h/day)`
    appendStudentTurn(promptText)
    setBusy(true)
    const goalText =
      activeStudent.learning_goal ||
      `Prepare for campus placements in ${timelineDays} days (${studyHours}h/day)`
    try {
      const response = await agentPlan({
        student_id: activeStudent.id,
        goal: goalText,
        study_hours_per_day: studyHours,
        timeline_days: timelineDays,
      })
      await recordAgentTurn(promptText, response, { studentAlreadyAppended: true })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Planning Agent failed.',
      })
    } finally {
      setBusy(false)
    }
  }

  const handleLearn = async () => {
    if (busy) return
    setBanner(null)
    const chosenTopic = topicInput.trim() || undefined
    const promptText = `Generate ${difficultyInput || 'adaptive'} practice on ${chosenTopic ?? formatLabel(subjectArea)}`
    appendStudentTurn(promptText)
    setBusy(true)
    try {
      const response = await agentLearn({
        student_id: activeStudent.id,
        topic: chosenTopic,
        subject_area: subjectArea,
        difficulty: difficultyInput || undefined,
        question_count: 1,
        session_id: activeSessionId,
      })
      await recordAgentTurn(promptText, response, { studentAlreadyAppended: true })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Learning Agent failed.',
      })
    } finally {
      setBusy(false)
    }
  }

  const handleAssessSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (!activeQuestion || !studentAnswer.trim() || busy) {
      return
    }
    const submitted = studentAnswer.trim()
    const promptText = `Submitted answer: "${submitted}"`
    setBanner(null)
    appendStudentTurn(promptText)
    setBusy(true)
    try {
      const elapsedSeconds = Math.max(
        0.1,
        Number(((Date.now() - questionShownAtRef.current) / 1000).toFixed(1)),
      )
      const response = await agentAssess({
        student_id: activeStudent.id,
        question_id: activeQuestion.question_id,
        session_id: activeQuestion.session_id ?? activeSessionId,
        student_answer: submitted,
        response_time_seconds: elapsedSeconds,
        hints_used: revealedHints,
      })
      await recordAgentTurn(promptText, response, { studentAlreadyAppended: true })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Assessment Agent failed.',
      })
    } finally {
      setBusy(false)
    }
  }

  const handleAdapt = async () => {
    if (busy) return
    setBanner(null)
    const promptText = 'Analyze performance, memories & feedback and adapt strategy'
    appendStudentTurn(promptText)
    setBusy(true)
    try {
      const response = await agentAdapt({
        student_id: activeStudent.id,
        session_id: activeSessionId,
        focus_topic: topicInput.trim() || lastPracticeTopic || undefined,
        apply_changes: true,
      })
      await recordAgentTurn(promptText, response, { studentAlreadyAppended: true })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Adaptation Agent failed.',
      })
    } finally {
      setBusy(false)
    }
  }

  const handleQuickFeedback = async (event: FormEvent) => {
    event.preventDefault()
    if (sendingFeedback) return
    setSendingFeedback(true)
    setBanner(null)
    try {
      const lowered = quickComment.toLowerCase()
      let detectedStyle: StylePreference | null = null
      if (lowered.includes('step')) detectedStyle = 'step_by_step'
      else if (lowered.includes('example')) detectedStyle = 'more_examples'
      else if (lowered.includes('concise') || lowered.includes('brief')) detectedStyle = 'concise_hints'
      else if (lowered.includes('theory') || lowered.includes('deep')) detectedStyle = 'deeper_theory'

      let detectedPace: PaceFeedback | null = null
      if (lowered.includes('too fast') || lowered.includes('slower')) detectedPace = 'too_fast'
      else if (lowered.includes('too slow') || lowered.includes('faster')) detectedPace = 'too_slow'

      const promptText = 'Submitted feedback and triggered adaptation'
      appendStudentTurn(promptText)
      await createUserFeedback(activeStudent.id, {
        session_id: activeSessionId,
        rating: quickRating,
        pace_feedback: detectedPace,
        style_preference: detectedStyle,
        comment: quickComment.trim() || 'Session feedback from AI Assistant',
      })
      const adapted = await agentAdapt({
        student_id: activeStudent.id,
        session_id: activeSessionId,
        focus_topic: topicInput.trim() || lastPracticeTopic || undefined,
        apply_changes: true,
      })
      setQuickComment('')
      await recordAgentTurn(promptText, adapted, { studentAlreadyAppended: true })
      setBanner({
        type: 'success',
        message: 'Feedback persisted in MySQL and Adaptation Agent updated your learning profile.',
      })
    } catch (err) {
      setBanner({
        type: 'error',
        message: err instanceof ApiError ? err.message : 'Failed to submit feedback.',
      })
    } finally {
      setSendingFeedback(false)
    }
  }

  const activity = latestResponse?.agent_activity ?? null

  return (
    <div className="space-y-6">
      {banner && (
        <FeedbackBanner
          type={banner.type}
          message={banner.message}
          actionLabel={lastFailedChat ? 'Retry Last Message' : undefined}
          onAction={lastFailedChat ? () => void submitChatText(lastFailedChat, { skipAppend: true }) : undefined}
          onDismiss={() => {
            setBanner(null)
            setLastFailedChat(null)
          }}
        />
      )}

      {/* Student Context Strip */}
      <section className="rounded-2xl border border-slate-800/90 bg-gradient-to-r from-[#0F172A] via-[#0B1124] to-[#111936] p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-0.5 text-xs font-medium text-cyan-300">
                <Sparkles className="h-3.5 w-3.5" />
                Multi-Agent Sidekick
              </span>
              {activeSessionId !== null && (
                <span className="inline-flex items-center rounded-full border border-emerald-500/35 bg-emerald-500/10 px-2.5 py-0.5 text-xs font-medium text-emerald-300">
                  Session #{sessions.find((s) => s.id === activeSessionId)?.session_number ?? activeSessionId}
                </span>
              )}
              <span className="text-xs text-slate-300">
                {activeStudent.name} · Level: {formatLabel(activeStudent.current_level)} · Style:{' '}
                {formatLabel(activeStudent.preferred_style)}
              </span>
            </div>
            <p className="text-xs text-slate-400">
              Weak topics: {weakTopics.map((t) => t.topic).join(', ') || 'None detected'} · Strong:{' '}
              {strongTopics.map((t) => t.topic).join(', ') || 'None yet'} · Memories:{' '}
              {memories.length} · Roadmap: {roadmapItems.length} · Sessions: {sessions.length}
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleStartNewSession()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-500/40 bg-emerald-500/15 px-3 py-2 text-xs font-medium text-emerald-200 hover:bg-emerald-500/25 disabled:opacity-50"
            >
              <PlusCircle className="h-3.5 w-3.5" />
              Start New Session
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handlePlan()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-blue-500/40 bg-blue-600/20 px-3 py-2 text-xs font-medium text-blue-200 hover:bg-blue-600/30 disabled:opacity-50"
            >
              <Compass className="h-3.5 w-3.5" />
              Run Planning Agent
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleLearn()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-3 py-2 text-xs font-medium text-cyan-200 hover:bg-cyan-500/25 disabled:opacity-50"
            >
              <Lightbulb className="h-3.5 w-3.5" />
              Generate Question
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleAdapt()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-purple-500/40 bg-purple-500/15 px-3 py-2 text-xs font-medium text-purple-200 hover:bg-purple-500/25 disabled:opacity-50"
            >
              <BrainCircuit className="h-3.5 w-3.5" />
              Adapt Strategy
            </button>
          </div>
        </div>
      </section>

      <div className="grid gap-6 xl:grid-cols-3">
        {/* Main Conversational & Interactive Workspace */}
        <div className="space-y-6 xl:col-span-2">
          {/* Practice & Planning Parameters */}
          <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5">
            <h2 className="text-sm font-semibold text-white">Learning &amp; Planning Controls</h2>
            <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label htmlFor="ai-subject" className="block text-[11px] text-slate-400">
                  Subject Area
                </label>
                <select
                  id="ai-subject"
                  value={subjectArea}
                  onChange={(e) => {
                    setSubjectArea(e.target.value as SubjectArea)
                    setLastPracticeTopic(null)
                  }}
                  className="mt-1 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-2.5 py-1.5 text-xs text-white focus:border-cyan-400 focus:outline-none"
                >
                  <option value="quantitative_aptitude">Quantitative Aptitude</option>
                  <option value="logical_reasoning">Logical Reasoning</option>
                  <option value="verbal_ability">Verbal Ability</option>
                  <option value="programming_fundamentals">Programming Fundamentals</option>
                </select>
              </div>
              <div>
                <label htmlFor="ai-topic" className="block text-[11px] text-slate-400">
                  Topic Override (optional)
                </label>
                <input
                  id="ai-topic"
                  type="text"
                  value={topicInput}
                  onChange={(e) => setTopicInput(e.target.value)}
                  placeholder="e.g. Time and Work"
                  className="mt-1 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-2.5 py-1.5 text-xs text-white focus:border-cyan-400 focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="ai-diff" className="block text-[11px] text-slate-400">
                  Difficulty
                </label>
                <select
                  id="ai-diff"
                  value={difficultyInput}
                  onChange={(e) => setDifficultyInput(e.target.value as DifficultyLevel | '')}
                  className="mt-1 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-2.5 py-1.5 text-xs text-white focus:border-cyan-400 focus:outline-none"
                >
                  <option value="">Auto (Adaptive)</option>
                  <option value="easy">Easy / Beginner</option>
                  <option value="medium">Medium / Intermediate</option>
                  <option value="hard">Hard / Advanced</option>
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label htmlFor="ai-hours" className="block text-[11px] text-slate-400">
                    Hrs/Day
                  </label>
                  <input
                    id="ai-hours"
                    type="number"
                    min={0.5}
                    max={12}
                    step={0.5}
                    value={studyHours}
                    onChange={(e) => setStudyHours(Number(e.target.value))}
                    className="mt-1 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-2 py-1.5 text-xs text-white"
                  />
                </div>
                <div>
                  <label htmlFor="ai-days" className="block text-[11px] text-slate-400">
                    Days
                  </label>
                  <input
                    id="ai-days"
                    type="number"
                    min={7}
                    max={180}
                    value={timelineDays}
                    onChange={(e) => setTimelineDays(Number(e.target.value))}
                    className="mt-1 w-full rounded-xl border border-slate-700/80 bg-[#070B19] px-2 py-1.5 text-xs text-white"
                  />
                </div>
              </div>
            </div>
          </section>

          {/* Active Question Card (Answer Hidden Until Submission) */}
          {activeQuestion && (
            <section
              aria-label="Active Question Card"
              className="rounded-2xl border border-cyan-500/40 bg-[#0B1124] p-6 space-y-4 shadow-lg"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-cyan-500/15 px-2.5 py-0.5 text-xs font-medium text-cyan-300">
                    Question #{activeQuestion.question_id}
                  </span>
                  <span className="rounded-full bg-purple-500/15 px-2.5 py-0.5 text-xs font-medium text-purple-200">
                    {activeQuestion.topic}
                  </span>
                  <span className="rounded-full border border-blue-500/30 bg-blue-500/10 px-2.5 py-0.5 text-xs font-medium text-blue-200">
                    {formatLabel(activeQuestion.difficulty)}
                  </span>
                  <span className="rounded-full border border-slate-700 bg-slate-800/70 px-2.5 py-0.5 text-[11px] font-mono uppercase text-slate-300">
                    {activeQuestion.question_type ?? activeQuestion.question_format}
                  </span>
                  {questionQueue.length > 0 && (
                    <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-xs text-amber-200">
                      +{questionQueue.length} queued
                    </span>
                  )}
                </div>
                <span className="text-xs text-slate-400">
                  {activeQuestion.learning_objective}
                </span>
              </div>

              <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-white bg-[#070B19] rounded-xl border border-slate-800 p-4">
                {activeQuestion.question_text}
              </pre>

              {activeQuestion.options && activeQuestion.options.length > 0 && (
                <div className="grid gap-2 sm:grid-cols-2">
                  {activeQuestion.options.map((opt, idx) => (
                    <button
                      key={opt}
                      type="button"
                      onClick={() => setStudentAnswer(opt)}
                      className={`rounded-xl border px-3.5 py-2.5 text-left text-xs font-medium transition ${
                        studentAnswer === opt
                          ? 'border-cyan-400 bg-cyan-500/15 text-cyan-200'
                          : 'border-slate-800 bg-[#070B19] text-slate-200 hover:border-slate-700'
                      }`}
                    >
                      <span className="mr-2 font-mono text-slate-400">
                        {String.fromCharCode(65 + idx)}.
                      </span>
                      {opt}
                    </button>
                  ))}
                </div>
              )}

              {activeQuestion.hints.length > 0 && (
                <div className="space-y-2">
                  <button
                    type="button"
                    onClick={() =>
                      setRevealedHints((prev) => Math.min(activeQuestion.hints.length, prev + 1))
                    }
                    className="text-xs font-medium text-amber-300 hover:underline"
                  >
                    {revealedHints < activeQuestion.hints.length
                      ? `Show Hint (${revealedHints}/${activeQuestion.hints.length})`
                      : 'All hints shown'}
                  </button>
                  {revealedHints > 0 && (
                    <ul className="space-y-1 rounded-xl border border-amber-500/30 bg-amber-500/5 p-3 text-xs text-amber-200">
                      {activeQuestion.hints.slice(0, revealedHints).map((hint, idx) => (
                        <li key={idx}>Hint {idx + 1}: {hint}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}

              <form onSubmit={(e) => void handleAssessSubmit(e)} className="flex flex-col sm:flex-row gap-3">
                <input
                  type="text"
                  value={studentAnswer}
                  onChange={(e) => setStudentAnswer(e.target.value)}
                  placeholder="Enter or select your answer..."
                  aria-label="Your answer"
                  className="flex-1 rounded-xl border border-slate-700/80 bg-[#070B19] px-3.5 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={busy || !studentAnswer.trim()}
                  className="rounded-xl border border-emerald-500/40 bg-emerald-500/15 px-5 py-2.5 text-sm font-medium text-emerald-200 hover:bg-emerald-500/25 disabled:opacity-50"
                >
                  {busy ? 'Evaluating...' : 'Submit Answer'}
                </button>
              </form>
            </section>
          )}

          {/* Post-Assessment Card with Next Question CTA */}
          {!activeQuestion && latestAssess && (
            <section
              aria-label="Assessment Result Card"
              className="rounded-2xl border border-purple-500/40 bg-[#0B1124] p-6 space-y-4"
            >
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-center gap-2.5">
                  {latestAssess.is_correct ? (
                    <CheckCircle2 className="h-5 w-5 text-emerald-400" />
                  ) : (
                    <XCircle className="h-5 w-5 text-rose-400" />
                  )}
                  <div>
                    <h3 className="text-base font-semibold text-white">
                      {latestAssess.is_correct ? 'Correct Answer!' : 'Needs Review'} · Score{' '}
                      {latestAssess.score}%
                    </h3>
                    <p className="text-xs text-slate-400">
                      Topic: {latestAssess.topic} · Mastery:{' '}
                      {latestAssess.updated_mastery.mastery_score}% (
                      {formatLabel(latestAssess.updated_mastery.classification)})
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleNextQuestion('Next question')}
                  className="inline-flex items-center gap-2 self-start rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-4 py-2 text-sm font-medium text-cyan-200 hover:bg-cyan-500/25 disabled:opacity-50"
                >
                  {busy ? 'Loading...' : 'Next Question'}
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>

              <div className="rounded-xl border border-slate-800 bg-[#070B19] p-4 space-y-2 text-xs">
                <p className="font-semibold text-cyan-300">
                  Expected Answer: {latestAssess.correct_answer}
                </p>
                <p className="whitespace-pre-line text-slate-200">{latestAssess.explanation}</p>
                {latestAssess.mistakes_identified.length > 0 && (
                  <p className="text-rose-300">
                    Mistake: {latestAssess.mistakes_identified.join('; ')}
                  </p>
                )}
                <p className="text-purple-200">Next: {latestAssess.next_recommendation}</p>
              </div>
            </section>
          )}

          {/* Structured Response & Conversation Stream */}
          <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-6 space-y-4">
            <h2 className="text-base font-semibold text-white">Orchestrator Conversation</h2>

            {turns.length === 0 ? (
              <EmptyState
                icon={Bot}
                title="Ready to Assist Your Placement Prep"
                description="Ask for a 30-day placement plan, request aptitude or coding questions, submit answers, or ask the agent to adapt based on your progress."
              />
            ) : (
              <div className="space-y-4 max-h-[560px] overflow-y-auto pr-1">
                {turns.map((turn) => (
                  <div
                    key={turn.id}
                    className={`rounded-xl border p-4 ${
                      turn.role === 'student'
                        ? 'border-blue-500/30 bg-blue-600/10 ml-6'
                        : 'border-slate-800 bg-[#070B19] mr-6 space-y-3'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="font-semibold text-cyan-300">
                        {turn.role === 'student'
                          ? activeStudent.name
                          : turn.response?.selected_agent === 'ConversationAgent'
                            ? 'SkillPilot AI · Conversational'
                            : turn.response?.selected_agent ?? 'SkillPilot Agent'}
                      </span>
                      <div className="flex items-center gap-2">
                        {turn.timestamp && (
                          <span className="text-[10px] text-slate-500">
                            {formatDateTime(turn.timestamp)}
                          </span>
                        )}
                        {turn.response && (
                          <span className="rounded-full border border-slate-700 px-2 py-0.5 text-[10px] text-slate-300">
                            {turn.response.agent_activity.used_fallback
                              ? 'Deterministic Fallback'
                              : turn.response.agent_activity.provider_used === 'ollama'
                                ? 'Qwen 2.5 Local (qwen2.5:1.5b)'
                                : turn.response.agent_activity.provider_used}
                          </span>
                        )}
                      </div>
                    </div>

                    <p className="text-sm leading-relaxed text-slate-100 whitespace-pre-line">
                      {turn.text}
                    </p>

                    {turn.response?.learn?.explanation &&
                      !turn.text.includes(turn.response.learn.explanation) && (
                        <div className="rounded-lg border border-slate-800 bg-[#0B1124] p-3 text-xs text-slate-300 whitespace-pre-line">
                          {turn.response.learn.explanation}
                        </div>
                      )}

                    {turn.response?.learn && turn.response.learn.questions.length > 0 && (
                      <div className="space-y-2">
                        {turn.response.learn.questions.map((q, qIdx) => (
                          <div
                            key={q.question_id}
                            className="rounded-lg border border-cyan-500/25 bg-[#0B1124] p-3 space-y-2 text-xs"
                          >
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-semibold text-cyan-300">
                                Q{qIdx + 1} (#{q.question_id}) · {q.topic}
                              </span>
                              <span className="rounded-md bg-blue-500/15 px-2 py-0.5 text-[10px] text-blue-200">
                                {formatLabel(q.difficulty)}
                              </span>
                              <span className="rounded-md bg-slate-800 px-2 py-0.5 text-[10px] font-mono uppercase text-slate-300">
                                {q.question_type ?? q.question_format}
                              </span>
                            </div>
                            <p className="whitespace-pre-wrap text-slate-100">{q.question_text}</p>
                            {q.options && q.options.length > 0 && (
                              <ul className="grid gap-1 sm:grid-cols-2 text-slate-300">
                                {q.options.map((opt, oIdx) => (
                                  <li key={opt} className="rounded bg-[#070B19] px-2 py-1">
                                    <span className="font-mono text-slate-400 mr-1.5">
                                      {String.fromCharCode(65 + oIdx)}.
                                    </span>
                                    {opt}
                                  </li>
                                ))}
                              </ul>
                            )}
                          </div>
                        ))}
                      </div>
                    )}

                    {turn.response?.plan && (
                      <div className="space-y-2">
                        <p className="text-xs font-medium text-blue-300">
                          {turn.response.plan.goal_summary}
                        </p>
                        <div className="grid gap-2 sm:grid-cols-2">
                          {turn.response.plan.daily_tasks.map((task, idx) => (
                            <div
                              key={idx}
                              className="rounded-lg border border-slate-800 bg-[#0B1124] p-2.5 text-xs"
                            >
                              <p className="font-semibold text-white">
                                {task.day_range} · {task.topic}
                              </p>
                              <p className="text-[11px] text-cyan-300">
                                {task.subject_area} · {task.duration_minutes}m/day (P{task.priority})
                              </p>
                              <p className="mt-1 text-slate-400">{task.objective}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {turn.response?.assess && (
                      <div className="rounded-lg border border-slate-800 bg-[#0B1124] p-3 space-y-2 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            {turn.response.assess.is_correct ? (
                              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                            ) : (
                              <XCircle className="h-4 w-4 text-rose-400" />
                            )}
                            <span className="font-semibold text-white">
                              Score: {turn.response.assess.score}% · Expected:{' '}
                              {turn.response.assess.correct_answer}
                            </span>
                          </div>
                        </div>
                        <p className="whitespace-pre-line text-slate-300">
                          {turn.response.assess.explanation}
                        </p>
                        <p className="text-cyan-300">
                          Next: {turn.response.assess.next_recommendation}
                        </p>
                      </div>
                    )}

                    {turn.response?.adapt && (
                      <div className="rounded-lg border border-purple-500/30 bg-purple-500/5 p-3 space-y-1.5 text-xs">
                        <p className="font-semibold text-purple-200">
                          Recommended Strategy: {formatLabel(turn.response.adapt.recommended_teaching_style)}{' '}
                          · Difficulty: {formatLabel(turn.response.adapt.recommended_difficulty)}
                        </p>
                        <ul className="list-disc pl-4 text-slate-300 space-y-1">
                          {turn.response.adapt.recommendations.map((rec, idx) => (
                            <li key={idx}>{rec}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {turn.response && turn.response.recommended_next_actions.length > 0 && (
                      <div className="pt-1 text-[11px] text-slate-400">
                        Suggested next: {turn.response.recommended_next_actions.join(' · ')}
                      </div>
                    )}
                  </div>
                ))}
                {busy && (
                  <div
                    role="status"
                    aria-label="Processing agent request"
                    className="rounded-xl border border-cyan-500/30 bg-cyan-500/5 mr-6 p-4 flex items-center gap-2.5 text-xs text-cyan-200"
                  >
                    <Loader2 className="h-4 w-4 animate-spin text-cyan-400" />
                    <span>SkillPilot AI is thinking and updating MySQL...</span>
                  </div>
                )}
                <div ref={messagesEndRef} />
              </div>
            )}

            <form onSubmit={(e) => void handleChatSubmit(e)} className="flex items-end gap-3 pt-2">
              <textarea
                rows={2}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                onKeyDown={handleChatKeyDown}
                placeholder="Chat naturally with SkillPilot AI (Enter to send, Shift+Enter for new line)..."
                aria-label="Message SkillPilot AI"
                className="flex-1 resize-none rounded-xl border border-slate-700/80 bg-[#070B19] px-4 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"
              />
              <button
                type="submit"
                disabled={busy || !message.trim()}
                className="inline-flex items-center gap-2 rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-4 py-2.5 text-sm font-medium text-cyan-200 hover:bg-cyan-500/25 disabled:opacity-50"
              >
                <Send className="h-4 w-4" />
                {busy ? 'Running...' : 'Send'}
              </button>
            </form>
          </section>

          {/* Inline Feedback & Adaptation Trigger */}
          <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5">
            <h2 className="text-sm font-semibold text-white">
              Quick Session Feedback (Triggers Adaptation &amp; Memory)
            </h2>
            <form onSubmit={(e) => void handleQuickFeedback(e)} className="mt-3 flex flex-col gap-3 sm:flex-row">
              <select
                aria-label="Quick rating"
                value={quickRating}
                onChange={(e) => setQuickRating(Number(e.target.value))}
                className="rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-xs text-white"
              >
                {[5, 4, 3, 2, 1].map((v) => (
                  <option key={v} value={v}>
                    {v}/5 Rating
                  </option>
                ))}
              </select>
              <input
                type="text"
                value={quickComment}
                onChange={(e) => setQuickComment(e.target.value)}
                placeholder="e.g. Please give step-by-step explanations"
                aria-label="Feedback comment"
                className="flex-1 rounded-xl border border-slate-700/80 bg-[#070B19] px-3 py-2 text-xs text-white"
              />
              <button
                type="submit"
                disabled={sendingFeedback}
                className="rounded-xl border border-purple-500/40 bg-purple-500/15 px-4 py-2 text-xs font-medium text-purple-200 hover:bg-purple-500/25 disabled:opacity-50"
              >
                {sendingFeedback ? 'Adapting...' : 'Submit & Adapt'}
              </button>
            </form>
          </section>
        </div>

        {/* Agent Activity Panel */}
        <aside className="space-y-6" aria-label="Agent Activity Panel">
          <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-cyan-400" />
                <h2 className="text-sm font-semibold text-white">Agent Activity Panel</h2>
              </div>
              {activity && (
                <span className="text-[11px] text-slate-400">{activity.execution_time_ms} ms</span>
              )}
            </div>

            {!activity ? (
              <p className="text-xs text-slate-400">
                Execute an agent workflow to inspect selected agent routing, retrieved context,
                executed MySQL tools, decision, and adaptation rationale.
              </p>
            ) : (
              <div className="space-y-3 text-xs">
                <div className="rounded-xl border border-slate-800 bg-[#070B19] p-3">
                  <p className="text-[10px] uppercase tracking-wider text-slate-400">
                    Selected Agent
                  </p>
                  <p className="mt-1 text-sm font-semibold text-cyan-300">
                    {activity.selected_agent}
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-400">
                    Mode:{' '}
                    {activity.used_fallback
                      ? 'Deterministic Fallback'
                      : activity.provider_used === 'ollama'
                        ? 'Ollama Local (qwen2.5:1.5b)'
                        : activity.provider_used}
                  </p>
                  {activity.used_fallback && activity.fallback_reason && (
                    <p className="mt-1 text-[11px] text-amber-300/90">
                      Note: {activity.fallback_reason}
                    </p>
                  )}
                </div>

                <div className="rounded-xl border border-slate-800 bg-[#070B19] p-3">
                  <p className="text-[10px] uppercase tracking-wider text-slate-400">
                    Retrieved Context
                  </p>
                  <p className="mt-1 text-slate-200 leading-relaxed">
                    {activity.retrieved_context_summary}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-800 bg-[#070B19] p-3">
                  <p className="text-[10px] uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                    <Wrench className="h-3 w-3 text-purple-400" />
                    Tools Executed ({activity.tools_executed.length})
                  </p>
                  <ul className="mt-2 space-y-1.5">
                    {activity.tools_executed.map((tool, idx) => (
                      <li key={idx} className="border-l-2 border-cyan-500/40 pl-2">
                        <p className="font-mono text-[11px] text-cyan-200">{tool.tool_name}</p>
                        <p className="text-[11px] text-slate-400">{tool.summary}</p>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-xl border border-slate-800 bg-[#070B19] p-3">
                  <p className="text-[10px] uppercase tracking-wider text-slate-400">Decision</p>
                  <p className="mt-1 text-slate-200">{activity.decision}</p>
                </div>

                <div className="rounded-xl border border-purple-500/30 bg-purple-500/5 p-3">
                  <p className="text-[10px] uppercase tracking-wider text-purple-300">
                    Why This Recommendation Was Generated
                  </p>
                  <p className="mt-1 text-slate-200 leading-relaxed">{activity.rationale}</p>
                </div>
              </div>
            )}
          </section>

          {/* Persisted Execution Logs */}
          <section className="rounded-2xl border border-slate-800/90 bg-[#0B1124] p-5 space-y-3">
            <h3 className="text-sm font-semibold text-white">
              Technical Execution Logs ({executionLogs.length})
            </h3>
            {executionLogs.length === 0 ? (
              <p className="text-xs text-slate-400">No execution logs recorded yet.</p>
            ) : (
              <ul className="space-y-2 max-h-72 overflow-y-auto pr-1">
                {executionLogs.map((log) => (
                  <li
                    key={log.id}
                    className="rounded-xl border border-slate-800 bg-[#070B19] p-2.5 text-[11px]"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-cyan-300">{log.selected_agent}</span>
                      <span className="text-slate-500">{log.execution_time_ms}ms</span>
                    </div>
                    <p className="mt-0.5 text-slate-300">{log.decision}</p>
                    <p className="mt-0.5 text-slate-500">{formatDateTime(log.created_at)}</p>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </aside>
      </div>
    </div>
  )
}
