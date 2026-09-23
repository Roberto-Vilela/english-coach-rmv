import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { getLlmHealth } from '../api/client'

const POLL_INTERVAL_MS = 15_000

interface Props {
  onNavigate?: (page: string) => void
}

export default function TopBar({ onNavigate }: Props) {
  const [online, setOnline] = useState<boolean | null>(null)
  const [healthStatus, setHealthStatus] = useState('')

  useEffect(() => {
    let cancelled = false

    const check = async () => {
      try {
        const health = await getLlmHealth()
        if (!cancelled) {
          setOnline(health.online)
          setHealthStatus(health.status)
        }
      } catch {
        if (!cancelled) setOnline(false)
      }
    }

    check()
    const intervalId = window.setInterval(check, POLL_INTERVAL_MS)
    return () => {
      cancelled = true
      window.clearInterval(intervalId)
    }
  }, [])

  const statusColor =
    online === null ? 'bg-on-surface-variant' : online ? 'bg-green-500' : 'bg-red-500'
  const statusGlow =
    online === null
      ? 'none'
      : online
      ? '0 0 10px rgba(34,197,94,0.6)'
      : '0 0 10px rgba(239,68,68,0.6)'
  const statusLabel = online === null
    ? 'Checking AI System...'
    : online
    ? 'AI Systems Live'
    : healthStatus === 'unauthorized'
    ? 'AI Key Invalid'
    : 'AI System Offline'
  const statusTextColor = online === null ? 'text-on-surface-variant' : online ? 'text-green-500' : 'text-red-500'

  return (
    <motion.header
      initial={{ y: -64, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.3, delay: 0.1 }}
      className="fixed top-0 right-0 left-20 md:left-64 h-16 flex justify-between items-center px-container-padding-dt z-40 bg-surface/80 backdrop-blur-xl border-b border-outline-variant"
    >
      <div className="flex items-center gap-4">
        <img src="/logo.svg" alt="Inglês Coach RMV" className="h-9 w-auto" />
        <div
          className="hidden md:flex items-center gap-2 px-3 py-1 bg-surface-container-high rounded-full border border-outline-variant"
          title={online === null ? 'Checking LLM provider...' : online ? 'LLM provider is responding' : healthStatus === 'unauthorized' ? 'LLM provider rejected the API key' : 'LLM provider is unavailable'}
        >
          <motion.span
            animate={online ? { opacity: [1, 0.4, 1] } : { opacity: 1 }}
            transition={{ duration: 2, repeat: online ? Infinity : 0 }}
            className={`w-2 h-2 rounded-full ${statusColor}`}
            style={{ boxShadow: statusGlow }}
            aria-hidden="true"
          />
          <span className={`text-[10px] font-bold tracking-widest uppercase ${statusTextColor}`}>
            {statusLabel}
          </span>
        </div>
      </div>
      <div className="flex items-center gap-6">
        <button
          aria-label="Notifications"
          className="material-symbols-outlined text-on-surface-variant hover:text-primary transition-colors"
        >
          notifications
        </button>
        <button
          onClick={() => onNavigate?.('settings')}
          aria-label="Settings"
          className="material-symbols-outlined text-on-surface-variant hover:text-primary transition-colors"
        >
          settings
        </button>
      </div>
    </motion.header>
  )
}
