import { motion } from 'framer-motion'
import GlassCard from './ui/GlassCard'

interface WelcomeCardProps {
  onStartChallenge: () => void
}

export default function WelcomeCard({ onStartChallenge }: WelcomeCardProps) {
  return (
    <GlassCard className="lg:col-span-2 p-8 flex flex-col md:flex-row gap-8 items-start relative overflow-hidden group">
      {/* Decorative glow on hover */}
      <div className="absolute -top-20 -right-20 w-40 h-40 bg-primary/5 blur-[60px] rounded-full group-hover:bg-primary/10 transition-all duration-700" />

      {/* Avatar */}
      <motion.div
        initial={{ scale: 0 }}
        animate={{ scale: 1 }}
        transition={{ type: 'spring', stiffness: 200, delay: 0.2 }}
        className="relative w-24 h-24 shrink-0"
      >
        <div className="absolute inset-0 bg-primary/20 rounded-full blur-xl animate-pulse" />
        <div className="w-full h-full rounded-full border-2 border-primary/30 flex items-center justify-center bg-surface-container-low relative z-10">
          <span className="material-symbols-outlined text-4xl text-primary">
            smart_toy
          </span>
        </div>
      </motion.div>

      {/* Content */}
      <div className="space-y-4">
        <motion.h2
          initial={{ opacity: 0, x: -20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.3 }}
          className="font-headline-lg text-headline-lg text-on-surface"
        >
          Ready for your next breakthrough, Alex?
        </motion.h2>
        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.4 }}
          className="font-body-md text-on-surface-variant leading-relaxed"
        >
          "You've shown significant improvement in{' '}
          <span className="text-primary font-bold">Linguistic Precision</span>{' '}
          over the last 48 hours. Today's suggested target:{' '}
          <span className="text-tertiary font-bold">
            Nuance and Tonal Shift
          </span>{' '}
          during formal technical interviews."
        </motion.p>

        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.5 }}
          className="flex items-center gap-4 pt-2"
        >
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.95 }}
            onClick={onStartChallenge}
            className="bg-primary-container hover:bg-primary text-on-primary-container px-6 py-3 rounded-lg font-bold transition-all duration-300 orange-glow flex items-center gap-2"
          >
            <span className="material-symbols-outlined">bolt</span>
            Start Daily Challenge
          </motion.button>
        </motion.div>
      </div>
    </GlassCard>
  )
}
