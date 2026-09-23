import { motion } from 'framer-motion'
import GlassCard from './ui/GlassCard'

interface SessionItem {
  title: string
  type: string
  time: string
  score: number
  xp: number
  color: 'primary' | 'tertiary' | 'secondary'
}

interface Props {
  sessions: SessionItem[]
}

const colorMap = {
  primary: {
    bg: 'bg-primary/10',
    text: 'text-primary',
    xp: 'text-primary',
  },
  tertiary: {
    bg: 'bg-tertiary/10',
    text: 'text-tertiary',
    xp: 'text-tertiary',
  },
  secondary: {
    bg: 'bg-secondary/10',
    text: 'text-secondary',
    xp: 'text-secondary',
  },
}

export default function RecentSessions({ sessions }: Props) {
  return (
    <GlassCard className="p-8 h-96 overflow-hidden flex flex-col">
      <h3 className="font-headline-lg text-xl text-on-surface mb-6">
        Recent Sessions
      </h3>
      <div className="space-y-6 overflow-y-auto pr-2 custom-scrollbar">
        {sessions.map((session, i) => {
          const c = colorMap[session.color]
          return (
            <motion.div
              key={session.title}
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.2 + i * 0.1 }}
              className="flex items-start gap-4 p-4 rounded-lg bg-surface-container-low border border-outline-variant/30"
            >
              <div className={`p-2 rounded-lg ${c.bg}`}>
                <span className={`material-symbols-outlined ${c.text}`}>
                  {session.type}
                </span>
              </div>
              <div className="flex-grow">
                <p className="font-label-md text-on-surface">
                  {session.title}
                </p>
                <p className="text-[12px] text-on-surface-variant">
                  {session.time} &bull; {session.score}% Score
                </p>
              </div>
              <div className={`${c.xp} font-bold text-sm`}>+{session.xp} XP</div>
            </motion.div>
          )
        })}
      </div>
    </GlassCard>
  )
}
