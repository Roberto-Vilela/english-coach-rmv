import { useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import ShaderBackground from '../components/ShaderBackground'
import AudioVisualizer from '../components/AudioVisualizer'
import AvatarCircle from '../components/AvatarCircle'
import HUDPanel from '../components/HUDPanel'
import InterviewSetup from '../components/InterviewSetup'
import useInterview from '../hooks/useInterview'
import useVoiceWebSocket from '../hooks/useVoiceWebSocket'

interface SetupData {
  jobTitle: string
  jobDescription: string
  summary: string
  experience: string
  skills: string
}

export default function Interview() {
  const interview = useInterview()
  const voice = useVoiceWebSocket()
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const [starting, setStarting] = useState(false)

  const handleStart = async (data: SetupData) => {
    setStarting(true)
    try {
      const result = await interview.start(data)
      if (!result?.ws_url) return
      await voice.connect(result.ws_url)
    } catch (error) {
      // The voice hook stores the user-facing error shown by InterviewSetup.
      console.error('Failed to start voice interview:', error)
    } finally {
      setStarting(false)
    }
  }

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [voice.messages])

  if (interview.status === 'idle' || interview.status === 'setup' || (!voice.botReady && voice.status !== 'opening' && voice.status !== 'connecting' && interview.status !== 'completed')) {
    return (
      <div className="ml-20 md:ml-64 min-h-screen flex items-center justify-center bg-background p-6">
        <InterviewSetup
          onStart={handleStart}
          loading={interview.loading || starting}
          micError={voice.error}
        />
      </div>
    )
  }

  const voiceStatusLabel = () => {
    switch (voice.status) {
      case 'connecting': return 'Connecting Pipecat...'
      case 'opening': return 'Coach opening the interview...'
      case 'listening': return 'Listening...'
      case 'speaking': return 'Speaking...'
      case 'processing': return 'Analyzing your answer...'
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
        <div className="flex items-center gap-2 text-xs text-on-surface-variant font-label-md">
          <span className={`w-2 h-2 rounded-full ${
              voice.status === 'listening' ? 'bg-green-500 animate-pulse' :
              voice.status === 'speaking' ? 'bg-primary' :
              voice.status === 'opening' || voice.status === 'connecting' ? 'bg-yellow-500' :
              voice.status === 'processing' ? 'bg-blue-400 animate-pulse' :
              'bg-on-surface-variant'
          }`} />
          <span>{voiceStatusLabel()}</span>
        </div>
      </motion.header>

      <div className="flex-1 flex flex-col items-center justify-center relative z-10 px-4 md:px-6 pt-14 overflow-y-auto">
        <motion.div className="w-full max-w-3xl pt-4">
          <div className="max-h-[260px] overflow-y-auto custom-scrollbar space-y-2 px-2">
            {voice.messages.map((msg, i) => (
              <div key={i} className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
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
        </motion.div>

        <div className="w-full max-w-4xl flex items-center justify-center gap-4 md:gap-8 py-6">
          <AvatarCircle type="ai" name="COACH" speaking={voice.status === 'speaking' || voice.status === 'opening'} />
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
             voice.status === 'connecting' ? 'CONNECTING TO PIPECAT...' :
             voice.status === 'error' ? 'VOICE CONNECTION FAILED' :
             'READY'}
          </p>
        </motion.div>

        <HUDPanel
          listening={voice.status === 'listening'}
          onEndSession={() => {
            void voice.disconnect()
            void interview.end()
          }}
        />
      </div>
    </motion.div>
  )
}
