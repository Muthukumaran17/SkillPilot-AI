import { apiRequest } from './client'
import type {
  AgentMemory,
  AgentMemoryCreate,
  AgentMemoryUpdate,
  MemoryType,
} from './types'

export function listAgentMemories(
  studentId: number,
  filters?: { memory_type?: MemoryType; topic?: string; session_id?: number },
  signal?: AbortSignal,
): Promise<AgentMemory[]> {
  return apiRequest<AgentMemory[]>(`/api/students/${studentId}/memories`, {
    query: {
      memory_type: filters?.memory_type,
      topic: filters?.topic,
      session_id: filters?.session_id,
    },
    signal,
  })
}

export function getAgentMemory(
  studentId: number,
  memoryId: number,
  signal?: AbortSignal,
): Promise<AgentMemory> {
  return apiRequest<AgentMemory>(`/api/students/${studentId}/memories/${memoryId}`, {
    signal,
  })
}

export function createAgentMemory(
  studentId: number,
  payload: AgentMemoryCreate,
): Promise<AgentMemory> {
  return apiRequest<AgentMemory>(`/api/students/${studentId}/memories`, {
    method: 'POST',
    body: payload,
  })
}

export function updateAgentMemory(
  studentId: number,
  memoryId: number,
  payload: AgentMemoryUpdate,
): Promise<AgentMemory> {
  return apiRequest<AgentMemory>(`/api/students/${studentId}/memories/${memoryId}`, {
    method: 'PATCH',
    body: payload,
  })
}

export function deleteAgentMemory(studentId: number, memoryId: number): Promise<void> {
  return apiRequest<void>(`/api/students/${studentId}/memories/${memoryId}`, {
    method: 'DELETE',
  })
}
