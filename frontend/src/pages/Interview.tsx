import { useCallback, useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import ShaderBackground from '../components/ShaderBackground'
import AudioVisualizer from '../components/AudioVisualizer'
import AvatarCircle from '../components/AvatarCircle'
import HUDPanel from '../components/HUDPanel'
import InterviewSetup from '../components/InterviewSetup'
import TopBar from '../components/TopBar'
import useInterview from '../hooks/useInterview'
import useVoiceWebSocket from '../hooks/useVoiceWebSocket'
import { getReport, type InterviewContext, type InterviewReport } from '../api/client'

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
  turnMode: 'automatic' | 'manual'
  maxQuestions: number
  context?: InterviewContext
  personaId?: string
}

export default function Interview() {
  const interview = useInterview()
  const voice = useVoiceWebSocket()
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const [sessionError, setSessionError] = useState<string | null>(null)
  const reportRequestedRef = useRef<string | null>(null)
  const [ending, setEnding] = useState(false)
  const [starting, setStarting] = useState(false)
  const [secondsLeft, setSecondsLeft] = useState<number | null>(null)
  const [report, setReport] = useState<InterviewReport | null>(null)
  const [reportLoading, setReportLoading] = useState(false)
  const [reportError, setReportError] = useState<string | null>(null)

  useEffect(() => {
    if (voice.answerDeadline === null) {
      setSecondsLeft(null)
      return
    }
    const tick = () => {
      const remaining = Math.max(0, Math.ceil((voice.answerDeadline! - Date.now()) / 1000))
      setSecondsLeft(remaining)
    }
    tick()
    const intervalId = window.setInterval(tick, 250)
    return () => window.clearInterval(intervalId)
  }, [voice.answerDeadline])

  const handleStart = async (data: SetupData) => {
    setStarting(true)
    setSessionError(null)
    setReport(null)
    setReportLoading(false)
    setReportError(null)
    reportRequestedRef.current = null
    try {
      const result = await interview.start(data)
      if (!result?.ws_url) return
      await voice.connect(result.ws_url, data.turnMode)
    } catch (error) {
      setSessionError(error instanceof Error ? error.message : 'Could not start the interview. Check Settings and try again.')
    } finally {
      setStarting(false)
    }
  }

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [voice.messages])

  useEffect(() => {
    if (voice.status === 'completed') interview.complete()
  }, [voice.status, interview.complete])

  const finished = interview.status === 'completed' || voice.status === 'completed'
  const loadReport = useCallback(async (sessionId: string) => {
    setReportLoading(true)
    setReportError(null)
    try {
      const result = await getReport(sessionId)
      if (reportRequestedRef.current === sessionId) setReport(result)
    } catch {
      if (reportRequestedRef.current === sessionId) setReportError('The report could not be loaded. Your session is saved. Try again below.')
    } finally {
      if (reportRequestedRef.current === sessionId) setReportLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!finished || !interview.sessionId || reportRequestedRef.current === interview.sessionId) return
    reportRequestedRef.current = interview.sessionId
    void loadReport(interview.sessionId)
  }, [finished, interview.sessionId, loadReport])

  const finishSession = async () => {
    if (ending) return
    setEnding(true)
    setSessionError(null)
    try {
      await interview.end()
      await voice.disconnect()
    } catch {
      setSessionError('The session could not be closed. Your history remains available; try again.')
    } finally {
      setEnding(false)
    }
  }

  const showSetup = (interview.status === 'idle' || interview.status === 'setup') &&
    !(voice.botReady || voice.status === 'opening' || voice.status === 'connecting')
  if (showSetup) {
    return (
      <>
        <TopBar />
        <div className="min-h-screen flex items-center bg-background p-6 md:p-10 pt-24 md:pt-28">
          <InterviewSetup
            onStart={handleStart}
            onPrepare={interview.prepare}
            loading={interview.loading || starting}
            micError={sessionError || voice.error}
          />
        </div>
      </>
    )
  }

  const voiceStatusLabel = () => {
    switch (voice.status) {
      case 'connecting': return 'Connecting Pipecat...'
      case 'opening': return 'Coach opening the interview...'
      case 'listening': return 'Listening...'
      case 'speaking': return 'Speaking...'
      case 'processing': return 'Analyzing your answer...'
      case 'completed': return 'Interview complete'
      case 'error': return 'Voice Error'
      default: return 'Ready'
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="h-screen relative flex flex-col overflow-hidden"
    >
      <ShaderBackground />

      <motion.header className="fixed top-0 right-0 left-20 md:left-64 h-14 flex justify-between items-center px-4 md:px-6 z-40 bg-surface/40 backdrop-blur-md border-b border-outline-variant/30">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 px-3 py-1 bg-primary/10 border border-primary/30 rounded-full">
            <motion.span
              animate={{ opacity: [1, 0.3, 1] }}
              transition={{ duration: 1.5, repeat: Infinity }}
              className="w-2 h-2 bg-red-500 rounded-full shadow-[0_0_8px_rgba(239,68,68,0.6)]"
            />
            <span className="text-[10px] font-bold text-primary tracking-widest">PIPECAT LIVE</span>
          </div>
          <img src="/logo-icon.svg" alt="Inglês Coach RMV" className="h-6 w-auto md:hidden" />
          <img src="/logo.svg" alt="Inglês Coach RMV" className="hidden md:block h-7 w-auto" />
        </div>
        <div className="flex items-center gap-2 text-xs text-on-surface-variant font-label-md" aria-live="polite" aria-label={`Status: ${voiceStatusLabel()}`}>
          <span className={`w-2 h-2 rounded-full ${
              voice.status === 'listening' ? 'bg-green-500 animate-pulse' :
              voice.status === 'speaking' ? 'bg-primary' :
              voice.status === 'opening' || voice.status === 'connecting' ? 'bg-yellow-500' :
            voice.status === 'processing' ? 'bg-blue-400 animate-pulse' :
              voice.status === 'completed' ? 'bg-green-500' :
              'bg-on-surface-variant'
          }`} aria-hidden="true" />
          <span>{voiceStatusLabel()}</span>
        </div>
      </motion.header>

      <div className="flex-1 flex flex-col items-center justify-center relative z-10 px-4 md:px-6 pt-14 overflow-y-auto">
        <motion.div className="w-full max-w-3xl pt-4">
          <div className="max-h-[260px] overflow-y-auto custom-scrollbar space-y-2 px-2">
            {voice.messages.map((msg, i) => (
              <div key={`${msg.role}-${i}`} className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-[80%] px-4 py-2 rounded-xl text-sm leading-relaxed ${
                  msg.role === 'user'
                    ? 'bg-primary-container/20 border border-primary/20 text-on-surface'
                    : 'bg-surface-container-high/60 border border-white/5 text-on-surface-variant'
                }`}>
                  {msg.text}
                </div>
              </div>
            ))}
            {voice.status === 'listening' && (
              <div className="flex justify-start">
                <div className="flex items-center gap-1 px-4 py-2 rounded-xl bg-surface-container-high/40 border border-white/5">
                  <span className="w-2 h-2 bg-green-500 rounded-full animate-pulse" />
                  <span className="text-xs text-on-surface-variant italic">Listening...</span>
                </div>
              </div>
            )}
            {voice.status === 'processing' && (
              <div className="flex justify-start">
                <div className="flex items-center gap-1 px-4 py-2 rounded-xl bg-surface-container-high/40 border border-white/5">
                  <span className="w-2 h-2 bg-blue-400 rounded-full animate-pulse" />
                  <span className="text-xs text-on-surface-variant italic">Analyzing your answer...</span>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {finished && (
            <div className="mt-5 rounded-2xl border border-primary/20 bg-surface-container-low/80 p-5 space-y-4">
              <div>
                <p className="text-xs font-bold tracking-widest text-primary uppercase">Interview Analysis</p>
                <h2 className="text-xl font-bold text-on-surface mt-1">Your coaching report</h2>
              </div>
              {reportLoading && <p className="text-sm text-on-surface-variant">Analyzing your interview...</p>}
              {reportError && <div role="alert"><p className="text-sm text-red-400">{reportError}</p>
                <button type="button" disabled={reportLoading} onClick={() => interview.sessionId && void loadReport(interview.sessionId)} className="mt-2 underline">Retry report</button>
              </div>}
              <button type="button" className="underline" onClick={() => {
                void voice.disconnect()
                reportRequestedRef.current = null
                setReport(null)
                setReportError(null)
                setReportLoading(false)
                interview.reset()
              }}>Start a new interview</button>
              {report && (
                <div className="space-y-4 text-sm">
                  <p className="text-on-surface-variant">{report.overall_feedback}</p>
                  <div className="grid gap-4 md:grid-cols-2">
                    <ReportList title="Strengths" items={report.strengths ?? []} />
                    <ReportList title="Priority actions" items={report.priority_actions ?? report.weaknesses ?? []} />
                  </div>
                  {report.specific_examples && report.specific_examples.length > 0 && (
                    <ReportList title="Specific examples from your answers" items={report.specific_examples} />
                  )}
                  {report.sentence_corrections && report.sentence_corrections.length > 0 && (
                    <ReportList title="Sentence corrections" items={report.sentence_corrections} />
                  )}
                  {report.recommended_answer_structure && (
                    <p className="text-on-surface-variant">
                      <span className="font-semibold text-on-surface">Recommended structure: </span>
                      {report.recommended_answer_structure}
                    </p>
                  )}
                </div>
              )}
            </div>
          )}
        </motion.div>

        <div className="w-full max-w-4xl flex items-center justify-center gap-4 md:gap-8 py-6">
          <AvatarCircle
            type="ai"
            name="COACH"
            speaking={voice.status === 'speaking' || voice.status === 'opening'}
            onClick={voice.turnMode === 'manual' ? voice.endUserTurn : undefined}
            active={voice.turnMode === 'manual' && voice.status === 'listening'}
          />
          <AudioVisualizer />
          <AvatarCircle type="user" name="YOU" speaking={voice.status === 'listening'} />
        </div>

        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="flex flex-col items-center gap-2 py-4"
        >
          {(voice.status === 'listening' || voice.status === 'speaking' || voice.status === 'opening' || voice.status === 'processing') && (
            <div className="flex items-center gap-[3px] h-6">
              {[4, 6, 3, 8, 5, 7, 4, 9, 6].map((h, i) => (
                <div
                  key={i}
                  className="w-[3px] bg-primary rounded-full animate-pulse"
                  style={{
                    height: `${h * 2}px`,
                    animationDelay: `${i * 0.12}s`,
                    animationDuration: '0.5s',
                  }}
                />
              ))}
            </div>
          )}

          <p className="font-label-md font-bold tracking-widest text-center text-on-surface-variant">
            {voice.status === 'opening' ? 'COACH IS STARTING...' :
             voice.status === 'listening' ? 'YOUR TURN TO SPEAK...' :
             voice.status === 'speaking' ? 'COACH IS SPEAKING...' :
             voice.status === 'processing' ? 'COACH IS ANALYZING...' :
             voice.status === 'completed' ? 'INTERVIEW COMPLETE' :
             voice.status === 'connecting' ? 'CONNECTING TO PIPECAT...' :
             voice.status === 'error' ? 'VOICE CONNECTION FAILED' :
             'READY'}
          </p>

          {secondsLeft !== null && (
            <div
              className={`flex items-center gap-2 px-3 py-1 rounded-full border font-label-sm tabular-nums ${
                secondsLeft === 0
                  ? 'border-red-500/60 bg-red-500/20 text-red-300'
                  : secondsLeft <= 15
                  ? 'border-red-500/40 bg-red-500/10 text-red-400'
                  : secondsLeft <= 30
                  ? 'border-yellow-500/40 bg-yellow-500/10 text-yellow-400'
                  : 'border-white/10 bg-surface-container-high/40 text-on-surface-variant'
              }`}
              title="Time left before the coach steps in to help you wrap up your answer"
            >
              <span className={`w-1.5 h-1.5 rounded-full ${secondsLeft === 0 ? 'bg-red-300' : 'bg-current'} animate-pulse`} />
              <span>{secondsLeft === 0 ? "TIME'S UP — WAITING FOR COACH..." : `${secondsLeft}s to answer`}</span>
            </div>
          )}
        </motion.div>

        {(sessionError || voice.error) && !finished && (
          <div role="alert" className="w-full max-w-3xl rounded-xl border border-red-400/30 p-4 space-y-3">
            <p>{sessionError || voice.error}</p>
            {voice.recoveryRequired && voice.botReady && <button type="button" onClick={voice.retrySavedAnswer} className="px-4 py-2 rounded-lg bg-primary text-on-primary-container">Retry saved answer</button>}
            {!voice.botReady && interview.sessionId && <button type="button" disabled={ending} className="underline" onClick={() => void finishSession()}>Finish and view report</button>}
          </div>
        )}
        {!finished && <HUDPanel
          listening={voice.status === 'listening'}
          ending={ending}
          onEndSession={() => void finishSession()}
        />}
      </div>
    </motion.div>
  )
}

function ReportList({ title, items }: { title: string; items: string[] }) {
  return (
    <div>
      <h3 className="font-semibold text-on-surface mb-1">{title}</h3>
      <ul className="list-disc pl-5 space-y-1 text-on-surface-variant">
        {items.map((item, index) => <li key={`${title}-${index}`}>{item}</li>)}
      </ul>
    </div>
  )
}
