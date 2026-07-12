import { useState, useCallback } from 'react'
import {
  startInterview,
  endInterview,
  type InterviewStartResponse,
} from '../api/client'

interface SetupData {
  jobTitle: string
  jobDescription: string
  summary: string
  experience: string
  skills: string
}

interface InterviewHook {
  sessionId: string | null
  status: 'idle' | 'setup' | 'in_progress' | 'completed'
  start: (data: SetupData) => Promise<InterviewStartResponse | null>
  end: () => Promise<void>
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

    // Build the profile string from form data
    const profile = `${data.summary}\n\nExperience: ${data.experience}\n\nSkills: ${data.skills}`
    const jobRules = `${data.jobTitle}\n${data.jobDescription}`

    try {
      const res = await startInterview({
        user_profile: profile,
        job_rules: jobRules,
      })
      setSessionId(res.session_id)
      setStatus('in_progress')
      return res
    } catch (err) {
      console.error('Failed to start:', err)
      return null
    } finally {
      setLoading(false)
    }
  }, [])

  const end = useCallback(async () => {
    if (!sessionId) return
    try {
      await endInterview(sessionId)
      setStatus('completed')
    } catch {
      // ignore
    }
  }, [sessionId])

  return { sessionId, status, start, end, loading, setupData }
}
