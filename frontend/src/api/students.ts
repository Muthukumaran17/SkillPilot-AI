import { apiRequest } from './client'
import type { Student, StudentCreate, StudentUpdate } from './types'

export function listStudents(
  params?: { skip?: number; limit?: number },
  signal?: AbortSignal,
): Promise<Student[]> {
  return apiRequest<Student[]>('/api/students', {
    query: { skip: params?.skip, limit: params?.limit },
    signal,
  })
}

export function getStudent(studentId: number, signal?: AbortSignal): Promise<Student> {
  return apiRequest<Student>(`/api/students/${studentId}`, { signal })
}

export function createStudent(payload: StudentCreate): Promise<Student> {
  return apiRequest<Student>('/api/students', {
    method: 'POST',
    body: payload,
  })
}

export function updateStudent(studentId: number, payload: StudentUpdate): Promise<Student> {
  return apiRequest<Student>(`/api/students/${studentId}`, {
    method: 'PATCH',
    body: payload,
  })
}

export function deleteStudent(studentId: number): Promise<void> {
  return apiRequest<void>(`/api/students/${studentId}`, {
    method: 'DELETE',
  })
}
