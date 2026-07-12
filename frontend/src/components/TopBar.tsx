import { motion } from 'framer-motion'

export default function TopBar() {
  return (
    <motion.header
      initial={{ y: -64, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.3, delay: 0.1 }}
      className="fixed top-0 right-0 left-20 md:left-64 h-16 flex justify-between items-center px-container-padding-dt z-40 bg-surface/80 backdrop-blur-xl border-b border-outline-variant"
    >
      <div className="flex items-center gap-4">
        <img src="/logo.svg" alt="Inglês Coach RMV" className="h-9 w-auto" />
        <div className="hidden md:flex items-center gap-2 px-3 py-1 bg-surface-container-high rounded-full border border-outline-variant">
          <motion.span
            animate={{ opacity: [1, 0.4, 1] }}
            transition={{ duration: 2, repeat: Infinity }}
            className="w-2 h-2 rounded-full bg-primary shadow-[0_0_10px_rgba(255,140,0,0.6)]"
          />
          <span className="text-[10px] font-bold tracking-widest text-primary uppercase">
            AI Systems Live
          </span>
        </div>
      </div>
      <div className="flex items-center gap-6">
        <button className="material-symbols-outlined text-on-surface-variant hover:text-primary transition-colors">
          notifications
        </button>
        <button className="material-symbols-outlined text-on-surface-variant hover:text-primary transition-colors">
          settings
        </button>
      </div>
    </motion.header>
  )
}
