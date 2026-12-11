import '@testing-library/jest-dom/vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import App from '../App'

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

const SAMPLE_STUDENT = {
  id: 7,
  name: 'Kavya Nair',
  email: 'kavya@college.edu',
  target_role: 'Backend Engineer',
  target_companies: ['Zoho'],
  learning_goal: 'Ace placement coding rounds',
  current_level: 'intermediate',
  preferred_style: 'step_by_step',
  created_at: '2026-12-10T09:00:00Z',
  updated_at: '2026-12-10T09:00:00Z',
}

describe('App Integration & Navigation', () => {
  it('renders all 9 navigation sections and shows backend student data', async () => {
    window.history.replaceState(null, '', '/?studentId=7')

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/health')) {
        return jsonResponse({
          status: 'healthy',
          app_name: 'SkillPilot AI',
          version: '0.1.0',
          environment: 'development',
          database: { status: 'connected', database: 'skillpilot_db', detail: null },
          llm_provider: 'fallback',
        })
      }
      if (url.endsWith('/api/health/db')) {
        return jsonResponse({
          status: 'connected',
          driver: 'mysql+pymysql',
          database: 'skillpilot_db',
          tables: ['students'],
          detail: null,
        })
      }
      if (url.includes('/api/students?')) {
        return jsonResponse([SAMPLE_STUDENT])
      }
      if (url.endsWith('/api/students/7')) {
        return jsonResponse(SAMPLE_STUDENT)
      }
      if (url.endsWith('/api/students/7/roadmap')) {
        return jsonResponse([
          {
            id: 10,
            student_id: 7,
            topic: 'Graphs',
            category: 'dsa',
            priority: 1,
            status: 'completed',
            mastery_score: 80,
            notes: null,
            updated_at: '2026-12-10T09:10:00Z',
          },
        ])
      }
      return jsonResponse([], 200)
    })

    render(<App />)

    await waitFor(
      () => {
        expect(screen.getByText('Kavya Nair')).toBeInTheDocument()
      },
      { timeout: 10000 },
    )

    const nav = screen.getByRole('navigation', { name: 'Primary navigation' })
    const navLabels = [
      'Dashboard',
      'AI Assistant',
      'Session 1 vs 5',
      'My Profile',
      'Learning Roadmap',
      'Topic Mastery',
      'Learning Sessions',
      'Question History',
      'Agent Memory',
      'Feedback',
      'Settings',
    ]
    for (const label of navLabels) {
      expect(within(nav).getByRole('button', { name: label })).toBeInTheDocument()
    }

    fireEvent.click(within(nav).getByRole('button', { name: 'AI Assistant' }))
    expect(await screen.findByText('Agent Activity Panel', {}, { timeout: 5000 })).toBeInTheDocument()

    fireEvent.click(within(nav).getByRole('button', { name: 'Learning Roadmap' }))
    expect(await screen.findByText('Graphs', {}, { timeout: 5000 })).toBeInTheDocument()

    fireEvent.click(within(nav).getByRole('button', { name: 'Settings' }))
    expect(
      await screen.findByText(/Authentication & Authorization Prerequisite/i, {}, { timeout: 5000 }),
    ).toBeInTheDocument()
  })

  it('preserves active question and Agent Activity Panel after workspace refresh', async () => {
    window.history.replaceState(null, '', '/?studentId=7&tab=assistant')

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/health')) {
        return jsonResponse({
          status: 'healthy',
          app_name: 'SkillPilot AI',
          version: '0.1.0',
          environment: 'development',
          database: { status: 'connected', database: 'skillpilot_db', detail: null },
          llm_provider: 'fallback',
        })
      }
      if (url.includes('/api/students?')) {
        return jsonResponse([{ ...SAMPLE_STUDENT }])
      }
      if (url.endsWith('/api/students/7')) {
        return jsonResponse({ ...SAMPLE_STUDENT })
      }
      if (url.endsWith('/api/agent/learn') && init?.method === 'POST') {
        return jsonResponse({
          student_id: 7,
          session_id: 1,
          request_type: 'learn',
          selected_agent: 'LearningAgent',
          response_message: 'Prepared 1 medium practice question on Time and Work.',
          recommended_next_actions: ['Submit your answer'],
          plan: null,
          assess: null,
          adapt: null,
          learn: {
            topic: 'Time and Work',
            explanation: 'Step-by-step guide',
            complexity_level: 'medium',
            teaching_style: 'step_by_step',
            session: null,
            questions: [
              {
                question_id: 42,
                session_id: 1,
                subject_area: 'quantitative_aptitude',
                topic: 'Time and Work',
                category: 'aptitude',
                difficulty: 'medium',
                question_type: 'mcq',
                question_format: 'mcq',
                question_text: 'A finishes in 12 days and B in 18 days.',
                options: ['6 days', '8 days', '10 days', '12 days'],
                hints: ['Use LCM'],
                learning_objective: 'Track partial work',
              },
            ],
          },
          agent_activity: {
            selected_agent: 'LearningAgent',
            request_type: 'learn',
            retrieved_context_summary: 'Student=Kavya Nair',
            tools_executed: [
              {
                tool_name: 'generate_questions',
                status: 'success',
                summary: 'Generated 1 question',
              },
            ],
            decision: 'Generated 1 medium question',
            rationale: 'Adapted to step_by_step style',
            provider_used: 'fallback',
            used_fallback: true,
            execution_time_ms: 14,
          },
        })
      }
      return jsonResponse([], 200)
    })

    render(<App />)

    const genBtn = await screen.findByRole('button', { name: /Generate Question/i }, { timeout: 5000 })
    fireEvent.click(genBtn)

    expect(await screen.findByText('Question #42')).toBeInTheDocument()
    const activeCard = screen.getByLabelText('Active Question Card')
    expect(within(activeCard).getByText('A finishes in 12 days and B in 18 days.')).toBeInTheDocument()
    const activityPanel = screen.getByLabelText('Agent Activity Panel')
    expect(within(activityPanel).getByText('LearningAgent')).toBeInTheDocument()
    expect(within(activityPanel).getByText('Adapted to step_by_step style')).toBeInTheDocument()
  })

  it('renders actual questions, handles assessment Next Question button, and handles "next" chat', async () => {
    window.history.replaceState(null, '', '/?studentId=7&tab=assistant')

    const q1 = {
      question_id: 101,
      session_id: 11,
      subject_area: 'quantitative_aptitude',
      topic: 'Time and Work',
      category: 'aptitude',
      difficulty: 'easy',
      question_type: 'mcq',
      question_format: 'mcq',
      question_text: 'Q1: A takes 10 days and B takes 15 days. Together?',
      options: ['5 days', '6 days', '8 days', '12 days'],
      hints: ['Use LCM(10, 15)'],
      learning_objective: 'Combined rates',
    }
    const q2 = {
      question_id: 102,
      session_id: 11,
      subject_area: 'quantitative_aptitude',
      topic: 'Time and Work',
      category: 'aptitude',
      difficulty: 'medium',
      question_type: 'mcq',
      question_format: 'mcq',
      question_text: 'Q2: 6 workers build a wall in 12 days. 9 workers take?',
      options: ['6 days', '8 days', '9 days', '18 days'],
      hints: ['Use M1*D1 = M2*D2'],
      learning_objective: 'Inverse proportion',
    }
    const q3 = {
      question_id: 103,
      session_id: 11,
      subject_area: 'quantitative_aptitude',
      topic: 'Time and Work',
      category: 'aptitude',
      difficulty: 'hard',
      question_type: 'mcq',
      question_format: 'mcq',
      question_text: 'Q3: Pipes P and Q fill in 20m and 30m while R empties in 60m.',
      options: ['12 minutes', '15 minutes', '18 minutes', '20 minutes'],
      hints: ['Net rate'],
      learning_objective: 'Pipes and cisterns',
    }

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/health')) {
        return jsonResponse({
          status: 'healthy',
          app_name: 'SkillPilot AI',
          version: '0.1.0',
          environment: 'development',
          database: { status: 'connected', database: 'skillpilot_db', detail: null },
          llm_provider: 'fallback',
        })
      }
      if (url.includes('/api/students?')) {
        return jsonResponse([{ ...SAMPLE_STUDENT }])
      }
      if (url.endsWith('/api/students/7')) {
        return jsonResponse({ ...SAMPLE_STUDENT })
      }
      if (url.endsWith('/api/agent/chat') && init?.method === 'POST') {
        return jsonResponse({
          student_id: 7,
          session_id: 11,
          request_type: 'chat',
          selected_agent: 'LearningAgent',
          response_message: 'Prepared 2 easy practice question(s) on Time and Work.',
          recommended_next_actions: ['Submit your answer'],
          plan: null,
          assess: null,
          adapt: null,
          learn: {
            topic: 'Time and Work',
            explanation: 'Step-by-step guide',
            complexity_level: 'easy',
            teaching_style: 'step_by_step',
            session: null,
            questions: [q1, q2],
          },
          agent_activity: {
            selected_agent: 'LearningAgent',
            request_type: 'chat',
            retrieved_context_summary: 'Student=Kavya Nair',
            tools_executed: [],
            decision: 'Generated 2 questions',
            rationale: 'Practice requested',
            provider_used: 'fallback',
            used_fallback: true,
            execution_time_ms: 10,
          },
        })
      }
      if (url.endsWith('/api/agent/assess') && init?.method === 'POST') {
        return jsonResponse({
          student_id: 7,
          session_id: 11,
          request_type: 'assess',
          selected_agent: 'AssessmentAgent',
          response_message: 'Correct! Score: 100%.',
          recommended_next_actions: ['Click Next Question'],
          plan: null,
          learn: null,
          adapt: null,
          assess: {
            attempt_id: 1,
            topic: 'Time and Work',
            is_correct: true,
            score: 100,
            correct_answer: '6 days',
            explanation: 'LCM(10, 15) = 30 -> 30 / 5 = 6 days.',
            mistakes_identified: [],
            updated_mastery: {
              id: 1,
              student_id: 7,
              topic: 'Time and Work',
              category: 'aptitude',
              attempts_count: 1,
              correct_count: 1,
              mastery_score: 100,
              classification: 'strong',
              last_practiced_at: '2026-12-10T09:10:00Z',
            },
            detected_weak_topics: [],
            detected_strong_topics: ['Time and Work'],
            next_recommendation: 'Advance to next question',
          },
          agent_activity: {
            selected_agent: 'AssessmentAgent',
            request_type: 'assess',
            retrieved_context_summary: 'Student=Kavya Nair',
            tools_executed: [],
            decision: 'Evaluated answer',
            rationale: 'Updated mastery',
            provider_used: 'fallback',
            used_fallback: true,
            execution_time_ms: 12,
          },
        })
      }
      if (url.endsWith('/api/agent/learn') && init?.method === 'POST') {
        return jsonResponse({
          student_id: 7,
          session_id: 11,
          request_type: 'learn',
          selected_agent: 'LearningAgent',
          response_message: 'Prepared 1 hard practice question(s) on Time and Work.',
          recommended_next_actions: ['Submit your answer'],
          plan: null,
          assess: null,
          adapt: null,
          learn: {
            topic: 'Time and Work',
            explanation: 'Pipes guide',
            complexity_level: 'hard',
            teaching_style: 'step_by_step',
            session: null,
            questions: [q3],
          },
          agent_activity: {
            selected_agent: 'LearningAgent',
            request_type: 'learn',
            retrieved_context_summary: 'Student=Kavya Nair',
            tools_executed: [],
            decision: 'Generated Q3',
            rationale: 'Next requested',
            provider_used: 'fallback',
            used_fallback: true,
            execution_time_ms: 9,
          },
        })
      }
      return jsonResponse([], 200)
    })

    render(<App />)

    // 1. Type request into chat and confirm actual Q1 text is visibly rendered
    const chatInput = await screen.findByLabelText('Message SkillPilot AI')
    fireEvent.change(chatInput, { target: { value: 'Give me Time and Work questions' } })
    fireEvent.click(screen.getByRole('button', { name: /Send/i }))

    const card1 = await screen.findByLabelText('Active Question Card')
    expect(within(card1).getByText(q1.question_text)).toBeInTheDocument()
    expect(within(card1).getByText('6 days')).toBeInTheDocument()

    // 2. Submit answer and confirm Assessment Result + Next Question button appear
    fireEvent.click(within(card1).getByText('6 days'))
    fireEvent.click(within(card1).getByRole('button', { name: 'Submit Answer' }))

    const assessCard = await screen.findByLabelText('Assessment Result Card')
    expect(within(assessCard).getByText(/Correct Answer!/i)).toBeInTheDocument()

    // 3. Click Next Question -> Q2 appears immediately in Active Question Card
    fireEvent.click(within(assessCard).getByRole('button', { name: /Next Question/i }))
    const card2 = await screen.findByLabelText('Active Question Card')
    expect(within(card2).getByText(q2.question_text)).toBeInTheDocument()

    // 4. Type "next" in chat -> Q3 (from /api/agent/learn) renders in Active Question Card
    fireEvent.change(screen.getByLabelText('Message SkillPilot AI'), { target: { value: 'next' } })
    fireEvent.click(screen.getByRole('button', { name: /Send/i }))

    const card3 = await screen.findByLabelText('Active Question Card')
    await waitFor(() => {
      expect(within(card3).getByText(q3.question_text)).toBeInTheDocument()
    })
  })

  it('displays clear error alert when studentId in URL is unauthorized or missing (404)', async () => {
    window.history.replaceState(null, '', '/?studentId=999')

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/health')) {
        return jsonResponse({
          status: 'healthy',
          app_name: 'SkillPilot AI',
          version: '0.1.0',
          environment: 'development',
          database: { status: 'connected', database: 'skillpilot_db', detail: null },
          llm_provider: 'fallback',
        })
      }
      if (url.includes('/api/students?')) {
        return jsonResponse([SAMPLE_STUDENT])
      }
      if (url.endsWith('/api/students/999')) {
        return jsonResponse({ detail: 'Student 999 not found' }, 404)
      }
      return jsonResponse([], 200)
    })

    render(<App />)

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Student 999 not found')
    })
  })

  it('handles duplicate email 409 conflict during student registration', async () => {
    window.history.replaceState(null, '', '/?tab=profile')

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/health')) {
        return jsonResponse({
          status: 'healthy',
          app_name: 'SkillPilot AI',
          version: '0.1.0',
          environment: 'development',
          database: { status: 'connected', database: 'skillpilot_db', detail: null },
          llm_provider: 'fallback',
        })
      }
      if (url.endsWith('/api/students') && init?.method === 'POST') {
        return jsonResponse(
          { detail: "Student with email 'kavya@college.edu' already exists" },
          409,
        )
      }
      return jsonResponse([], 200)
    })

    render(<App />)

    fireEvent.change(await screen.findByLabelText(/Full Name/i), {
      target: { value: 'Kavya Nair' },
    })
    fireEvent.change(screen.getByLabelText(/Email Address/i), {
      target: { value: 'kavya@college.edu' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Register Student/i }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        "Student with email 'kavya@college.edu' already exists",
      )
    })
  })

  it('restores persisted pending question on refresh and supports Start New Session & "give me another one"', async () => {
    window.history.replaceState(null, '', '/?studentId=7&tab=assistant')

    const persistedQ = {
      question_id: 201,
      session_id: 1,
      subject_area: 'quantitative_aptitude',
      topic: 'Percentages',
      category: 'aptitude',
      difficulty: 'easy',
      question_type: 'mcq',
      question_format: 'mcq',
      question_text: 'Persisted Q: What is 25% of 320?',
      options: ['64', '75', '80', '96'],
      hints: ['Divide by 4'],
      learning_objective: 'Fraction conversion',
    }
    const nextQ = {
      question_id: 202,
      session_id: 2,
      subject_area: 'quantitative_aptitude',
      topic: 'Time and Work',
      category: 'aptitude',
      difficulty: 'easy',
      question_type: 'mcq',
      question_format: 'mcq',
      question_text: 'Fresh Session 2 Q: X paints in 6h and Y in 12h.',
      options: ['3 hours', '4 hours', '5 hours', '9 hours'],
      hints: ['LCM(6, 12) = 12'],
      learning_objective: 'Combined rates',
    }

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/health')) {
        return jsonResponse({
          status: 'healthy',
          app_name: 'SkillPilot AI',
          version: '0.1.0',
          environment: 'development',
          database: { status: 'connected', database: 'skillpilot_db', detail: null },
          llm_provider: 'fallback',
        })
      }
      if (url.includes('/api/students?')) {
        return jsonResponse([{ ...SAMPLE_STUDENT }])
      }
      if (url.endsWith('/api/students/7')) {
        return jsonResponse({ ...SAMPLE_STUDENT })
      }
      if (url.endsWith('/api/students/7/sessions') && (!init?.method || init.method === 'GET')) {
        return jsonResponse([
          {
            id: 1,
            student_id: 7,
            session_number: 1,
            focus_topic: 'Percentages',
            difficulty_level: 'easy',
            teaching_strategy: 'step_by_step',
            summary: 'Session 1',
            started_at: '2026-12-10T09:00:00Z',
            ended_at: null,
          },
        ])
      }
      if (url.endsWith('/api/students/7/sessions/1') && init?.method === 'PATCH') {
        return jsonResponse({
          id: 1,
          student_id: 7,
          session_number: 1,
          focus_topic: 'Percentages',
          difficulty_level: 'easy',
          teaching_strategy: 'step_by_step',
          summary: 'Session 1',
          started_at: '2026-12-10T09:00:00Z',
          ended_at: '2026-12-10T09:30:00Z',
        })
      }
      if (url.endsWith('/api/students/7/sessions') && init?.method === 'POST') {
        return jsonResponse(
          {
            id: 2,
            student_id: 7,
            session_number: 2,
            focus_topic: 'Time and Work',
            difficulty_level: 'medium',
            teaching_strategy: 'step_by_step',
            summary: 'Session started from AI Assistant',
            started_at: '2026-12-10T09:31:00Z',
            ended_at: null,
          },
          201,
        )
      }
      if (url.endsWith('/api/agent/history/7')) {
        return jsonResponse({
          student_id: 7,
          active_session: {
            id: 1,
            student_id: 7,
            session_number: 1,
            focus_topic: 'Percentages',
            difficulty_level: 'easy',
            teaching_strategy: 'step_by_step',
            summary: 'Session 1',
            started_at: '2026-12-10T09:00:00Z',
            ended_at: null,
          },
          pending_questions: [persistedQ],
          sessions: [],
          recent_attempts: [],
          memories: [],
          feedback_entries: [],
          recent_executions: [],
        })
      }
      if (url.endsWith('/api/agent/learn') && init?.method === 'POST') {
        return jsonResponse({
          student_id: 7,
          session_id: 2,
          request_type: 'learn',
          selected_agent: 'LearningAgent',
          response_message: 'Prepared 1 easy practice question on Time and Work.',
          recommended_next_actions: ['Submit your answer'],
          plan: null,
          assess: null,
          adapt: null,
          learn: {
            topic: 'Time and Work',
            explanation: 'Guide',
            complexity_level: 'easy',
            teaching_style: 'step_by_step',
            session: null,
            questions: [nextQ],
          },
          agent_activity: {
            selected_agent: 'LearningAgent',
            request_type: 'learn',
            retrieved_context_summary: 'Student=Kavya Nair',
            tools_executed: [],
            decision: 'Generated Q202',
            rationale: 'Next requested',
            provider_used: 'fallback',
            used_fallback: true,
            execution_time_ms: 8,
          },
        })
      }
      return jsonResponse([], 200)
    })

    render(<App />)

    // Active Question Card is restored automatically from MySQL history without user clicking
    const restoredCard = await screen.findByLabelText('Active Question Card')
    expect(within(restoredCard).getByText(persistedQ.question_text)).toBeInTheDocument()

    // Click Start New Session -> creates Session #2
    fireEvent.click(screen.getByRole('button', { name: /Start New Session/i }))
    expect(await screen.findByText(/Started Session #2/i)).toBeInTheDocument()

    // Type "give me another one" -> calls /api/agent/learn and displays nextQ
    fireEvent.change(screen.getByLabelText('Message SkillPilot AI'), {
      target: { value: 'give me another one' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Send/i }))

    const nextCard = await screen.findByLabelText('Active Question Card')
    await waitFor(() => {
      expect(within(nextCard).getByText(nextQ.question_text)).toBeInTheDocument()
    })
  })

  it('labels single-session comparison honestly instead of claiming Session 5', async () => {
    window.history.replaceState(null, '', '/?studentId=7&tab=comparison')

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/health')) {
        return jsonResponse({
          status: 'healthy',
          app_name: 'SkillPilot AI',
          version: '0.1.0',
          environment: 'development',
          database: { status: 'connected', database: 'skillpilot_db', detail: null },
          llm_provider: 'fallback',
        })
      }
      if (url.includes('/api/students?')) {
        return jsonResponse([{ ...SAMPLE_STUDENT }])
      }
      if (url.endsWith('/api/students/7')) {
        return jsonResponse({ ...SAMPLE_STUDENT })
      }
      if (url.endsWith('/api/agent/comparison/7')) {
        return jsonResponse({
          student_id: 7,
          student_name: 'Kavya Nair',
          initial_goal: 'Ace placement coding rounds',
          target_role: 'Backend Engineer',
          current_level: 'intermediate',
          preferred_style: 'step_by_step',
          total_sessions: 1,
          has_session_5: false,
          initial_session: {
            session_id: 1,
            session_number: 1,
            focus_topic: 'Time and Work',
            difficulty_level: 'medium',
            teaching_strategy: 'balanced',
            summary: 'Baseline',
            started_at: '2026-12-10T09:00:00Z',
            ended_at: null,
            recommendations: [],
          },
          later_session: null,
          topic_masteries: [],
          assessment_attempts: [],
          feedback_entries: [],
          retrieved_memories: [],
          changes: {
            difficulty_changed: false,
            initial_difficulty: null,
            later_difficulty: null,
            teaching_style_changed: false,
            initial_teaching_style: null,
            later_teaching_style: null,
            prioritized_topics: [],
            comparison_note: 'Only Session #1 exists in MySQL so far.',
          },
        })
      }
      return jsonResponse([], 200)
    })

    render(<App />)

    expect(
      await screen.findByText(/Session #1 Baseline Only — Kavya Nair/i),
    ).toBeInTheDocument()
  })

  it('recovers health, clears unavailable banner, and loads students on Retry Connection', async () => {
    window.history.replaceState(null, '', '/')
    let recovered = false

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (!recovered) {
        throw new TypeError('Failed to fetch')
      }
      if (url.endsWith('/api/health')) {
        return jsonResponse({
          status: 'healthy',
          app_name: 'SkillPilot AI',
          version: '0.1.0',
          environment: 'development',
          database: { status: 'connected', database: 'skillpilot_db', detail: null },
          llm_provider: 'fallback',
        })
      }
      if (url.includes('/api/students?')) {
        return jsonResponse([SAMPLE_STUDENT])
      }
      return jsonResponse([], 200)
    })

    render(<App />)

    expect(await screen.findByText(/Backend API unavailable:/i)).toBeInTheDocument()

    recovered = true
    const retryButtons = screen.getAllByRole('button', { name: 'Retry Connection' })
    fireEvent.click(retryButtons[0])

    await waitFor(() => {
      expect(screen.queryByText(/Backend API unavailable:/i)).not.toBeInTheDocument()
      expect(screen.getByText('API online (v0.1.0)')).toBeInTheDocument()
      expect(screen.getByText(/MySQL: Connected \(skillpilot_db\)/i)).toBeInTheDocument()
      expect(screen.getByRole('option', { name: 'Kavya Nair (#7)' })).toBeInTheDocument()
    })
  })

  it('supports natural conversation turns, conversation_history, Shift+Enter newline, Enter submit, and chat retry', async () => {
    window.history.replaceState(null, '', '/?studentId=7&tab=assistant')
    const chatPayloads: Array<{ message: string; conversation_history?: unknown[] }> = []
    let failNextChat = true

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/health')) {
        return jsonResponse({
          status: 'healthy',
          app_name: 'SkillPilot AI',
          version: '0.1.0',
          environment: 'development',
          database: { status: 'connected', database: 'skillpilot_db', detail: null },
          llm_provider: 'fallback',
        })
      }
      if (url.includes('/api/students?')) {
        return jsonResponse([{ ...SAMPLE_STUDENT }])
      }
      if (url.endsWith('/api/students/7')) {
        return jsonResponse({ ...SAMPLE_STUDENT })
      }
      if (url.endsWith('/api/agent/chat')) {
        const body = JSON.parse(String(init?.body ?? '{}')) as {
          message: string
          conversation_history?: unknown[]
        }
        chatPayloads.push(body)
        if (failNextChat) {
          failNextChat = false
          throw new TypeError('Temporary glitch')
        }
        return jsonResponse({
          student_id: 7,
          session_id: 1,
          request_type: 'chat',
          selected_agent: 'ConversationAgent',
          response_message:
            'Hello Kavya Nair! Welcome back to SkillPilot AI. What would you like to learn today?',
          recommended_next_actions: ['Ask for an explanation or practice question'],
          plan: null,
          learn: null,
          assess: null,
          adapt: null,
          agent_activity: {
            selected_agent: 'ConversationAgent',
            request_type: 'chat',
            retrieved_context_summary: 'Student=Kavya Nair',
            tools_executed: [{ tool_name: 'retrieve_student_profile', status: 'success', summary: 'Loaded' }],
            decision: 'Handled conversational greeting.',
            rationale: 'Greeting recognized.',
            provider_used: 'fallback',
            used_fallback: true,
            execution_time_ms: 4,
          },
        })
      }
      if (url.endsWith('/api/agent/history/7')) {
        return jsonResponse({
          student_id: 7,
          sessions: [],
          recent_attempts: [],
          memories: [],
          feedback_entries: [],
          recent_executions: [],
          pending_questions: [],
        })
      }
      return jsonResponse([], 200)
    })

    render(<App />)

    const chatBox = await screen.findByLabelText('Message SkillPilot AI', {}, { timeout: 5000 })

    // Shift+Enter should NOT submit
    fireEvent.change(chatBox, { target: { value: 'Hi' } })
    fireEvent.keyDown(chatBox, { key: 'Enter', shiftKey: true })
    expect(chatPayloads).toHaveLength(0)

    // Plain Enter submits and surfaces Retry Last Message on failure
    fireEvent.keyDown(chatBox, { key: 'Enter', shiftKey: false })
    const retryBtn = await screen.findByRole('button', { name: 'Retry Last Message' })
    fireEvent.click(retryBtn)

    expect(
      await screen.findByText(/Hello Kavya Nair! Welcome back to SkillPilot AI\./i),
    ).toBeInTheDocument()
    expect(screen.getByText('SkillPilot AI · Conversational')).toBeInTheDocument()
    expect(screen.getAllByText('Deterministic Fallback').length).toBeGreaterThanOrEqual(1)

    // Follow-up message sends prior turns in conversation_history
    fireEvent.change(chatBox, { target: { value: 'What can you do?' } })
    fireEvent.keyDown(chatBox, { key: 'Enter', shiftKey: false })
    await waitFor(() => {
      expect(chatPayloads.length).toBeGreaterThanOrEqual(3)
      const last = chatPayloads[chatPayloads.length - 1]
      expect(last.conversation_history?.length).toBeGreaterThanOrEqual(2)
    })
  })

  it('displays Ollama Local: Connected when verified and Fallback Active when Ollama is unavailable', async () => {
    window.history.replaceState(null, '', '/?studentId=7&tab=settings')
    let ollamaConnected = false

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/health')) {
        return jsonResponse({
          status: 'healthy',
          app_name: 'SkillPilot AI',
          version: '0.1.0',
          environment: 'development',
          database: { status: 'connected', database: 'skillpilot_db', detail: null },
          llm_provider: ollamaConnected ? 'ollama' : 'fallback',
          llm_status: ollamaConnected
            ? {
                configured_provider: 'ollama',
                active_provider: 'ollama',
                model: 'qwen2.5:1.5b',
                base_url: 'http://127.0.0.1:11434',
                ollama_connected: true,
                model_available: true,
                generation_verified: true,
                external_connected: true,
                fallback_active: false,
                status_code: 'ok',
                available_providers: ['ollama', 'fallback'],
                detail: "Verified live generation from Ollama model 'qwen2.5:1.5b'.",
              }
            : {
                configured_provider: 'ollama',
                active_provider: 'fallback',
                model: 'deterministic-educational-engine',
                base_url: 'http://127.0.0.1:11434',
                ollama_connected: false,
                model_available: false,
                generation_verified: false,
                external_connected: false,
                fallback_active: true,
                status_code: 'ollama_unavailable',
                available_providers: ['ollama', 'fallback'],
                detail: 'Ollama is unreachable at http://127.0.0.1:11434.',
              },
        })
      }
      if (url.endsWith('/api/health/llm/test') && init?.method === 'POST') {
        ollamaConnected = true
        return jsonResponse({
          configured_provider: 'ollama',
          active_provider: 'ollama',
          model: 'qwen2.5:1.5b',
          base_url: 'http://127.0.0.1:11434',
          ollama_connected: true,
          model_available: true,
          generation_verified: true,
          external_connected: true,
          fallback_active: false,
          status_code: 'ok',
          available_providers: ['ollama', 'fallback'],
          detail: "Verified live generation from Ollama model 'qwen2.5:1.5b'.",
        })
      }
      if (url.endsWith('/api/health/llm/provider') && init?.method === 'POST') {
        const parsed = JSON.parse(String(init.body)) as { provider: string }
        expect(parsed).toEqual({ provider: 'fallback' })
        ollamaConnected = false
        return jsonResponse({
          configured_provider: 'fallback',
          active_provider: 'fallback',
          model: 'deterministic-educational-engine',
          base_url: 'http://127.0.0.1:11434',
          ollama_connected: false,
          model_available: false,
          generation_verified: false,
          external_connected: false,
          fallback_active: true,
          status_code: 'fallback',
          available_providers: ['ollama', 'fallback'],
          detail: 'Deterministic Fallback mode selected.',
        })
      }
      if (url.endsWith('/api/health/db')) {
        return jsonResponse({
          status: 'connected',
          driver: 'mysql+pymysql',
          database: 'skillpilot_db',
          tables: ['students'],
          detail: null,
        })
      }
      if (url.includes('/api/students?')) {
        return jsonResponse([{ ...SAMPLE_STUDENT }])
      }
      if (url.endsWith('/api/students/7')) {
        return jsonResponse({ ...SAMPLE_STUDENT })
      }
      return jsonResponse([], 200)
    })

    render(<App />)

    expect(
      (await screen.findAllByText(/Ollama is unreachable/i, {}, { timeout: 5000 })).length,
    ).toBeGreaterThanOrEqual(1)
    expect(screen.getByText('Fallback Active')).toBeInTheDocument()
    expect(screen.getAllByText(/Ollama Offline/i).length).toBeGreaterThanOrEqual(1)

    const testBtn = screen.getByRole('button', { name: 'Test Qwen Connection' })
    fireEvent.click(testBtn)

    await waitFor(() => {
      expect(screen.getByText('Active provider: Ollama Local')).toBeInTheDocument()
      expect(screen.getAllByText(/qwen2\.5:1\.5b/i).length).toBeGreaterThanOrEqual(1)
    })

    const providerSelect = screen.getByLabelText('Provider Mode')
    fireEvent.change(providerSelect, { target: { value: 'fallback' } })
    await waitFor(() => {
      expect(screen.getByText('Fallback Active')).toBeInTheDocument()
    })
  })
})
