import { useState, useEffect } from 'react'

interface Props {
  onToggle?: (listening: boolean) => void
}

export default function MicButton({ onToggle }: Props) {
  const [listening, setListening] = useState(false)
  const [duration, setDuration] = useState(0)

  useEffect(() => {
    if (!listening) {
      setDuration(0)
      return
    }
    const interval = setInterval(() => setDuration((d) => d + 1), 1000)
    return () => clearInterval(interval)
  }, [listening])

  const handleClick = () => {
    const next = !listening
    setListening(next)
    onToggle?.(next)
  }

  const formatTime = (s: number) => {
    const m = Math.floor(s / 60)
    const sec = s % 60
    return `${m}:${sec.toString().padStart(2, '0')}`
  }

  return (
    <div className="flex flex-col items-center">
      <button
        onClick={handleClick}
        className="relative group"
        style={{ perspective: '200px' }}
      >
        {/* Glow layers */}
        <div
          className={`absolute inset-0 rounded-full blur-2xl transition-all duration-500 scale-110 ${
            listening ? 'bg-primary/60' : 'bg-primary/30 group-hover:bg-primary/40'
          }`}
        />
        <div
          className={`absolute inset-0 rounded-full blur-[40px] scale-150 transition-opacity ${
            listening ? 'opacity-60' : 'opacity-0'
          }`}
          style={{ background: 'rgba(255,140,0,0.3)' }}
        />

        {/* Button */}
        <div
          className={`relative w-20 h-20 md:w-24 md:h-24 rounded-full flex items-center justify-center transition-all duration-300 border-4 ${
            listening
              ? 'bg-white border-white/90 shadow-[0_0_60px_rgba(255,140,0,0.6)] scale-105'
              : 'bg-primary border-white/20 shadow-[0_0_30px_rgba(255,140,0,0.3)] hover:shadow-[0_0_40px_rgba(255,140,0,0.4)] hover:scale-105'
          } active:scale-95`}
        >
          <span
            className={`material-symbols-outlined text-3xl md:text-4xl transition-colors ${
              listening ? 'text-primary' : 'text-on-primary'
            }`}
          >
            {listening ? 'mic_external_on' : 'mic'}
          </span>
        </div>
      </button>

      {/* Label */}
      <p
        className={`mt-4 font-label-md font-bold tracking-widest text-center transition-colors ${
          listening ? 'text-white' : 'text-primary'
        }`}
      >
        {listening ? `LISTENING · ${formatTime(duration)}` : 'TAP TO SPEAK'}
      </p>

      {/* Waveform mini-indicator */}
      {listening && (
        <div className="flex items-center gap-[3px] h-4 mt-2">
          {[3, 5, 2, 7, 4, 6, 3].map((h, i) => (
            <div
              key={i}
              className="w-[3px] bg-primary rounded-full animate-pulse"
              style={{
                height: `${h * 3}px`,
                animationDelay: `${i * 0.15}s`,
                animationDuration: '0.6s',
              }}
            />
          ))}
        </div>
      )}
    </div>
  )
}
