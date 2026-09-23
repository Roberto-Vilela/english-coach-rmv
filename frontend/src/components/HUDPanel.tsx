interface Props {
  listening?: boolean
  onEndSession?: () => void
}

export default function HUDPanel({ listening, onEndSession }: Props) {
  return (
    <div className="w-full max-w-3xl grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
      {/* Metrics */}
      <div className="hud-border p-4 rounded-2xl flex items-center justify-around">
        <div className="text-center">
          <p className="text-[10px] font-bold text-on-surface-variant tracking-widest mb-1">
            FLUENCY
          </p>
          <div className="flex items-baseline justify-center gap-1">
            <span className="text-xl font-bold text-on-surface">84</span>
            <span className="text-primary text-[10px] font-bold">+2.4%</span>
          </div>
        </div>
        <div className="w-px h-8 bg-outline-variant/30" />
        <div className="text-center">
          <p className="text-[10px] font-bold text-on-surface-variant tracking-widest mb-1">
            VOCAB
          </p>
          <div className="flex items-baseline justify-center gap-1">
            <span className="text-xl font-bold text-on-surface">B2+</span>
            <span className="text-on-surface-variant text-[10px]">ADV</span>
          </div>
        </div>
      </div>

      {/* Controls */}
      <div className="hud-border p-3 rounded-2xl flex items-center justify-center gap-4">
        <button
          type="button"
          disabled
          aria-label="Microphone control unavailable"
          title="Microphone is controlled automatically by the voice interview"
          className={`w-10 h-10 rounded-xl flex items-center justify-center transition-all ${
            listening
              ? 'text-error bg-error/10'
              : 'text-on-surface-variant/50 cursor-not-allowed'
          }`}
        >
          <span className="material-symbols-outlined text-xl">mic_off</span>
        </button>
        <button
          onClick={onEndSession}
          className="px-5 py-2 bg-error-container/20 border border-error/30 text-error font-bold rounded-xl hover:bg-error hover:text-on-error transition-all tracking-wider text-xs"
        >
          END SESSION
        </button>
        <button
          type="button"
          disabled
          aria-label="Voice settings unavailable"
          title="Voice settings are not available during this session"
          className="w-10 h-10 rounded-xl flex items-center justify-center text-on-surface-variant/50 cursor-not-allowed transition-all"
        >
          <span className="material-symbols-outlined text-xl">settings_voice</span>
        </button>
      </div>

      {/* Insights */}
      <div className="hud-border p-4 rounded-2xl flex items-center justify-center gap-2 flex-wrap">
        <span className="px-2 py-[3px] bg-primary/10 border border-primary/20 text-primary text-[9px] rounded font-bold uppercase tracking-wider">
          Strong Structure
        </span>
        <span className="px-2 py-[3px] bg-white/5 border border-white/10 text-on-surface-variant text-[9px] rounded uppercase tracking-wider opacity-60">
          Watch 'Um's
        </span>
      </div>
    </div>
  )
}
