import { useState, useCallback } from 'react'
import {
  prepareInterviewInput,
  startInterview,
  endInterview,
  type InterviewPrepareResponse,
  type InterviewStartResponse,
  type InterviewContext,
} from '../api/client'

interface SetupData {
  jobTitle: string
  jobDescription: string
  resumeText: string
  jobSource: 'url' | 'pdf' | 'text'
  jobUrl?: string
  jobText?: string
  jobPdf?: File
  resumePdf?: File
  practiceQuestion?: string
  customQuestions?: string
  turnMode?: 'automatic' | 'manual'
  maxQuestions?: number
  context?: InterviewContext
  personaId?: string
}

interface InterviewHook {
  sessionId: string | null
  status: 'idle' | 'setup' | 'in_progress' | 'completed'
  start: (data: SetupData) => Promise<InterviewStartResponse | null>
  prepare: (data: SetupData) => Promise<InterviewPrepareResponse>
  end: () => Promise<void>
  complete: () => void
  reset: () => void
  loading: boolean
  setupData: SetupData | null
}

export default function useInterview(): InterviewHook {
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [status, setStatus] = useState<'idle' | 'setup' | 'in_progress' | 'completed'>('setup')
  const [loading, setLoading] = useState(false)
  const [setupData, setSetupData] = useState<SetupData | null>(null)

  const start = useCallback(async (data: SetupData) => {
    setLoading(true)
    setSetupData(data)

    const profile = data.resumeText
    const jobRules = `${data.jobTitle}\n${data.jobDescription}`.trim()
    // Stable anonymous id so sessions can be linked to the same learner
    // across visits without any login step.
    let userId: string | null = null
    try {
      userId = window.localStorage.getItem('eco_user_id')
      if (!userId) {
        userId = `user_${Math.random().toString(36).slice(2, 10)}`
        window.localStorage.setItem('eco_user_id', userId)
      }
    } catch {
      userId = null
    }

    try {
      const res = await startInterview({
        user_profile: profile,
        job_rules: jobRules,
        user_id: userId || undefined,
        practice_question: data.practiceQuestion || undefined,
        custom_questions: data.customQuestions || undefined,
        turn_mode: data.turnMode || 'automatic',
        max_questions: data.maxQuestions || 10,
        structured_context: data.context,
        persona_id: data.personaId,
      })
      // The server now owns the session context; release local File/text references.
      setSetupData(null)
      setSessionId(res.session_id)
      setStatus('in_progress')
      return res
    } catch (err) {
      console.error('Failed to start:', err)
      throw err
    } finally {
      setLoading(false)
    }
  }, [])

  const prepare = useCallback(async (data: SetupData) => {
    if (!data.resumePdf) throw new Error('Upload your resume PDF.')
    return prepareInterviewInput({
      job_source: data.jobSource,
      persona_id: data.personaId,
      job_url: data.jobUrl,
      job_text: data.jobText,
      job_pdf: data.jobPdf,
      resume_pdf: data.resumePdf,
    })
  }, [])

  const complete = useCallback(() => {
    setSetupData(null)
    setStatus('completed')
  }, [])

  const end = useCallback(async () => {
    if (sessionId) await endInterview(sessionId)
    complete()
  }, [sessionId, complete])

  const reset = useCallback(() => {
    setSessionId(null)
    setSetupData(null)
    setStatus('setup')
  }, [])

  return { sessionId, status, start, prepare, end, complete, reset, loading, setupData }
}
