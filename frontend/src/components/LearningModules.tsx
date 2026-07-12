import { motion } from 'framer-motion'
import GlassCard from './ui/GlassCard'

const modules = [
  {
    title: 'AI Mock Interview',
    description:
      'Refine your response structure under high-pressure simulated scenarios with real-time feedback.',
    icon: 'mic',
    color: 'primary',
    badge: 'Level: Expert',
    badgeBg: 'bg-primary/10',
    badgeText: 'text-primary-fixed-dim',
    hoverBorder: 'hover:border-primary/40',
    iconBg: 'bg-primary/10',
    iconColor: 'text-primary',
    hoverIconBg: 'group-hover:bg-primary/20',
    btnHoverBg: 'hover:bg-primary',
    btnHoverText: 'hover:text-on-primary-container',
  },
  {
    title: 'Professional Writing',
    description:
      'Technical documentation, executive emails, and whitepaper drafting exercises.',
    icon: 'edit_note',
    color: 'tertiary',
    badge: '3 New Prompts',
    badgeBg: 'bg-tertiary/10',
    badgeText: 'text-tertiary-fixed-dim',
    hoverBorder: 'hover:border-tertiary/40',
    iconBg: 'bg-tertiary/10',
    iconColor: 'text-tertiary',
    hoverIconBg: 'group-hover:bg-tertiary/20',
    btnHoverBg: 'hover:bg-tertiary',
    btnHoverText: 'hover:text-on-tertiary',
  },
  {
    title: 'Linguistic Drills',
    description:
      'Interactive sessions focused on idiom mastery, rapid vocabulary expansion, and accent reduction.',
    icon: 'local_activity',
    color: 'secondary',
    badge: 'Daily Refresh',
    badgeBg: 'bg-secondary/10',
    badgeText: 'text-secondary',
    hoverBorder: 'hover:border-primary/40',
    iconBg: 'bg-secondary/10',
    iconColor: 'text-secondary',
    hoverIconBg: 'group-hover:bg-secondary/20',
    btnHoverBg: 'hover:bg-secondary',
    btnHoverText: 'hover:text-on-surface',
  },
]

const container = {
  hidden: {},
  show: {
    transition: { staggerChildren: 0.15 },
  },
}

const item = {
  hidden: { opacity: 0, y: 30 },
  show: { opacity: 1, y: 0 },
}

export default function LearningModules() {
  return (
    <section>
      <div className="flex items-center justify-between mb-8">
        <h3 className="font-headline-lg text-headline-lg text-on-surface">
          Learning Modules
        </h3>
        <div className="h-[1px] flex-grow mx-8 bg-gradient-to-r from-outline-variant to-transparent opacity-50" />
      </div>

      <motion.div
        variants={container}
        initial="hidden"
        animate="show"
        className="grid grid-cols-1 md:grid-cols-3 gap-8"
      >
        {modules.map((mod) => (
          <motion.div key={mod.title} variants={item}>
            <GlassCard
              className={`p-8 group flex flex-col h-full border-t border-white/5 ${mod.hoverBorder}`}
            >
              <div
                className={`w-12 h-12 ${mod.iconBg} rounded-lg flex items-center justify-center mb-6 ${mod.hoverIconBg} transition-colors`}
              >
                <span
                  className={`material-symbols-outlined ${mod.iconColor} text-3xl`}
                  style={{ fontVariationSettings: "'FILL' 1" }}
                >
                  {mod.icon}
                </span>
              </div>

              <h4 className="font-headline-lg text-2xl text-on-surface mb-3">
                {mod.title}
              </h4>
              <p className="font-body-md text-on-surface-variant mb-8 flex-grow">
                {mod.description}
              </p>

              <div className="flex items-center justify-between">
                <span
                  className={`font-label-sm ${mod.badgeText} ${mod.badgeBg} px-3 py-1 rounded-full`}
                >
                  {mod.badge}
                </span>
                <motion.button
                  whileHover={{ scale: 1.1 }}
                  whileTap={{ scale: 0.9 }}
                  className={`w-10 h-10 rounded-full border border-outline-variant flex items-center justify-center text-on-surface-variant ${mod.btnHoverBg} ${mod.btnHoverText} hover:border-transparent transition-all`}
                >
                  <span className="material-symbols-outlined">
                    arrow_forward
                  </span>
                </motion.button>
              </div>
            </GlassCard>
          </motion.div>
        ))}
      </motion.div>
    </section>
  )
}
