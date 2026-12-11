import { apiRequest } from './client'
import type {
  MasteryCategory,
  MasteryClassification,
  TopicMastery,
  TopicMasteryCreate,
  TopicMasteryUpdate,
} from './types'

export function listTopicMasteries(
  studentId: number,
  filters?: { classification?: MasteryClassification; category?: MasteryCategory },
  signal?: AbortSignal,
): Promise<TopicMastery[]> {
  return apiRequest<TopicMastery[]>(`/api/students/${studentId}/mastery`, {
    query: { classification: filters?.classification, category: filters?.category },
    signal,
  })
}

export function getTopicMastery(
  studentId: number,
  masteryId: number,
  signal?: AbortSignal,
): Promise<TopicMastery> {
  return apiRequest<TopicMastery>(`/api/students/${studentId}/mastery/${masteryId}`, { signal })
}

export function createTopicMastery(
  studentId: number,
  payload: TopicMasteryCreate,
): Promise<TopicMastery> {
  return apiRequest<TopicMastery>(`/api/students/${studentId}/mastery`, {
    method: 'POST',
    body: payload,
  })
}

export function updateTopicMastery(
  studentId: number,
  masteryId: number,
  payload: TopicMasteryUpdate,
): Promise<TopicMastery> {
  return apiRequest<TopicMastery>(`/api/students/${studentId}/mastery/${masteryId}`, {
    method: 'PATCH',
    body: payload,
  })
}

export function deleteTopicMastery(studentId: number, masteryId: number): Promise<void> {
  return apiRequest<void>(`/api/students/${studentId}/mastery/${masteryId}`, {
    method: 'DELETE',
  })
}
