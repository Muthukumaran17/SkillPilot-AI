import { apiRequest } from './client'
import type { UserFeedback, UserFeedbackCreate, UserFeedbackUpdate } from './types'

export function listUserFeedback(
  studentId: number,
  filters?: { session_id?: number },
  signal?: AbortSignal,
): Promise<UserFeedback[]> {
  return apiRequest<UserFeedback[]>(`/api/students/${studentId}/feedback`, {
    query: { session_id: filters?.session_id },
    signal,
  })
}

export function getUserFeedback(
  studentId: number,
  feedbackId: number,
  signal?: AbortSignal,
): Promise<UserFeedback> {
  return apiRequest<UserFeedback>(`/api/students/${studentId}/feedback/${feedbackId}`, {
    signal,
  })
}

export function createUserFeedback(
  studentId: number,
  payload: UserFeedbackCreate,
): Promise<UserFeedback> {
  return apiRequest<UserFeedback>(`/api/students/${studentId}/feedback`, {
    method: 'POST',
    body: payload,
  })
}

export function updateUserFeedback(
  studentId: number,
  feedbackId: number,
  payload: UserFeedbackUpdate,
): Promise<UserFeedback> {
  return apiRequest<UserFeedback>(`/api/students/${studentId}/feedback/${feedbackId}`, {
    method: 'PATCH',
    body: payload,
  })
}

export function deleteUserFeedback(studentId: number, feedbackId: number): Promise<void> {
  return apiRequest<void>(`/api/students/${studentId}/feedback/${feedbackId}`, {
    method: 'DELETE',
  })
}
