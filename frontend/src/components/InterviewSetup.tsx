import { useState } from 'react'
import { motion } from 'framer-motion'

interface SetupData {
  jobTitle: string
  jobDescription: string
  summary: string
  experience: string
  skills: string
}

interface Props {
  onStart: (data: SetupData) => Promise<void>
  loading?: boolean
  micError?: string | null
}

export default function InterviewSetup({ onStart, loading, micError }: Props) {
  const [data, setData] = useState<SetupData>({
    jobTitle: 'Senior Python Developer',
    jobDescription:
      'FastAPI, PostgreSQL, cloud infrastructure, REST APIs, microservices, team leadership',
    summary: 'Software developer with 3 years of experience building APIs and cloud services',
    experience:
      'Built REST APIs with FastAPI, deployed on AWS with Docker, managed PostgreSQL databases',
    skills: 'Python, FastAPI, PostgreSQL, AWS, Docker, Redis, AsyncPG, pytest',
  })

  const handleChange = (field: keyof SetupData, value: string) => {
    setData((prev) => ({ ...prev, [field]: value }))
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="w-full max-w-2xl mx-auto"
    >
      <div className="glass-card rounded-xl p-8 border-t border-white/5">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 bg-primary/10 rounded-lg flex items-center justify-center">
            <span className="material-symbols-outlined text-primary">assignment</span>
          </div>
          <div>
            <h2 className="font-headline-lg text-xl text-on-surface">
              Interview Setup
            </h2>
            <p className="text-sm text-on-surface-variant">
              Fill in the details so the AI Coach can personalize the questions
            </p>
          </div>
        </div>

        <div className="space-y-5">
          {/* Job Title */}
          <div>
            <label className="block font-label-sm text-on-surface-variant mb-1.5 tracking-wider">
              JOB TITLE
            </label>
            <input
              value={data.jobTitle}
              onChange={(e) => handleChange('jobTitle', e.target.value)}
              placeholder="e.g. Senior Python Developer"
              className="w-full bg-surface-container-lowest border border-outline-variant rounded-xl px-4 py-3 text-on-surface text-sm focus:border-primary focus:ring-1 focus:ring-primary/30 outline-none transition-all"
            />
          </div>

          {/* Job Description */}
          <div>
            <label className="block font-label-sm text-on-surface-variant mb-1.5 tracking-wider">
              JOB DESCRIPTION / REQUIREMENTS
            </label>
            <textarea
              value={data.jobDescription}
              onChange={(e) => handleChange('jobDescription', e.target.value)}
              placeholder="Describe the role, key requirements, and responsibilities"
              rows={3}
              className="w-full bg-surface-container-lowest border border-outline-variant rounded-xl px-4 py-3 text-on-surface text-sm focus:border-primary focus:ring-1 focus:ring-primary/30 outline-none transition-all resize-none"
            />
          </div>

          {/* Professional Summary */}
          <div>
            <label className="block font-label-sm text-on-surface-variant mb-1.5 tracking-wider">
              PROFESSIONAL SUMMARY
            </label>
            <textarea
              value={data.summary}
              onChange={(e) => handleChange('summary', e.target.value)}
              placeholder="Brief summary of who you are professionally"
              rows={2}
              className="w-full bg-surface-container-lowest border border-outline-variant rounded-xl px-4 py-3 text-on-surface text-sm focus:border-primary focus:ring-1 focus:ring-primary/30 outline-none transition-all resize-none"
            />
          </div>

          {/* Experience */}
          <div>
            <label className="block font-label-sm text-on-surface-variant mb-1.5 tracking-wider">
              EXPERIENCE
            </label>
            <textarea
              value={data.experience}
              onChange={(e) => handleChange('experience', e.target.value)}
              placeholder="Your relevant work experience and achievements"
              rows={2}
              className="w-full bg-surface-container-lowest border border-outline-variant rounded-xl px-4 py-3 text-on-surface text-sm focus:border-primary focus:ring-1 focus:ring-primary/30 outline-none transition-all resize-none"
            />
          </div>

          {/* Skills */}
          <div>
            <label className="block font-label-sm text-on-surface-variant mb-1.5 tracking-wider">
              SKILLS
            </label>
            <input
              value={data.skills}
              onChange={(e) => handleChange('skills', e.target.value)}
              placeholder="e.g. Python, FastAPI, PostgreSQL, AWS"
              className="w-full bg-surface-container-lowest border border-outline-variant rounded-xl px-4 py-3 text-on-surface text-sm focus:border-primary focus:ring-1 focus:ring-primary/30 outline-none transition-all"
            />
          </div>
        </div>

        {micError && (
          <div className="mt-4 p-3 bg-red-500/10 border border-red-500/30 rounded-xl text-red-400 text-xs text-center">
            <span className="material-symbols-outlined text-sm align-middle mr-1">mic_off</span>
            {micError}
          </div>
        )}

        <motion.button
          whileHover={{ scale: 1.01 }}
          whileTap={{ scale: 0.99 }}
          onClick={() => onStart(data)}
          disabled={loading}
          className="mt-6 w-full bg-primary-container hover:bg-primary text-on-primary-container font-bold py-3.5 rounded-xl transition-all orange-glow disabled:opacity-50 flex items-center justify-center gap-2"
        >
          {loading ? (
            <>
              <div className="w-5 h-5 border-2 border-on-primary-container border-t-transparent rounded-full animate-spin" />
              Starting Interview...
            </>
          ) : (
            <>
              <span className="material-symbols-outlined">bolt</span>
              Start Interview
            </>
          )}
        </motion.button>
      </div>
    </motion.div>
  )
}
