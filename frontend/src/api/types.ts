export type LearningLevel = 'beginner' | 'intermediate' | 'advanced'
export type TeachingStyle = 'step_by_step' | 'concise' | 'example_driven' | 'balanced'

export type RoadmapCategory = 'aptitude' | 'dsa' | 'core_cs' | 'coding'
export type RoadmapStatus = 'pending' | 'in_progress' | 'completed'

export type MasteryCategory = 'aptitude' | 'dsa' | 'core_cs' | 'coding' | 'programming'
export type MasteryClassification = 'weak' | 'developing' | 'strong'

export type DifficultyLevel = 'easy' | 'medium' | 'hard'
export type QuestionCategory = 'aptitude' | 'programming'

export type MemoryType =
  | 'weakness'
  | 'strength'
  | 'preference'
  | 'milestone'
  | 'adaptation_rule'

export type PaceFeedback = 'too_fast' | 'just_right' | 'too_slow'
export type StylePreference =
  | 'more_examples'
  | 'deeper_theory'
  | 'concise_hints'
  | 'step_by_step'

export interface Student {
  id: number
  name: string
  email: string
  target_role: string | null
  target_companies: string[] | null
  learning_goal: string | null
  current_level: LearningLevel
  preferred_style: TeachingStyle
  created_at: string
  updated_at: string
}

export interface StudentCreate {
  name: string
  email: string
  target_role?: string | null
  target_companies?: string[] | null
  learning_goal?: string | null
  current_level?: LearningLevel
  preferred_style?: TeachingStyle
}

export interface StudentUpdate {
  name?: string
  email?: string
  target_role?: string | null
  target_companies?: string[] | null
  learning_goal?: string | null
  current_level?: LearningLevel
  preferred_style?: TeachingStyle
}

export interface RoadmapItem {
  id: number
  student_id: number
  topic: string
  category: RoadmapCategory
  priority: number
  status: RoadmapStatus
  mastery_score: number
  notes: string | null
  updated_at: string
}

export interface RoadmapItemCreate {
  topic: string
  category: RoadmapCategory
  priority?: number
  status?: RoadmapStatus
  mastery_score?: number
  notes?: string | null
}

export interface RoadmapItemUpdate {
  topic?: string
  category?: RoadmapCategory
  priority?: number
  status?: RoadmapStatus
  mastery_score?: number
  notes?: string | null
}

export interface TopicMastery {
  id: number
  student_id: number
  topic: string
  category: MasteryCategory
  attempts_count: number
  correct_count: number
  mastery_score: number
  classification: MasteryClassification
  last_practiced_at: string
}

export interface TopicMasteryCreate {
  topic: string
  category: MasteryCategory
  attempts_count?: number
  correct_count?: number
  mastery_score?: number
  classification?: MasteryClassification
}

export interface TopicMasteryUpdate {
  topic?: string
  category?: MasteryCategory
  attempts_count?: number
  correct_count?: number
  mastery_score?: number
  classification?: MasteryClassification
}

export interface LearningSession {
  id: number
  student_id: number
  session_number: number
  focus_topic: string | null
  difficulty_level: DifficultyLevel
  teaching_strategy: TeachingStyle
  summary: string | null
  started_at: string
  ended_at: string | null
}

export interface LearningSessionCreate {
  session_number?: number | null
  focus_topic?: string | null
  difficulty_level?: DifficultyLevel
  teaching_strategy?: TeachingStyle
  summary?: string | null
  ended_at?: string | null
}

export interface LearningSessionUpdate {
  focus_topic?: string | null
  difficulty_level?: DifficultyLevel
  teaching_strategy?: TeachingStyle
  summary?: string | null
  ended_at?: string | null
}

export interface QuestionAttempt {
  id: number
  student_id: number
  session_id: number | null
  generated_question_id?: number | null
  topic: string
  category: QuestionCategory
  difficulty: DifficultyLevel
  question_text: string
  student_answer: string | null
  is_correct: boolean
  score: number
  evaluation_feedback: string | null
  created_at: string
}

export interface QuestionAttemptCreate {
  session_id?: number | null
  generated_question_id?: number | null
  topic: string
  category: QuestionCategory
  difficulty?: DifficultyLevel
  question_text: string
  student_answer?: string | null
  is_correct?: boolean
  score?: number
  evaluation_feedback?: string | null
}

export interface QuestionAttemptUpdate {
  session_id?: number | null
  student_answer?: string | null
  is_correct?: boolean
  score?: number
  evaluation_feedback?: string | null
}

export interface AgentMemory {
  id: number
  student_id: number
  session_id: number | null
  memory_type: MemoryType
  topic: string | null
  content: string
  confidence: number
  created_at: string
}

export interface AgentMemoryCreate {
  session_id?: number | null
  memory_type: MemoryType
  topic?: string | null
  content: string
  confidence?: number
}

export interface AgentMemoryUpdate {
  session_id?: number | null
  memory_type?: MemoryType
  topic?: string | null
  content?: string
  confidence?: number
}

export interface UserFeedback {
  id: number
  student_id: number
  session_id: number | null
  rating: number
  pace_feedback: PaceFeedback | null
  style_preference: StylePreference | null
  comment: string | null
  applied_adaptation: string | null
  created_at: string
}

