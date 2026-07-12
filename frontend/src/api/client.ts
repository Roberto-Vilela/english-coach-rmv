import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 120000,
})

export interface InterviewStartRequest {
  user_profile: string
  job_rules: string
  user_id?: string
}

export interface InterviewStartResponse {
  session_id: string
  question: string
  status: string
  phase?: string
  focus?: string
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
  strengths: string[]
  weaknesses: string[]
  grammar_score: number
  clarity_score: number
  alignment_score: number
  overall_feedback: string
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

export default api
