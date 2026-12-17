import { motion } from 'framer-motion'

type Page = 'dashboard' | 'interview' | 'writing' | 'settings' | 'logs'

interface Props {
  currentPage: Page
  onNavigate: (page: Page) => void
}

const navItems: { id: Page; icon: string; label: string }[] = [
  { id: 'dashboard', icon: 'dashboard', label: 'Dashboard' },
  { id: 'interview', icon: 'mic', label: 'Interview' },
  { id: 'writing', icon: 'edit_note', label: 'Writing' },
  { id: 'logs', icon: 'monitoring', label: 'Logs' },
  { id: 'settings', icon: 'settings', label: 'Settings' },
]

export default function Sidebar({ currentPage, onNavigate }: Props) {
  return (
    <motion.nav
      initial={{ x: -80 }}
      animate={{ x: 0 }}
      transition={{ duration: 0.4, ease: 'easeOut' }}
      className="fixed left-0 top-0 h-screen flex flex-col z-50 bg-surface-container-lowest border-r border-outline-variant w-20 md:w-64 transition-all duration-300"
    >
      {/* Logo */}
      <div className="flex items-center justify-center md:justify-start px-2 md:px-4 h-20">
        <img
          src="/logo-icon.svg"
          alt="Inglês Coach RMV"
          className="h-8 w-auto md:hidden"
        />
        <img
          src="/logo.svg"
          alt="Inglês Coach RMV"
          className="hidden md:block h-10 w-auto"
        />
      </div>

      {/* Nav Items */}
      <div className="flex flex-col gap-2 px-4 mt-4">
        {navItems.map((item) => (
          <button
            key={item.id}
            onClick={() => item.id !== currentPage && onNavigate(item.id)}
            className={`flex items-center gap-4 p-3 rounded-lg font-medium transition-colors duration-200 w-full text-left ${
              currentPage === item.id
                ? 'text-primary font-bold border-r-2 border-primary bg-surface-container-highest'
                : 'text-on-surface-variant hover:bg-surface-container-highest hover:text-primary'
            }`}
          >
            <span className="material-symbols-outlined">{item.icon}</span>
            <span className="hidden md:block font-body-md">{item.label}</span>
          </button>
        ))}
      </div>

      {/* Shutdown */}
      <div className="px-4 mb-2">
        <button
          onClick={() => {
            if (window.confirm('Stop the application?')) {
              fetch('/api/shutdown', { method: 'POST', headers: import.meta.env.VITE_ADMIN_TOKEN ? { 'X-Admin-Token': import.meta.env.VITE_ADMIN_TOKEN } : {} }).catch(() => {})
            }
          }}
          className="flex items-center gap-4 p-3 rounded-lg font-medium transition-colors duration-200 w-full text-left text-error hover:bg-error-container hover:text-on-error-container"
        >
          <span className="material-symbols-outlined">power_settings_new</span>
          <span className="hidden md:block font-body-md">Stop App</span>
        </button>
      </div>

      {/* Profile */}
      <div className="p-4 flex items-center gap-3 border-t border-outline-variant">
        <div className="w-10 h-10 rounded-full bg-primary-container flex items-center justify-center overflow-hidden">
          <span className="material-symbols-outlined text-on-primary-container text-sm">
            person
          </span>
        </div>
        <div className="hidden md:block overflow-hidden">
          <p className="font-label-md text-on-surface font-bold truncate">
            Your workspace
          </p>
          <p className="font-label-sm text-on-surface-variant">
            English practice
          </p>
        </div>
      </div>
    </motion.nav>
  )
}
