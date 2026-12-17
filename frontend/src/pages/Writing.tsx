import { useEffect, useState } from 'react'
import { analyzeWriting, getWritingTemplates, type WritingAnalysis, type WritingTemplate } from '../api/client'

const PRESETS = ['base', 'self_intro', 'project_defense', 'linkedin_about', 'cold_email']

export default function Writing() {
  const [text, setText] = useState('')
  const [promptType, setPromptType] = useState('base')
  const [templates, setTemplates] = useState<WritingTemplate[]>([])
  const [result, setResult] = useState<WritingAnalysis | null>(null)
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')

  useEffect(() => {
    getWritingTemplates()
      .then(setTemplates)
      .catch(() => setTemplates(PRESETS.map((id) => ({ id, label: id, description: '', icon: 'edit_note' }))))
  }, [])

  const handleAnalyze = async () => {
    if (!text.trim()) {
      setMessage('Write or paste a text first.')
      return
    }
    setLoading(true)
    setMessage('')
    setResult(null)
    try {
      setResult(await analyzeWriting({ text, prompt_type: promptType }))
    } catch {
      setMessage('The analysis could not be completed. Your text is preserved. Check the model in Settings and try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="ml-20 md:ml-64 mt-16 p-6 min-h-screen">
      <div className="max-w-4xl space-y-5">
        <div>
          <p className="text-xs font-bold tracking-widest text-primary uppercase">Writing Coach</p>
          <h2 className="text-xl font-bold text-on-surface mt-1">Improve your professional English</h2>
        </div>

        <div className="flex flex-wrap gap-2">
          {templates.map((template) => (
            <button
              key={template.id}
              type="button"
              onClick={() => setPromptType(template.id)}
              className={`px-3 py-2 rounded-xl border text-xs font-semibold ${promptType === template.id ? 'bg-primary/15 border-primary' : 'border-outline-variant'}`}
              title={template.description}
            >
              {template.label}
            </button>
          ))}
        </div>

        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={10}
          className="input resize-y w-full"
          placeholder="Paste your self-introduction, project defense, LinkedIn about, or cold email..."
        />

        <div>
          <button
            type="button"
            onClick={handleAnalyze}
            disabled={loading}
            className="px-4 py-2 rounded-xl bg-primary text-white font-semibold disabled:opacity-50"
          >
            {loading ? 'Analyzing...' : 'Analyze'}
          </button>
        </div>

        {message && <p className="text-sm text-on-surface-variant">{message}</p>}

        {result && (
          <div className="space-y-4 text-sm">
            <p className="text-on-surface-variant">{result.summary} <span className="font-bold text-on-surface">Score: {result.overall_score}</span></p>
            <div className="grid gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-outline-variant p-4">
                <p className="text-xs font-bold uppercase tracking-widest mb-2">Corrected</p>
                <p className="whitespace-pre-wrap">{result.corrected_text}</p>
              </div>
              <div className="rounded-xl border border-primary/20 p-4">
                <p className="text-xs font-bold uppercase tracking-widest mb-2">Improved</p>
                <p className="whitespace-pre-wrap">{result.improved_text}</p>
              </div>
            </div>
            {result.corrections.length > 0 && (
              <ul className="space-y-2">
                {result.corrections.map((correction, index) => (
                  <li key={index} className="rounded-xl border border-outline-variant p-3">
                    <span className="text-xs font-bold uppercase text-primary">{correction.type}</span>
                    <p className="mt-1"><s>{correction.original}</s> → <b>{correction.corrected}</b></p>
                    <p className="text-on-surface-variant mt-1">{correction.explanation}</p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </main>
  )
}
