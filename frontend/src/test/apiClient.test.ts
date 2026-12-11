import { describe, expect, it, vi } from 'vitest'
import {
  agentAdapt,
  agentAssess,
  agentChat,
  agentLearn,
  agentPlan,
  getAgentExecutionLogs,
  getAgentHistory,
  getSessionComparison,
} from '../api/agent'
import { createQuestionAttempt, listQuestionAttempts } from '../api/attempts'
import { ApiError, apiRequest, getApiBaseUrl } from '../api/client'
import { createUserFeedback } from '../api/feedback'
import { createTopicMastery } from '../api/mastery'
import { createAgentMemory } from '../api/memories'
import { createRoadmapItem, listRoadmapItems } from '../api/roadmap'
import { createLearningSession } from '../api/sessions'
import { createStudent, deleteStudent, getStudent, listStudents } from '../api/students'

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(body === null ? null : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('API Client & Module Endpoints', () => {
  it('deduplicates concurrent identical GET requests', async () => {
    const fetchSpy = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValue(jsonResponse([{ id: 1, name: 'Arjun', email: 'a@b.com' }]))

    const [first, second] = await Promise.all([listStudents(), listStudents()])
    expect(fetchSpy).toHaveBeenCalledTimes(1)
    expect(first).toEqual(second)
  })

  it.each([
    [400, { detail: 'Bad request parameter' }, 'Bad request parameter'],
    [401, { detail: 'Unauthorized' }, 'Authentication required'],
    [403, { detail: 'Forbidden' }, 'permission'],
    [404, { detail: 'Student 99 not found' }, 'Student 99 not found'],
    [409, { detail: 'Email already exists' }, 'Email already exists'],
    [
      422,
      { detail: [{ loc: ['body', 'email'], msg: 'Invalid email address format' }] },
      'email: Invalid email address format',
    ],
    [503, { detail: 'Database service unavailable', error: 'MySQL down' }, 'MySQL down'],
  ])('maps HTTP %i error payloads into ApiError', async (status, payload, expectedSnippet) => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse(payload, status))

    await expect(apiRequest('/api/students')).rejects.toMatchObject({
      name: 'ApiError',
      status,
      message: expect.stringContaining(expectedSnippet),
    })

    try {
      await apiRequest('/api/students')
    } catch (err) {
      expect(err).toBeInstanceOf(ApiError)
    }
  })

  it('calls expected REST paths for all seven modules', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (_url, init) => {
      if (init?.method === 'DELETE') {
        return new Response(null, { status: 204 })
      }
      return jsonResponse({ id: 1 })
    })

    await createStudent({ name: 'Asha', email: 'asha@edu.in' })
    await getStudent(1)
    await deleteStudent(1)
    await listRoadmapItems(1, { status: 'pending', category: 'dsa' })
    await createRoadmapItem(1, { topic: 'Graphs', category: 'dsa' })
    await createTopicMastery(1, { topic: 'Graphs', category: 'dsa' })
    await createLearningSession(1, { focus_topic: 'Graphs' })
    await listQuestionAttempts(1, { session_id: 2 })
    await createQuestionAttempt(1, {
      topic: 'Graphs',
      category: 'programming',
      question_text: 'BFS',
    })
    await createAgentMemory(1, { memory_type: 'strength', content: 'Good recursion' })
    await createUserFeedback(1, { rating: 5 })
    await agentChat({ student_id: 1, message: 'Plan my prep' })
    await agentPlan({ student_id: 1, goal: 'Placements' })
    await agentLearn({ student_id: 1, topic: 'Time and Work' })
    await agentAssess({ student_id: 1, question_id: 1, student_answer: '6 days' })
    await agentAdapt({ student_id: 1 })
    await getAgentHistory(1)
    await getAgentExecutionLogs(1)
    await getSessionComparison(1)

    const urls = fetchSpy.mock.calls.map((call) => String(call[0]))
    expect(urls.some((u) => u.endsWith('/api/students'))).toBe(true)
    expect(urls.some((u) => u.endsWith('/api/students/1'))).toBe(true)
    expect(urls.some((u) => u.includes('/api/students/1/roadmap?status=pending&category=dsa'))).toBe(
      true,
    )
    expect(urls.some((u) => u.endsWith('/api/students/1/mastery'))).toBe(true)
    expect(urls.some((u) => u.endsWith('/api/students/1/sessions'))).toBe(true)
    expect(urls.some((u) => u.includes('/api/students/1/attempts?session_id=2'))).toBe(true)
    expect(urls.some((u) => u.endsWith('/api/students/1/memories'))).toBe(true)
    expect(urls.some((u) => u.endsWith('/api/students/1/feedback'))).toBe(true)
    expect(urls.some((u) => u.endsWith('/api/agent/chat'))).toBe(true)
    expect(urls.some((u) => u.endsWith('/api/agent/plan'))).toBe(true)
    expect(urls.some((u) => u.endsWith('/api/agent/learn'))).toBe(true)
    expect(urls.some((u) => u.endsWith('/api/agent/assess'))).toBe(true)
    expect(urls.some((u) => u.endsWith('/api/agent/adapt'))).toBe(true)
    expect(urls.some((u) => u.endsWith('/api/agent/history/1'))).toBe(true)
    expect(urls.some((u) => u.includes('/api/agent/execution-logs/1?limit=30'))).toBe(true)
    expect(urls.some((u) => u.endsWith('/api/agent/comparison/1'))).toBe(true)
  })

  it('normalizes VITE_API_BASE_URL without duplicate /api prefixes', () => {
    vi.stubEnv('VITE_API_BASE_URL', 'http://127.0.0.1:8000/api/')
    expect(getApiBaseUrl()).toBe('http://127.0.0.1:8000')
    vi.unstubAllEnvs()
  })
})
