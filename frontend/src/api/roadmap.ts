import { apiRequest } from './client'
import type {
  RoadmapCategory,
  RoadmapItem,
  RoadmapItemCreate,
  RoadmapItemUpdate,
  RoadmapStatus,
} from './types'

export function listRoadmapItems(
  studentId: number,
  filters?: { status?: RoadmapStatus; category?: RoadmapCategory },
  signal?: AbortSignal,
): Promise<RoadmapItem[]> {
  return apiRequest<RoadmapItem[]>(`/api/students/${studentId}/roadmap`, {
    query: { status: filters?.status, category: filters?.category },
    signal,
  })
}

export function getRoadmapItem(
  studentId: number,
  itemId: number,
  signal?: AbortSignal,
): Promise<RoadmapItem> {
  return apiRequest<RoadmapItem>(`/api/students/${studentId}/roadmap/${itemId}`, { signal })
}

export function createRoadmapItem(
  studentId: number,
  payload: RoadmapItemCreate,
): Promise<RoadmapItem> {
  return apiRequest<RoadmapItem>(`/api/students/${studentId}/roadmap`, {
    method: 'POST',
    body: payload,
  })
}

export function updateRoadmapItem(
  studentId: number,
  itemId: number,
  payload: RoadmapItemUpdate,
): Promise<RoadmapItem> {
  return apiRequest<RoadmapItem>(`/api/students/${studentId}/roadmap/${itemId}`, {
    method: 'PATCH',
    body: payload,
  })
}

export function deleteRoadmapItem(studentId: number, itemId: number): Promise<void> {
  return apiRequest<void>(`/api/students/${studentId}/roadmap/${itemId}`, {
    method: 'DELETE',
  })
}
