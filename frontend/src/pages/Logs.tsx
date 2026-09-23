import { useState } from 'react'
import { analyzeLogs, getLogs } from '../api/client'

export default function Logs() {
  const [lines, setLines] = useState<string[]>([])
  const [analysis, setAnalysis] = useState('')
  const [loading, setLoading] = useState(false)
  const [analyzing, setAnalyzing] = useState(false)
  const [message, setMessage] = useState('')

  const handleRefresh = async () => {
    setLoading(true)
    setMessage('')
    try {
      const response = await getLogs(300)
      setLines(response.lines)
    } catch {
      setMessage('Could not load logs. Is the backend running?')
    } finally {
      setLoading(false)
    }
  }

  const handleAnalyze = async () => {
    setAnalyzing(true)
    setMessage('')
    try {
      const response = await analyzeLogs(300)
      setAnalysis(response.analysis)
    } catch {
      setMessage('AI analysis needs an available model.')
    } finally {
      setAnalyzing(false)
    }
  }

  return (
    <main className="ml-20 md:ml-64 mt-16 p-6 min-h-screen">
      <div className="max-w-4xl space-y-5">
        <div className="flex items-end justify-between gap-3">
          <div>
            <p className="text-xs font-bold tracking-widest text-primary uppercase">Interview Logs</p>
            <h2 className="text-xl font-bold text-on-surface mt-1">Live backend log</h2>
          </div>
          <div className="flex gap-3">
            <button type="button" onClick={handleRefresh} disabled={loading} className="px-4 py-2 rounded-xl border border-outline-variant font-semibold disabled:opacity-50">
              {loading ? 'Loading...' : 'Refresh'}
            </button>
            <button type="button" onClick={handleAnalyze} disabled={analyzing} className="px-4 py-2 rounded-xl bg-primary text-white font-semibold disabled:opacity-50">
              {analyzing ? 'Analyzing...' : 'Analyze with AI'}
            </button>
          </div>
        </div>

        {message && <p className="text-sm text-on-surface-variant">{message}</p>}

        {analysis && (
          <div className="rounded-xl border border-primary/20 p-4 text-sm whitespace-pre-wrap">{analysis}</div>
        )}

        <pre className="rounded-xl bg-black/60 text-xs p-4 overflow-auto max-h-[60vh] whitespace-pre-wrap">
          {lines.length > 0 ? lines.join('\n') : 'No log lines yet. Click Refresh.'}
        </pre>
      </div>
    </main>
  )
}
