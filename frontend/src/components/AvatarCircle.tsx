interface Props {
  type: 'ai' | 'user'
  name: string
  imageUrl?: string
  speaking?: boolean
}

export default function AvatarCircle({
  type,
  name,
  imageUrl,
  speaking = false,
}: Props) {
  const isAI = type === 'ai'

  return (
    <div className="flex flex-col items-center gap-2 shrink-0">
      <div className="relative">
        {/* Glow when speaking */}
        {speaking && (
          <div className="absolute inset-0 bg-primary/20 rounded-full blur-2xl animate-pulse-ring opacity-60" />
        )}

        {/* Ping ring */}
        {speaking && (
          <div className="absolute -inset-2 border-2 border-primary rounded-full animate-ping opacity-20" />
        )}

        {/* Avatar */}
        <div
          className={`relative w-20 h-20 md:w-28 md:h-28 rounded-full border-[3px] p-[2px] ${
            isAI
              ? 'border-primary ring-4 ring-primary/10 bg-surface'
              : 'border-outline/40 ring-4 ring-white/5 bg-surface'
          }`}
        >
          <div
            className={`w-full h-full rounded-full flex items-center justify-center overflow-hidden ${
              isAI ? 'bg-surface-container-highest' : ''
            }`}
          >
            {imageUrl ? (
              <img
                src={imageUrl}
                alt={name}
                className="w-full h-full rounded-full object-cover grayscale hover:grayscale-0 transition-all duration-500"
              />
            ) : (
              <span className={`material-symbols-outlined text-3xl md:text-4xl ${isAI ? 'text-primary' : 'text-on-surface-variant'}`}>
                {isAI ? 'smart_toy' : 'mic'}
              </span>
            )}
          </div>
        </div>
      </div>

      <span
        className={`font-label-md font-bold tracking-wide ${
          isAI ? 'text-primary' : 'text-on-surface-variant'
        }`}
      >
        {name}
      </span>
    </div>
  )
}
