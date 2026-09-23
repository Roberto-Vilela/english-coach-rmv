import { useCallback, useEffect, useRef, useState } from 'react'
import { PipecatClient } from '@pipecat-ai/client-js'
import {
  ProtobufFrameSerializer,
  WebSocketTransport,
} from '@pipecat-ai/websocket-transport'

interface Message {
  role: 'ai' | 'user'
  text: string
}

interface VoiceWebSocketHook {
  status: 'disconnected' | 'connecting' | 'opening' | 'listening' | 'speaking' | 'processing' | 'completed' | 'error'
  turnMode: 'automatic' | 'manual'
  connect: (wsUrl: string, turnMode?: 'automatic' | 'manual') => Promise<void>
  disconnect: () => Promise<void>
  endUserTurn: () => void
  error: string | null
  messages: Message[]
  botReady: boolean
  /** Epoch ms when the answer window closes, or null when not applicable.
   * Mirrors the backend's hard time limit (see ANSWER_HARD_LIMIT_SECS in
   * pipecat_agent.py) so the candidate can see how long they have before
   * the coach steps in. */
  answerDeadline: number | null
}

const BOT_READY_TIMEOUT_MS = 45_000
// Keep in sync with ANSWER_HARD_LIMIT_SECS in backend/app/voice/pipecat_agent.py.
const ANSWER_HARD_LIMIT_MS = 90_000

function getPipecatErrorDetail(error: any): string {
  if (typeof error === 'string' && error.trim()) return error
  if (typeof error?.data?.message === 'string') return error.data.message
  if (typeof error?.data?.error === 'string') return error.data.error
  if (typeof error?.message === 'string') return error.message
  if (typeof error?.error?.message === 'string') return error.error.message
  if (typeof error?.reason === 'string' && error.reason.trim()) return error.reason
  if (error?.data && typeof error.data === 'object') {
    try {
      const serialized = JSON.stringify(error.data)
      if (serialized && serialized !== '{}') return serialized
    } catch {
      // fall through to generic message
    }
  }
  return 'Pipecat client error'
}

