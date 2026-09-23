import { useEffect, useState } from 'react'
import {
  getLlmConfig,
  listModels,
  resetLlmConfig,
  updateLlmConfig,
  type LLMConfig,
  type ModelInfo,
} from '../api/client'

export default function Settings() {
  const [config, setConfig] = useState<LLMConfig>({ provider: '', api_url: '', api_key: '', model: '' })
  const [provider, setProvider] = useState('')
  const [apiUrl, setApiUrl] = useState('')
  const [apiKey, setApiKey] = useState('')
  const [model, setModel] = useState('')
  const [models, setModels] = useState<ModelInfo[]>([])
  const [saving, setSaving] = useState(false)
  const [loadingModels, setLoadingModels] = useState(false)
  const [message, setMessage] = useState('')

  useEffect(() => {
    getLlmConfig()
      .then((current) => {
        setConfig(current)
        setProvider(current.provider)
        setApiUrl(current.api_url)
        setModel(current.model)
      })
      .catch(() => setMessage('Could not load the LLM configuration. Is the backend running?'))
  }, [])

  const handleSave = async () => {
    setSaving(true)
    setMessage('')
    try {
      await updateLlmConfig({
        provider,
        api_url: apiUrl,
        api_key: apiKey,
        model,
      })
      setMessage('LLM config saved successfully')
    } catch {
      setMessage('Failed to save config')
    } finally {
      setSaving(false)
    }
  }

  const handleReset = async () => {
    setMessage('')
    try {
      const current = await resetLlmConfig()
      setProvider(current.provider)
      setApiUrl(current.api_url)
      setModel(current.model)
      setApiKey('')
      setMessage('LLM config reset to defaults')
    } catch {
      setMessage('Failed to reset config')
    }
  }

  const handleListModels = async () => {
    setLoadingModels(true)
    setMessage('')
    try {
      setModels(await listModels(apiUrl, apiKey || undefined))
      if (models.length === 0) setMessage('No models returned by the provider')
    } catch {
      setMessage('Could not list models from the provider URL')
    } finally {
      setLoadingModels(false)
    }
  }

  return (
    <main className="ml-20 md:ml-64 mt-16 p-6 min-h-screen">
      <div className="max-w-2xl space-y-5">
        <div>
          <p className="text-xs font-bold tracking-widest text-primary uppercase">Settings</p>
          <h2 className="text-xl font-bold text-on-surface mt-1">LLM Provider</h2>
          <p className="text-sm text-on-surface-variant mt-1">
            Active model: <span className="font-semibold">{config.model || '—'}</span>
          </p>
        </div>

        <div>
          <label className="label">PROVIDER</label>
          <input value={provider} onChange={(e) => setProvider(e.target.value)} className="input" placeholder="nvidia | local | openai | custom" />
        </div>
        <div>
          <label className="label">API URL</label>
          <input value={apiUrl} onChange={(e) => setApiUrl(e.target.value)} className="input" placeholder="https://integrate.api.nvidia.com/v1" />
        </div>
        <div>
          <label className="label">API KEY</label>
          <input value={apiKey} onChange={(e) => setApiKey(e.target.value)} type="password" className="input" placeholder="Leave empty to keep the saved key" />
        </div>
        <div>
          <label className="label">MODEL</label>
          <input value={model} onChange={(e) => setModel(e.target.value)} className="input" placeholder="openai/gpt-oss-20b" />
        </div>

        <div className="flex flex-wrap gap-3">
          <button type="button" onClick={handleSave} disabled={saving} className="px-4 py-2 rounded-xl bg-primary text-white font-semibold disabled:opacity-50">
            {saving ? 'Saving...' : 'Save'}
          </button>
          <button type="button" onClick={handleListModels} disabled={loadingModels} className="px-4 py-2 rounded-xl border border-outline-variant font-semibold">
            {loadingModels ? 'Loading...' : 'List models'}
          </button>
          <button type="button" onClick={handleReset} className="px-4 py-2 font-semibold text-primary hover:underline">
            Reset to defaults
          </button>
        </div>

        {models.length > 0 && (
          <div className="rounded-xl border border-outline-variant p-4">
            <p className="text-xs font-bold tracking-widest uppercase text-on-surface-variant mb-2">Available models</p>
            <ul className="text-sm space-y-1 max-h-48 overflow-auto">
              {models.map((item) => (
                <li key={item.id}>
                  <button type="button" onClick={() => setModel(item.id)} className="hover:underline font-mono text-xs">
                    {item.id}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}

        {message && <p className="text-sm text-on-surface-variant">{message}</p>}
      </div>
    </main>
  )
}
