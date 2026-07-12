import { useState, useCallback, useRef } from 'react'

interface BackendTTSHook {
  speak: (text: string) => void
  stop: () => void
  isSpeaking: boolean
  isSupported: boolean
}

export default function useBackendTTS(): BackendTTSHook {
  const [isSpeaking, setIsSpeaking] = useState(false)
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const queueRef = useRef<string[]>([])
  const isPlayingRef = useRef(false)

  const playNext = useCallback(() => {
    if (queueRef.current.length === 0) {
      isPlayingRef.current = false
      setIsSpeaking(false)
      return
    }

    isPlayingRef.current = true
    setIsSpeaking(true)
    const text = queueRef.current.shift()!

    // Clean the audio element
    if (audioRef.current) {
      audioRef.current.pause()
      audioRef.current.src = ''
    }

    const audio = new Audio(`/api/tts?text=${encodeURIComponent(text)}`)
    audioRef.current = audio

    audio.onended = () => {
      playNext()
    }
    audio.onerror = () => {
      console.warn('TTS playback error, skipping.')
      playNext()
    }

    audio.play().catch((err) => {
      console.warn('TTS play failed:', err)
      playNext()
    })
  }, [])

  const speak = useCallback(
    (text: string) => {
      // Split long text into smaller sentences to avoid timeouts
      const sentences = text.match(/[^.!?]*[.!?]/g) || [text]
      for (const sentence of sentences) {
        const trimmed = sentence.trim()
        if (trimmed) {
          queueRef.current.push(trimmed)
        }
      }

      if (!isPlayingRef.current) {
        playNext()
      }
    },
    [playNext]
  )

  const stop = useCallback(() => {
    queueRef.current = []
    if (audioRef.current) {
      audioRef.current.pause()
      audioRef.current.src = ''
    }
    isPlayingRef.current = false
    setIsSpeaking(false)
  }, [])

  return { speak, stop, isSpeaking, isSupported: true }
}
