import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 120000,
})

const adminToken = import.meta.env.VITE_ADMIN_TOKEN
if (adminToken) {
  api.defaults.headers.common['X-Admin-Token'] = adminToken
}

// A 256-bit profile capability; the older anonymous user id is not an access credential.
function learnerHeaders(): Record<string, string> {
  let key = localStorage.getItem('eco_memory_key')
  if (!key || !/^[a-f0-9]{64}$/.test(key)) {
    key = Array.from(crypto.getRandomValues(new Uint8Array(32)), (byte) => byte.toString(16).padStart(2, '0')).join('')
    localStorage.setItem('eco_memory_key', key)
  }
  return { 'X-Learner-Key': key }
}

export interface MemoryEntry {
  text: string
  kind: 'fact' | 'term' | 'preference'
  source: 'resume' | 'user'
}
export interface CandidateMemory { entries: MemoryEntry[] }
export async function getCandidateMemory(): Promise<CandidateMemory> {
  return (await api.get('/interview/memory/profile', { headers: learnerHeaders() })).data
}
export async function draftCandidateMemory(resumeText: string): Promise<CandidateMemory> {
  return (await api.post('/interview/memory/draft', { resume_text: resumeText }, { headers: learnerHeaders() })).data
}
export async function saveCandidateMemory(memory: CandidateMemory): Promise<CandidateMemory> {
  return (await api.put('/interview/memory/profile', memory, { headers: learnerHeaders() })).data
}
export async function deleteCandidateMemory(): Promise<void> {
  await api.delete('/interview/memory/profile', { headers: learnerHeaders() })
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
  try {
    let headers: Record<string, string> = {}
    try { headers = learnerHeaders() } catch { /* Session-only use remains available without browser storage. */ }
    const res = await api.post('/interview/start', data, { headers })
    return res.data
  } catch (error) {
    if (axios.isAxiosError(error) && typeof error.response?.data?.detail === 'string') {
      throw new Error(error.response.data.detail)
    }
    throw error
  }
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

// ─── LLM Config API ────────────────────────────────────────────────────────

export interface LLMConfig {
  provider: string
  api_url: string
  api_key: string
  has_api_key?: boolean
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
  try {
    const res = await api.put('/llm/config', data)
    return res.data
  } catch (error) {
    if (axios.isAxiosError(error) && typeof error.response?.data?.detail === 'string') {
      throw new Error(error.response.data.detail)
    }
    throw error
  }
}

export async function resetLlmConfig(): Promise<LLMConfig> {
  const res = await api.put('/llm/config/reset')
  return res.data
}

export async function listModels(apiUrl: string, apiKey?: string, provider?: string): Promise<ModelInfo[]> {
  try {
    const res = await api.post('/llm/models', { provider, api_url: apiUrl, api_key: apiKey || null })
    return res.data.models
  } catch (error) {
    if (axios.isAxiosError(error) && typeof error.response?.data?.detail === 'string') {
      throw new Error(error.response.data.detail)
    }
    throw error
  }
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

export interface ModelReadiness extends LlmHealth {
  ready: boolean
  hint?: string
  latency_seconds?: number
}

export async function checkModelReadiness(): Promise<ModelReadiness> {
  const res = await api.post('/llm/readiness')
  return res.data
}

export interface ChatGPTConnection {
  connected: boolean
  email: string
  plan_enabled: boolean
}

export async function getChatGPTConnection(): Promise<ChatGPTConnection> {
  return (await api.get('/llm/chatgpt/status')).data
}

export async function connectChatGPT(): Promise<string> {
  return (await api.post('/llm/chatgpt/connect')).data.url
}

export async function disconnectChatGPT(): Promise<void> {
  await api.delete('/llm/chatgpt/connection')
}
