import WelcomeCard from '../components/WelcomeCard'
import LearningModules from '../components/LearningModules'
import VoiceAnalyzer from '../components/VoiceAnalyzer'

interface Props {
  onNavigate: (page: 'dashboard' | 'interview' | 'writing' | 'settings' | 'logs') => void
}

export default function Dashboard({ onNavigate }: Props) {
  return (
    <div className="max-w-6xl mx-auto space-y-8">
      <WelcomeCard onStartChallenge={() => onNavigate('interview')} />
      <div className="rounded-2xl border border-outline-variant p-6">
        <h3 className="font-semibold">Your practice, your progress</h3>
        <p className="text-sm text-on-surface-variant mt-2">
          No aggregate assessment is available yet. Complete an interview to receive feedback grounded in your answers.
          Speaking fluency and CEFR level are not measured live.
        </p>
      </div>
      <LearningModules />
      <VoiceAnalyzer onStartPractice={() => onNavigate('interview')} />
    </div>
  )
}
