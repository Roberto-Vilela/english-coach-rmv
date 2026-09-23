import { motion } from 'framer-motion'

export default function FAB() {
  return (
    <motion.button
      aria-label="Quick AI Chat"
      initial={{ scale: 0, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      transition={{ type: 'spring', stiffness: 200, delay: 0.8 }}
      whileHover={{ scale: 1.1 }}
      whileTap={{ scale: 0.95 }}
      className="fixed bottom-10 right-10 z-50 w-16 h-16 rounded-full bg-primary-container text-on-primary-container shadow-2xl flex items-center justify-center transition-all orange-glow group"
    >
      <span className="material-symbols-outlined text-3xl">chat</span>
      <div className="absolute right-20 bg-surface-container-high border border-outline-variant px-4 py-2 rounded-lg opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none whitespace-nowrap">
        <span className="font-label-md text-on-surface">Quick AI Chat</span>
      </div>
    </motion.button>
  )
}
