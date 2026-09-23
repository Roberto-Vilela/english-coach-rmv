import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 120000,
})

const adminToken = import.meta.env.VITE_ADMIN_TOKEN
if (adminToken) {
  api.defaults.headers.common['X-Admin-Token'] = adminToken
}

export interface InterviewStartRequest {
  user_profile: string
  job_rules: string
  user_id?: string
  practice_question?: string
  custom_questions?: string
  turn_mode?: 'automatic' | 'manual'
  max_questions?: number
  structured_context?: InterviewContext
  persona_id?: string
}

export interface JobContext {
  title: string
  company: string
  seniority: string
  responsibilities: string[]
  required_skills: string[]
  preferred_skills: string[]
}

export interface CandidateContext {
  headline: string
  experience_highlights: string[]
  skills: string[]
}

export interface InterviewContext {
  job: JobContext
  candidate: CandidateContext
  matching_skills: string[]
  possible_gaps: string[]
  interview_focus: string[]
}

export interface InterviewPrepareRequest {
  job_source: 'url' | 'pdf' | 'text'
  persona_id?: string
  job_url?: string
  job_text?: string
  job_pdf?: File
  resume_pdf: File
}

export interface InterviewPrepareResponse {
  job_title: string
  job_description: string
  resume_text: string
  warnings: string[]
  context?: InterviewContext
  persona_id?: string
}

export interface InterviewStartResponse {
  session_id: string
  question: string
  status: string
  phase?: string
  focus?: string
  max_questions?: number
  ws_url?: string
}

export interface InterviewRespondRequest {
  session_id: string
  user_message: string
}

export interface InterviewRespondResponse {
  session_id: string
  response: string
  status: string
  phase?: string
  focus?: string
}

export interface Turn {
  role: string
  content: string
  timestamp: string
}

export interface InterviewSession {
  session_id: string
  status: string
  phase?: string
  focus?: string
  turns: Turn[]
}

export interface InterviewReport {
  session_id?: string
  user_profile?: string
  job_rules?: string
  transcript?: Turn[]
  strengths: string[]
  weaknesses: string[]
  grammar_score: number
  clarity_score: number
  alignment_score: number
  overall_feedback: string
  specific_examples?: string[]
  sentence_corrections?: string[]
  priority_actions?: string[]
  recommended_answer_structure?: string
}

export interface DashboardStats {
  total_sessions: number
  speaking_accuracy: number
  writing_precision: number
  current_ranking: number
  recent_sessions: {
    title: string
    type: string
    time: string
    score: number
    xp: number
    color: 'primary' | 'tertiary' | 'secondary'
  }[]
}

// ─── Interview API ──────────────────────────────────────────────────────────

export async function prepareInterviewInput(data: InterviewPrepareRequest): Promise<InterviewPrepareResponse> {
  const form = new FormData()
  form.append('job_source', data.job_source)
  if (data.persona_id) form.append('persona_id', data.persona_id)
  if (data.job_url) form.append('job_url', data.job_url)
  if (data.job_text) form.append('job_text', data.job_text)
  if (data.job_pdf) form.append('job_pdf', data.job_pdf)
  form.append('resume_pdf', data.resume_pdf)
  try {
    const res = await api.post('/interview/prepare', form)
    return res.data
  } catch (error) {
    if (axios.isAxiosError(error)) {
      const detail = error.response?.data?.detail
      if (typeof detail === 'string' && detail.trim()) throw new Error(detail)
    }
    throw error
  }
}

export async function startInterview(
  data: InterviewStartRequest
): Promise<InterviewStartResponse> {
  const res = await api.post('/interview/start', data)
  return res.data
}

export async function respondInterview(
  sessionId: string,
  message: string
): Promise<InterviewRespondResponse> {
  const res = await api.post('/interview/respond', {
    session_id: sessionId,
    user_message: message,
  })
  return res.data
}