export default function useVoiceWebSocket(): VoiceWebSocketHook {
  const [status, setStatus] = useState<VoiceWebSocketHook['status']>('disconnected')
  const [error, setError] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [botReady, setBotReady] = useState(false)
  const [answerDeadline, setAnswerDeadline] = useState<number | null>(null)
  const [turnMode, setTurnMode] = useState<'automatic' | 'manual'>('automatic')

  const clientRef = useRef<PipecatClient | null>(null)
  const audioElementsRef = useRef<HTMLAudioElement[]>([])
  const currentBotTextRef = useRef('')
  const botReadyTimeoutRef = useRef<number | null>(null)
  const listeningSinceRef = useRef<number | null>(null)
  const stuckTimeoutRef = useRef<number | null>(null)
  const completedRef = useRef(false)
  const manualSubmitRef = useRef(false)
  const turnModeRef = useRef<'automatic' | 'manual'>('automatic')

  const clearStuckTimeout = useCallback(() => {
    if (stuckTimeoutRef.current !== null) {
      window.clearTimeout(stuckTimeoutRef.current)
      stuckTimeoutRef.current = null
    }
  }, [])

  const cleanupAudio = useCallback(() => {
    audioElementsRef.current.forEach((audio) => {
      audio.pause()
      audio.srcObject = null
      audio.remove()
    })
    audioElementsRef.current = []
  }, [])

  const clearBotReadyTimeout = useCallback(() => {
    if (botReadyTimeoutRef.current !== null) {
      window.clearTimeout(botReadyTimeoutRef.current)
      botReadyTimeoutRef.current = null
    }
  }, [])

  const buildClient = useCallback(() => {
    if (clientRef.current) {
      return clientRef.current
    }

    const client = new PipecatClient({
      transport: new WebSocketTransport({
        serializer: new ProtobufFrameSerializer(),
        recorderSampleRate: 16000,
        playerSampleRate: 16000,
      }),
      enableCam: false,
      enableMic: true,
      callbacks: {
        onConnected: () => {
          console.info('[Pipecat] transport connected')
          setStatus('connecting')
          setError(null)
        },
        onBotReady: () => {
          console.info('[Pipecat] bot ready')
          clearBotReadyTimeout()
          setBotReady(true)
          setStatus((prev) => (prev === 'opening' ? prev : 'opening'))
        },
        onDisconnected: () => {
          console.info('[Pipecat] disconnected')
          clearBotReadyTimeout()
          clearStuckTimeout()
          setBotReady(false)
          setStatus('disconnected')
          completedRef.current = false
          setAnswerDeadline(null)
        },
        onError: (message: any) => {
          console.error('[Pipecat] error', {
            label: message?.label,
            type: message?.type,
            data: message?.data,
          })
          clearBotReadyTimeout()
          clearStuckTimeout()
          cleanupAudio()
          setBotReady(false)
          setError(getPipecatErrorDetail(message))
          setStatus('error')
          completedRef.current = false
          setAnswerDeadline(null)
        },
        onDeviceError: (deviceError: any) => {
          console.error('[Pipecat] device error', deviceError)
          clearBotReadyTimeout()
          clearStuckTimeout()
          setBotReady(false)
          const detail = deviceError?.message || 'Microphone permission failed'
          setError(detail)
          setStatus('error')
          setAnswerDeadline(null)
        },
        onTrackStarted: (track: MediaStreamTrack, participant: any) => {
          console.info('[Pipecat] remote track started', { kind: track.kind, participant })
          if (participant?.local || track.kind !== 'audio') return
          const audio = document.createElement('audio')
          audio.autoplay = true
          audio.srcObject = new MediaStream([track])
          audioElementsRef.current.push(audio)
          void audio.play().catch(() => {
            setError('Audio playback failed')
          })
        },
        onBotStartedSpeaking: () => {
          console.info('[Pipecat] bot started speaking')
          clearStuckTimeout()
          currentBotTextRef.current = ''
          if (completedRef.current) {
            setStatus('completed')
            setAnswerDeadline(null)
            return
          }
          setStatus('speaking')
          setAnswerDeadline(null)
        },
        onBotStoppedSpeaking: () => {
          console.info('[Pipecat] bot stopped speaking')
          if (completedRef.current) {
            setStatus('completed')
            setAnswerDeadline(null)
            return
          }
          setStatus('listening')
          clientRef.current?.enableMic(true)
          manualSubmitRef.current = false
          currentBotTextRef.current = ''
          listeningSinceRef.current = Date.now()
          // Fallback: if VAD never detects end of speech (e.g. ambient noise),
          // auto-transition after the answer window expires so the UI
          // doesn't stay frozen on "listening" until the backend eventually
          // forces a turn.
          clearStuckTimeout()
          stuckTimeoutRef.current = window.setTimeout(() => {
            setStatus((prev) => prev === 'listening' ? 'processing' : prev)
          }, ANSWER_HARD_LIMIT_MS + 2_000)
          if (turnModeRef.current === 'automatic') {
            setAnswerDeadline(Date.now() + ANSWER_HARD_LIMIT_MS)
          } else {
            setAnswerDeadline(null)
          }
        },
        onUserStartedSpeaking: () => {
          console.info('[Pipecat] user started speaking')
          setStatus('listening')
        },
        onUserStoppedSpeaking: () => {
          console.info('[Pipecat] user stopped speaking')
          clearStuckTimeout()
          if (turnModeRef.current === 'automatic') {
            setStatus('processing')
          } else {
            setStatus('listening')
          }
        },
        onUserTranscript: (data: any) => {
          if (!data?.final || !data?.text?.trim()) return
          setMessages((prev) => [...prev, { role: 'user', text: data.text.trim() }])
        },
        onBotOutput: (data: any) => {
          if (!data?.text?.trim()) return
          const nextText = data.text.trim()
          currentBotTextRef.current = nextText
          setMessages((prev) => {
            const last = prev[prev.length - 1]
            if (last?.role === 'ai') {
              const updated = [...prev]
              updated[updated.length - 1] = { role: 'ai', text: nextText }
              return updated
            }
            return [...prev, { role: 'ai', text: nextText }]
          })
        },
        onServerMessage: (data: any) => {
          const messageType = data?.type || data?.data?.type || data?.data?.d?.type
          if (messageType === 'interview-completed') {
            completedRef.current = true
            manualSubmitRef.current = false
            clearStuckTimeout()
            setAnswerDeadline(null)
            setStatus('completed')
            clientRef.current?.enableMic(false)
          }
          if (messageType === 'manual-turn-empty') {
            manualSubmitRef.current = false
            clientRef.current?.enableMic(true)
            setStatus('listening')
            setError('I could not hear a complete answer. Please try again.')
          }
        },
      },
    })

    clientRef.current = client
    return client
  }, [])

  const connect = useCallback(async (wsUrl: string, nextTurnMode: 'automatic' | 'manual' = 'automatic') => {
    setMessages([])
    setError(null)
    setBotReady(false)
    setTurnMode(nextTurnMode)
    turnModeRef.current = nextTurnMode
    completedRef.current = false
    manualSubmitRef.current = false
    setStatus('opening')
    const client = buildClient()
    clearBotReadyTimeout()
    console.info('[Pipecat] connecting to', wsUrl)
    const readyTimeout = new Promise<never>((_, reject) => {
      botReadyTimeoutRef.current = window.setTimeout(() => {
        reject(new Error('Voice bot startup exceeded 45 seconds. Check backend voice model logs.'))
      }, BOT_READY_TIMEOUT_MS)
    })

    try {
      await Promise.race([client.connect({ wsUrl }), readyTimeout])
    } catch (connectError) {
      const detail = getPipecatErrorDetail(connectError)
      console.error('[Pipecat] connection failed', connectError)
      setBotReady(false)
      setError(detail)
      setStatus('error')
      await client.disconnect().catch(() => undefined)
      clientRef.current = null
      throw connectError
    } finally {
      clearBotReadyTimeout()
    }
  }, [buildClient, clearBotReadyTimeout])

  const endUserTurn = useCallback(() => {
    if (turnMode !== 'manual' || completedRef.current || manualSubmitRef.current) return
    if (status !== 'listening') return
    const client = clientRef.current
    if (!client) return
    manualSubmitRef.current = true
    clearStuckTimeout()
    setAnswerDeadline(null)
    setStatus('processing')
    client.enableMic(false)
    client.sendClientMessage('manual-turn-complete', {})
  }, [clearStuckTimeout, status, turnMode])

  const disconnect = useCallback(async () => {
    const client = clientRef.current
    clearBotReadyTimeout()
    clearStuckTimeout()
    cleanupAudio()
    if (client) {
      await client.disconnect()
    }
    clientRef.current = null
    setBotReady(false)
    setStatus('disconnected')
    setAnswerDeadline(null)
    completedRef.current = false
    manualSubmitRef.current = false
  }, [cleanupAudio, clearBotReadyTimeout, clearStuckTimeout])

  useEffect(() => {
    return () => {
      clearBotReadyTimeout()
      clearStuckTimeout()
      cleanupAudio()
      if (clientRef.current) {
        void clientRef.current.disconnect()
      }
      clientRef.current = null
    }
  }, [cleanupAudio, clearBotReadyTimeout, clearStuckTimeout])

  return { status, connect, disconnect, endUserTurn, error, messages, botReady, answerDeadline, turnMode }
}
