import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import WelcomeCard from '../components/WelcomeCard'
import PerformanceStats from '../components/PerformanceStats'
import LearningModules from '../components/LearningModules'
import RecentSessions from '../components/RecentSessions'
import VoiceAnalyzer from '../components/VoiceAnalyzer'
import { fetchDashboardStats, startInterview } from '../api/client'

interface Props {
  onNavigate: (page: 'dashboard' | 'interview' | 'writing' | 'resumes' | 'activities') => void
}

export default function Dashboard({ onNavigate }: Props) {
  const [stats, setStats] = useState({
    ranking: 92,
    speakingAccuracy: 88,
    writingPrecision: 94,
    sessions: [] as {
      title: string
      type: string
      time: string
      score: number
      xp: number
      color: 'primary' | 'tertiary' | 'secondary'
    }[],
  })

  useEffect(() => {
    fetchDashboardStats().then((data) => {
      setStats({
        ranking: data.current_ranking,
        speakingAccuracy: data.speaking_accuracy,
        writingPrecision: data.writing_precision,
        sessions: data.recent_sessions,
      })
    })
  }, [])

  const handleStartChallenge = () => {
    // Tenta iniciar sessão via API (silenciosamente), depois navega pra Interview
    startInterview({
      user_profile: 'Software dev 3yr Python FastAPI AWS',
      job_rules: 'Senior Python Developer - FastAPI, PostgreSQL, cloud',
    }).catch(() => {})
    onNavigate('interview')
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.3 }}
      className="max-w-6xl mx-auto space-y-12"
    >
      {/* Welcome Header */}
      <motion.section
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="grid grid-cols-1 lg:grid-cols-3 gap-6"
      >
        <WelcomeCard onStartChallenge={handleStartChallenge} />
        <PerformanceStats
          ranking={stats.ranking}
          speakingAccuracy={stats.speakingAccuracy}
          writingPrecision={stats.writingPrecision}
        />
      </motion.section>

      {/* Learning Modules */}
      <LearningModules />

      {/* Bottom Section */}
      <section className="grid grid-cols-1 md:grid-cols-2 gap-8">
        <RecentSessions sessions={stats.sessions} />
        <VoiceAnalyzer />
      </section>
    </motion.div>
  )
}