export async function endInterview(
  sessionId: string
): Promise<{ session_id: string; status: string; total_turns: number }> {
  const res = await api.post(`/interview/${sessionId}/end`)
  return res.data
}

export async function getSession(
  sessionId: string
): Promise<InterviewSession> {
  const res = await api.get(`/interview/${sessionId}`)
  return res.data
}

export async function getReport(
  sessionId: string
): Promise<InterviewReport> {
  const res = await api.get(`/interview/${sessionId}/report`)
  return res.data
}

// ─── System Health ──────────────────────────────────────────────────────────

export interface LlmHealth {
  online: boolean
  model: string
  provider: string
  status: string
}

export async function getLlmHealth(): Promise<LlmHealth> {
  const res = await api.get('/health/llm')
  return res.data
}

// ─── Dashboard ──────────────────────────────────────────────────────────────

export async function fetchDashboardStats(): Promise<DashboardStats> {
  // Aggregate latest sessions for the dashboard
  // MVP: return default stats; real aggregation later
  return {
    total_sessions: 12,
    speaking_accuracy: 88,
    writing_precision: 94,
    current_ranking: 92,
    recent_sessions: [
      {
        title: 'Tech Lead Mock Interview',
        type: 'mic_external_on',
        time: 'Completed 2h ago',
        score: 92,
        xp: 12,
        color: 'primary',
      },
      {
        title: 'Project Proposal Review',
        type: 'description',
        time: 'Completed 5h ago',
        score: 88,
        xp: 8,
        color: 'tertiary',
      },
      {
        title: 'Vocabulary: Financial Terms',
        type: 'psychology',
        time: 'Yesterday',
        score: 100,
        xp: 15,
        color: 'secondary',
      },
    ],
  }
}

// ─── LLM Config API ────────────────────────────────────────────────────────

export interface LLMConfig {
  provider: string
  api_url: string
  api_key: string
  model: string
}

export interface ModelInfo {
  id: string
  name?: string
}

export async function getLlmConfig(): Promise<LLMConfig> {
  const res = await api.get('/llm/config')
  return res.data
}

export async function updateLlmConfig(data: Partial<LLMConfig>): Promise<LLMConfig> {
  const res = await api.put('/llm/config', data)
  return res.data
}

export async function resetLlmConfig(): Promise<LLMConfig> {
  const res = await api.put('/llm/config/reset')
  return res.data
}

export async function listModels(apiUrl: string, apiKey?: string): Promise<ModelInfo[]> {
  const res = await api.post('/llm/models', { api_url: apiUrl, api_key: apiKey || null })
  return res.data.models
}

// ─── Writing API ─────────────────────────────────────────────────────────────

export interface CorrectionDetail {
  type: string
  original: string
  corrected: string
  explanation: string
  severity: string
}

export interface WritingAnalysis {
  corrected_text: string
  improved_text: string
  corrections: CorrectionDetail[]
  overall_score: number
  summary: string
}

export interface WritingTemplate {
  id: string
  label: string
  description: string
  icon: string
}

export interface WritingRequest {
  text: string
  prompt_type?: string
}

export async function analyzeWriting(
  data: WritingRequest
): Promise<WritingAnalysis> {
  const res = await api.post('/writing/analyze', data)
  return res.data
}

export async function getWritingTemplates(): Promise<WritingTemplate[]> {
  const res = await api.get('/writing/templates')
  return res.data
}

// ─── Logs API ────────────────────────────────────────────────────────────────

export interface LogsResponse {
  lines: string[]
  count: number
}

export interface LogAnalysisResponse {
  analysis: string
  lines_analyzed: number
}

export async function getLogs(lines = 300): Promise<LogsResponse> {
  const res = await api.get('/logs', { params: { lines } })
  return res.data
}

export async function analyzeLogs(lines = 300): Promise<LogAnalysisResponse> {
  const res = await api.post('/logs/analyze', null, { params: { lines } })
  return res.data
}

export default api
