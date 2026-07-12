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
  status: 'disconnected' | 'connecting' | 'opening' | 'listening' | 'speaking' | 'processing' | 'error'
  connect: (wsUrl: string) => Promise<void>
  disconnect: () => Promise<void>
  error: string | null
  messages: Message[]
  botReady: boolean
}

const BOT_READY_TIMEOUT_MS = 45_000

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

  const clientRef = useRef<PipecatClient | null>(null)
  const audioElementsRef = useRef<HTMLAudioElement[]>([])
  const currentBotTextRef = useRef('')
  const botReadyTimeoutRef = useRef<number | null>(null)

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
          setBotReady(false)
          setStatus('disconnected')
        },
        onError: (message: any) => {
          console.error('[Pipecat] error', {
            label: message?.label,
            type: message?.type,
            data: message?.data,
          })
          clearBotReadyTimeout()
          setBotReady(false)
          setError(getPipecatErrorDetail(message))
          setStatus('error')
        },
        onDeviceError: (deviceError: any) => {
          console.error('[Pipecat] device error', deviceError)
          clearBotReadyTimeout()
          setBotReady(false)
          const detail = deviceError?.message || 'Microphone permission failed'
          setError(detail)
          setStatus('error')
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
          currentBotTextRef.current = ''
          setStatus('speaking')
        },
        onBotStoppedSpeaking: () => {
          console.info('[Pipecat] bot stopped speaking')
          setStatus('listening')
          currentBotTextRef.current = ''
        },
        onUserStartedSpeaking: () => {
          console.info('[Pipecat] user started speaking')
          setStatus('listening')
        },
        onUserStoppedSpeaking: () => {
          console.info('[Pipecat] user stopped speaking')
          setStatus('processing')
        },
        onUserTranscript: (data: any) => {
          if (!data?.final || !data?.text?.trim()) return
          setMessages((prev) => [...prev, { role: 'user', text: data.text.trim() }])
        },
        onBotOutput: (data: any) => {
          if (!data?.spoken || !data?.text?.trim()) return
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
      },
    })

    clientRef.current = client
    return client
  }, [])

  const connect = useCallback(async (wsUrl: string) => {
    setMessages([])
    setError(null)
    setBotReady(false)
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

  const disconnect = useCallback(async () => {
    const client = clientRef.current
    clearBotReadyTimeout()
    cleanupAudio()
    if (client) {
      await client.disconnect()
    }
    clientRef.current = null
    setBotReady(false)
    setStatus('disconnected')
  }, [cleanupAudio, clearBotReadyTimeout])

  useEffect(() => {
    return () => {
      clearBotReadyTimeout()
      cleanupAudio()
      if (clientRef.current) {
        void clientRef.current.disconnect()
      }
      clientRef.current = null
    }
  }, [cleanupAudio, clearBotReadyTimeout])

  return { status, connect, disconnect, error, messages, botReady }
}
