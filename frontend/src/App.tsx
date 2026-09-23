import { lazy, Suspense, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import ErrorBoundary from './components/ErrorBoundary'
import Sidebar from './components/Sidebar'
import TopBar from './components/TopBar'
import FAB from './components/FAB'

const Dashboard = lazy(() => import('./pages/Dashboard'))
const Interview = lazy(() => import('./pages/Interview'))
const Writing = lazy(() => import('./pages/Writing'))
const Settings = lazy(() => import('./pages/Settings'))
const Logs = lazy(() => import('./pages/Logs'))

type Page = 'dashboard' | 'interview' | 'writing' | 'settings' | 'logs'

function LoadingFallback() {
  return (
    <div className="flex items-center justify-center min-h-screen">
      <motion.div
        animate={{ rotate: 360 }}
        transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
        className="w-10 h-10 border-2 border-primary border-t-transparent rounded-full"
      />
    </div>
  )
}

export default function App() {
  const [currentPage, setCurrentPage] = useState<Page>('dashboard')

  const renderPage = () => {
    switch (currentPage) {
      case 'dashboard':
        return (
          <main className="ml-20 md:ml-64 mt-16 p-container-padding-mb md:p-container-padding-dt min-h-screen relative">
            <div className="fixed inset-0 pointer-events-none opacity-20" />
            <Suspense fallback={<LoadingFallback />}>
              <div className="relative z-10">
                <Dashboard onNavigate={setCurrentPage} />
              </div>
            </Suspense>
          </main>
        )
      case 'interview':
        return (
          <main className="ml-20 md:ml-64 min-h-screen relative">
            <Suspense fallback={<LoadingFallback />}>
              <Interview />
            </Suspense>
          </main>
        )
      case 'writing':
        return (
          <Suspense fallback={<LoadingFallback />}>
            <Writing />
          </Suspense>
        )
      case 'settings':
        return (
          <Suspense fallback={<LoadingFallback />}>
            <Settings />
          </Suspense>
        )
      case 'logs':
        return (
          <Suspense fallback={<LoadingFallback />}>
            <Logs />
          </Suspense>
        )
      default:
        return null
    }
  }

  return (
    <ErrorBoundary>
      <div className="bg-background text-on-background min-h-screen">
        <Sidebar currentPage={currentPage} onNavigate={setCurrentPage} />

        {currentPage !== 'interview' && <TopBar />}

        <AnimatePresence mode="wait">
          <motion.div
            key={currentPage}
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -20 }}
            transition={{ duration: 0.2 }}
          >
            {renderPage()}
          </motion.div>
        </AnimatePresence>

        {currentPage === 'dashboard' && <FAB />}
      </div>
    </ErrorBoundary>
  )
}