export interface UserFeedbackCreate {
  session_id?: number | null
  rating: number
  pace_feedback?: PaceFeedback | null
  style_preference?: StylePreference | null
  comment?: string | null
  applied_adaptation?: string | null
}

export interface UserFeedbackUpdate {
  session_id?: number | null
  rating?: number
  pace_feedback?: PaceFeedback | null
  style_preference?: StylePreference | null
  comment?: string | null
  applied_adaptation?: string | null
}

export interface DatabaseDetailedHealth {
  status: 'connected' | 'disconnected'
  driver: string
  database: string
  tables: string[]
  detail?: string | null
}

export type SubjectArea =
  | 'quantitative_aptitude'
  | 'logical_reasoning'
  | 'verbal_ability'
  | 'programming_fundamentals'

export interface ChatTurnMessage {
  role: 'user' | 'assistant'
  content: string
}

export type RequestType = 'chat' | 'plan' | 'learn' | 'assess' | 'adapt'

export interface ToolExecutionSummary {
  tool_name: string
  status: 'success' | 'skipped' | 'error'
  summary: string
}

export interface AgentActivityTrace {
  selected_agent: string
  request_type: RequestType
  retrieved_context_summary: string
  tools_executed: ToolExecutionSummary[]
  decision: string
  rationale: string
  provider_used: string
  used_fallback: boolean
  fallback_reason?: string | null
  execution_time_ms: number
}

export interface DailyStudyTask {
  day_range: string
  subject_area: string
  topic: string
  duration_minutes: number
  objective: string
  priority: number
}

export interface PlanPayload {
  goal_summary: string
  study_hours_per_day: number
  timeline_days: number
  prioritized_subjects: string[]
  daily_tasks: DailyStudyTask[]
  persisted_roadmap_items: RoadmapItem[]
}

export interface GeneratedQuestionPublic {
  question_id: number
  session_id?: number | null
  subject_area: string
  topic: string
  category: QuestionCategory
  difficulty: DifficultyLevel
  question_type: 'mcq' | 'numerical' | 'conceptual' | 'code'
  question_format: 'mcq' | 'numerical' | 'conceptual' | 'code'
  question_text: string
  options: string[] | null
  hints: string[]
  learning_objective: string
}

export interface LearnPayload {
  topic: string
  explanation: string
  complexity_level: string
  teaching_style: TeachingStyle
  questions: GeneratedQuestionPublic[]
  session: LearningSession | null
  requested_count?: number
  returned_count?: number
  bank_limitation_note?: string | null
}

export interface AssessPayload {
  attempt_id: number
  topic: string
  is_correct: boolean
  score: number
  correct_answer: string
  explanation: string
  mistakes_identified: string[]
  updated_mastery: TopicMastery
  detected_weak_topics: string[]
  detected_strong_topics: string[]
  next_recommendation: string
}

export interface AdaptationPayload {
  recommended_difficulty: DifficultyLevel
  recommended_teaching_style: TeachingStyle
  prioritized_weak_topics: string[]
  recommendations: string[]
  adaptation_reason: string
  memories_used: number
  feedback_entries_used: number
  persisted_rule_memory_id: number | null
}

export interface AgentOrchestrationResponse {
  student_id: number
  session_id: number | null
  request_type: RequestType
  selected_agent: string
  response_message: string
  recommended_next_actions: string[]
  plan: PlanPayload | null
  learn: LearnPayload | null
  assess: AssessPayload | null
  adapt: AdaptationPayload | null
  agent_activity: AgentActivityTrace
}

export interface AgentExecutionLogRead {
  id: number
  student_id: number
  session_id: number | null
  request_type: string
  selected_agent: string
  request_summary: string
  retrieved_context_summary: string
  tools_executed: ToolExecutionSummary[]
  decision: string
  rationale: string
  response_summary: string
  provider_used: string
  used_fallback: boolean
  status: string
  execution_time_ms: number
  created_at: string
}

export interface AgentHistoryResponse {
  student_id: number
  active_session?: LearningSession | null
  pending_questions?: GeneratedQuestionPublic[]
  sessions: LearningSession[]
  recent_attempts: QuestionAttempt[]
  memories: AgentMemory[]
  feedback_entries: UserFeedback[]
  recent_executions: AgentExecutionLogRead[]
}

export interface SessionSnapshot {
  session_id: number
  session_number: number
  focus_topic: string | null
  difficulty_level: string
  teaching_strategy: string
  summary: string | null
  started_at: string
  ended_at: string | null
  recommendations: string[]
}

export interface ComparisonChanges {
  difficulty_changed: boolean
  initial_difficulty: string | null
  later_difficulty: string | null
  teaching_style_changed: boolean
  initial_teaching_style: string | null
  later_teaching_style: string | null
  prioritized_topics: string[]
  comparison_note: string
}

export interface SessionComparisonResponse {
  student_id: number
  student_name: string
  initial_goal: string | null
  target_role: string | null
  current_level: string
  preferred_style: string
  total_sessions: number
  has_session_5: boolean
  initial_session: SessionSnapshot | null
  later_session: SessionSnapshot | null
  topic_masteries: TopicMastery[]
  assessment_attempts: QuestionAttempt[]
  feedback_entries: UserFeedback[]
  retrieved_memories: AgentMemory[]
  changes: ComparisonChanges
}
