const BARS = Array.from({ length: 30 }, (_, index) => index)

export default function AudioVisualizer() {
  return (
    <div className="flex-1 h-48 md:h-72 min-h-[180px] flex items-center justify-center gap-1.5 px-2" aria-label="Audio visualizer">
      {BARS.map((bar) => (
        <span
          key={bar}
          className="w-1.5 rounded-full bg-primary-container/80 orange-glow animate-audio-bar"
          style={{ animationDelay: `${bar * 45}ms`, height: `${18 + ((bar * 17) % 62)}%` }}
        />
      ))}
    </div>
  )
}
