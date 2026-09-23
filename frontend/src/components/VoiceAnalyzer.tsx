import { useState } from 'react'
import { motion } from 'framer-motion'
import GlassCard from './ui/GlassCard'

interface Props {
  onStartPractice: () => void
}

const bars = [
  { delay: 0.1, height: 15 },
  { delay: 0.3, height: 45 },
  { delay: 0.5, height: 30 },
  { delay: 0.2, height: 60 },
  { delay: 0.4, height: 25 },
  { delay: 0.1, height: 80 },
  { delay: 0.6, height: 40 },
  { delay: 0.3, height: 20 },
]

export default function VoiceAnalyzer({ onStartPractice }: Props) {
  const [listening, setListening] = useState(false)

  const toggleListening = () => {
    setListening((prev) => !prev)
  }

  return (
    <GlassCard className="p-8 h-96 relative flex flex-col items-center justify-center overflow-hidden">
      {/* Decorative glow */}
      <div className="absolute -bottom-10 -right-10 w-48 h-48 bg-primary/10 blur-[80px] rounded-full" />

      <div className="text-center z-10">
        <h3 className="font-headline-lg text-xl text-on-surface mb-2">
          Voice Analyzer
        </h3>
        <p className="font-label-sm text-on-surface-variant mb-12 max-w-xs">
          Open a full voice interview to practice with the AI coach
        </p>

        {/* Waveform */}
        <div className="flex items-center justify-center gap-1.5 h-32">
          {bars.map((bar, i) => (
            <motion.div
              key={i}
              animate={
                listening
                  ? {
                      height: [
                        bar.height,
                        Math.min(bar.height * 2, 100),
                        bar.height,
                      ],
                      transition: {
                        duration: 0.4,
                        repeat: Infinity,
                        delay: bar.delay,
                        ease: 'easeInOut',
                      },
                    }
                  : {
                      height: bar.height,
                      transition: { duration: 0.3 },
                    }
              }
              className="w-1.5 bg-primary rounded-full"
              style={{ height: bar.height }}
            />
          ))}
        </div>

        {/* Mic Button */}
        <motion.button
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.9 }}
          onClick={() => {
            toggleListening()
            onStartPractice()
          }}
          aria-label="Open voice interview"
          className={`mt-12 w-16 h-16 rounded-full border-4 border-white/10 flex items-center justify-center transition-colors mx-auto ${
            listening
              ? 'bg-white text-primary active-glow'
              : 'bg-primary text-on-primary-container'
          }`}
        >
          <span
            className="material-symbols-outlined text-3xl"
            style={{ fontVariationSettings: "'FILL' 1" }}
          >
            mic
          </span>
        </motion.button>
      </div>
    </GlassCard>
  )
}
