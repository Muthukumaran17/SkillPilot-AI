import { apiRequest } from './client'
import type {
  LearningSession,
  LearningSessionCreate,
  LearningSessionUpdate,
} from './types'

export function listLearningSessions(
  studentId: number,
  signal?: AbortSignal,
): Promise<LearningSession[]> {
  return apiRequest<LearningSession[]>(`/api/students/${studentId}/sessions`, { signal })
}

export function getLearningSession(
  studentId: number,
  sessionId: number,
  signal?: AbortSignal,
): Promise<LearningSession> {
  return apiRequest<LearningSession>(`/api/students/${studentId}/sessions/${sessionId}`, {
    signal,
  })
}

export function createLearningSession(
  studentId: number,
  payload: LearningSessionCreate,
): Promise<LearningSession> {
  return apiRequest<LearningSession>(`/api/students/${studentId}/sessions`, {
    method: 'POST',
    body: payload,
  })
}

export function updateLearningSession(
  studentId: number,
  sessionId: number,
  payload: LearningSessionUpdate,
): Promise<LearningSession> {
  return apiRequest<LearningSession>(`/api/students/${studentId}/sessions/${sessionId}`, {
    method: 'PATCH',
    body: payload,
  })
}

export function deleteLearningSession(studentId: number, sessionId: number): Promise<void> {
  return apiRequest<void>(`/api/students/${studentId}/sessions/${sessionId}`, {
    method: 'DELETE',
  })
}
