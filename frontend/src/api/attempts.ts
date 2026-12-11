import { apiRequest } from './client'
import type {
  QuestionAttempt,
  QuestionAttemptCreate,
  QuestionAttemptUpdate,
  QuestionCategory,
} from './types'

export function listQuestionAttempts(
  studentId: number,
  filters?: { session_id?: number; topic?: string; category?: QuestionCategory },
  signal?: AbortSignal,
): Promise<QuestionAttempt[]> {
  return apiRequest<QuestionAttempt[]>(`/api/students/${studentId}/attempts`, {
    query: {
      session_id: filters?.session_id,
      topic: filters?.topic,
      category: filters?.category,
    },
    signal,
  })
}

export function getQuestionAttempt(
  studentId: number,
  attemptId: number,
  signal?: AbortSignal,
): Promise<QuestionAttempt> {
  return apiRequest<QuestionAttempt>(`/api/students/${studentId}/attempts/${attemptId}`, {
    signal,
  })
}

export function createQuestionAttempt(
  studentId: number,
  payload: QuestionAttemptCreate,
): Promise<QuestionAttempt> {
  return apiRequest<QuestionAttempt>(`/api/students/${studentId}/attempts`, {
    method: 'POST',
    body: payload,
  })
}

export function updateQuestionAttempt(
  studentId: number,
  attemptId: number,
  payload: QuestionAttemptUpdate,
): Promise<QuestionAttempt> {
  return apiRequest<QuestionAttempt>(`/api/students/${studentId}/attempts/${attemptId}`, {
    method: 'PATCH',
    body: payload,
  })
}

export function deleteQuestionAttempt(studentId: number, attemptId: number): Promise<void> {
  return apiRequest<void>(`/api/students/${studentId}/attempts/${attemptId}`, {
    method: 'DELETE',
  })
}
