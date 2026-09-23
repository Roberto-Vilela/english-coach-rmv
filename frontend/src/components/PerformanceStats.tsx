import { motion } from 'framer-motion'
import GlassCard from './ui/GlassCard'

interface Props {
  ranking: number
  speakingAccuracy: number
  writingPrecision: number
}

export default function PerformanceStats({
  ranking,
  speakingAccuracy,
  writingPrecision,
}: Props) {
  const bars = [
    {
      label: 'SPEAKING ACCURACY',
      value: speakingAccuracy,
      color: 'bg-primary',
      textColor: 'text-primary',
    },
    {
      label: 'WRITING PRECISION',
      value: writingPrecision,
      color: 'bg-tertiary',
      textColor: 'text-tertiary',
    },
  ]

  return (
    <GlassCard className="p-6 border-l-4 border-l-primary flex flex-col justify-between">
      <div>
        <h3 className="font-label-md text-primary font-bold mb-4 flex items-center gap-2">
          <span className="material-symbols-outlined text-sm">
            monitoring
          </span>
          CURRENT RANKING
        </h3>
        <motion.div
          initial={{ opacity: 0, scale: 0.5 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ type: 'spring', stiffness: 100, delay: 0.3 }}
          className="flex items-baseline gap-2"
        >
          <span className="font-display-lg text-4xl font-extrabold text-on-surface">
            {ranking}
          </span>
          <span className="font-label-sm text-on-surface-variant">
            /100 (Advanced)
          </span>
        </motion.div>
      </div>

      <div className="space-y-4 mt-6">
        {bars.map((bar, i) => (
          <motion.div
            key={bar.label}
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.4 + i * 0.15 }}
            className="space-y-1"
          >
            <div className="flex justify-between text-[11px] font-bold text-on-surface-variant">
              <span id={`progress-label-${i}`}>{bar.label}</span>
              <span className={bar.textColor}>{bar.value}%</span>
            </div>
            <div
              className="h-1.5 w-full bg-surface-container-highest rounded-full overflow-hidden"
              role="progressbar"
              aria-valuenow={bar.value}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-labelledby={`progress-label-${i}`}
            >
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${bar.value}%` }}
                transition={{ duration: 1, delay: 0.6 + i * 0.15 }}
                className={`h-full rounded-full ${bar.color}`}
              />
            </div>
          </motion.div>
        ))}
      </div>
    </GlassCard>
  )
}
