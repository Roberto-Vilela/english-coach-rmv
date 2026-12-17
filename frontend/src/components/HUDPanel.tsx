interface Props {
  listening?: boolean
  ending?: boolean
  onEndSession?: () => void
}

export default function HUDPanel({ listening, ending, onEndSession }: Props) {
  return (
    <div className="w-full max-w-3xl rounded-2xl border border-outline-variant p-4 flex flex-wrap items-center justify-between gap-4 mb-8">
      <div>
        <p className="text-sm font-semibold">{listening ? 'Microphone listening' : 'Interview in progress'}</p>
        <p className="text-xs text-on-surface-variant">Feedback is based on your answers. Your report appears when the session ends.</p>
      </div>
      <button type="button" onClick={onEndSession} disabled={ending}
        className="px-5 py-2 border border-error/30 text-error font-bold rounded-xl disabled:opacity-50">
        {ending ? 'Finishing...' : 'Finish and view report'}
      </button>
    </div>
  )
}
