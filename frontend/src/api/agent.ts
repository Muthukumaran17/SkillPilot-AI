import { apiRequest } from './client'
import type {
  AgentExecutionLogRead,
  AgentHistoryResponse,
  AgentOrchestrationResponse,
  ChatTurnMessage,
  DifficultyLevel,
  SessionComparisonResponse,
  SubjectArea,
} from './types'

export function agentChat(payload: {
  student_id: number
  message: string
  session_id?: number | null
  question_id?: number | null
  conversation_history?: ChatTurnMessage[]
  study_hours_per_day?: number
  timeline_days?: number
  response_time_seconds?: number
  hints_used?: number
}): Promise<AgentOrchestrationResponse> {
  return apiRequest<AgentOrchestrationResponse>('/api/agent/chat', {
    method: 'POST',
    body: payload,
  })
}

export function agentPlan(payload: {
  student_id: number
  goal?: string | null
  study_hours_per_day?: number
  timeline_days?: number
}): Promise<AgentOrchestrationResponse> {
  return apiRequest<AgentOrchestrationResponse>('/api/agent/plan', {
    method: 'POST',
    body: payload,
  })
}

export function agentLearn(payload: {
  student_id: number
  topic?: string | null
  subject_area?: SubjectArea | null
  difficulty?: DifficultyLevel | null
  question_count?: number
  session_id?: number | null
  include_explanation?: boolean
}): Promise<AgentOrchestrationResponse> {
  return apiRequest<AgentOrchestrationResponse>('/api/agent/learn', {
    method: 'POST',
    body: payload,
  })
}

export function agentAssess(payload: {
  student_id: number
  question_id?: number | null
  session_id?: number | null
  topic?: string | null
  subtopic?: string | null
  question_text?: string | null
  correct_answer?: string | null
  student_answer: string
  response_time_seconds?: number
  hints_used?: number
}): Promise<AgentOrchestrationResponse> {
  return apiRequest<AgentOrchestrationResponse>('/api/agent/assess', {
    method: 'POST',
    body: payload,
  })
}

export function agentAdapt(payload: {
  student_id: number
  session_id?: number | null
  focus_topic?: string | null
  apply_changes?: boolean
}): Promise<AgentOrchestrationResponse> {
  return apiRequest<AgentOrchestrationResponse>('/api/agent/adapt', {
    method: 'POST',
    body: payload,
  })
}

export function getAgentHistory(
  studentId: number,
  signal?: AbortSignal,
): Promise<AgentHistoryResponse> {
  return apiRequest<AgentHistoryResponse>(`/api/agent/history/${studentId}`, { signal })
}

export function getAgentExecutionLogs(
  studentId: number,
  limit = 30,
  signal?: AbortSignal,
): Promise<AgentExecutionLogRead[]> {
  return apiRequest<AgentExecutionLogRead[]>(`/api/agent/execution-logs/${studentId}`, {
    query: { limit },
    signal,
  })
}

export function getSessionComparison(
  studentId: number,
  signal?: AbortSignal,
): Promise<SessionComparisonResponse> {
  return apiRequest<SessionComparisonResponse>(`/api/agent/comparison/${studentId}`, {
    signal,
  })
}
