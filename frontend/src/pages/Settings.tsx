import { useEffect, useState } from 'react'
import {
  getLlmConfig,
  getChatGPTConnection,
  connectChatGPT,
  disconnectChatGPT,
  type ChatGPTConnection,
  checkModelReadiness,
  listModels,
  resetLlmConfig,
  updateLlmConfig,
  type LLMConfig,
  type ModelInfo,
} from '../api/client'

const PROVIDER_PRESETS = [
  { id: 'nvidia', label: 'NVIDIA', apiUrl: 'https://integrate.api.nvidia.com/v1' },
  { id: 'local', label: 'Local', apiUrl: 'http://127.0.0.1:41733/v1' },
  { id: 'openai', label: 'OpenAI', apiUrl: 'https://api.openai.com/v1' },
  { id: 'gemini', label: 'Google Gemini', apiUrl: 'https://generativelanguage.googleapis.com/v1beta' },
  { id: 'chatgpt', label: 'ChatGPT account', apiUrl: 'https://api.openai.com/v1' },
  { id: 'opencode', label: 'OpenCode', apiUrl: 'http://127.0.0.1:4096' },
  { id: 'custom', label: 'Custom', apiUrl: '' },
] as const

function presetFor(provider: string, apiUrl: string): string {
  const byProvider = PROVIDER_PRESETS.find((preset) => preset.id === provider)
  if (byProvider) return byProvider.id
  const byUrl = PROVIDER_PRESETS.find((preset) => preset.apiUrl !== '' && preset.apiUrl === apiUrl)
  return byUrl ? byUrl.id : 'custom'
}

export default function Settings() {
  const [config, setConfig] = useState<LLMConfig>({ provider: '', api_url: '', api_key: '', model: '' })
  const [provider, setProvider] = useState('')
  const [apiUrl, setApiUrl] = useState('')
  const [apiKey, setApiKey] = useState('')
  const [model, setModel] = useState('')
  const [models, setModels] = useState<ModelInfo[]>([])
  const [connection, setConnection] = useState<ChatGPTConnection | null>(null)
  const [connecting, setConnecting] = useState(false)
  const [authUrl, setAuthUrl] = useState('')
  const [checking, setChecking] = useState(false)
  const [saving, setSaving] = useState(false)
  const [loadingModels, setLoadingModels] = useState(false)
  const [message, setMessage] = useState('')
  const activePreset = presetFor(provider, apiUrl)

  const selectPreset = (id: string) => {
    const preset = PROVIDER_PRESETS.find((item) => item.id === id)
    if (!preset) return
    setProvider(preset.id)
    setModel('')
    setModels([])
    setApiKey('')
    setAuthUrl('')
    setMessage('Select a model for this provider, then save and validate it.')
    if (preset.apiUrl !== '') setApiUrl(preset.apiUrl)
  }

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

  useEffect(() => {
    if (provider !== 'chatgpt') return
    let active = true
    const refresh = () => getChatGPTConnection()
      .then((value) => { if (active) setConnection(value) })
      .catch(() => { if (active) setMessage('Could not read ChatGPT connection.') })
    void refresh()
    window.addEventListener('focus', refresh)
    return () => { active = false; window.removeEventListener('focus', refresh) }
  }, [provider])

  const handleConnect = async () => {
    setConnecting(true)
    setAuthUrl('')
    try {
      const url = await connectChatGPT()
      setAuthUrl(url)
      setMessage('Open the sign-in link below. After authorization, return here and list models.')
    } catch {
      setMessage('Could not start ChatGPT sign-in. Use local-only mode and check backend dependencies.')
    } finally {
      setConnecting(false)
    }
  }

  const handleDisconnect = async () => {
    try {
      await disconnectChatGPT()
      setConnection(null)
      setAuthUrl('')
      setModels([])
      setModel('')
      setMessage('Local ChatGPT credentials removed. You can also revoke app access in ChatGPT settings.')
    } catch {
      setMessage('Could not disconnect ChatGPT. Try again.')
    }
  }

  const handleSave = async () => {
    setSaving(true)
    setMessage('')
    try {
      if (!model.trim()) throw new Error('Select a model before saving.')
      const saved = await updateLlmConfig({
        provider,
        api_url: apiUrl,
        ...(apiKey ? { api_key: apiKey } : {}),
        model,
      })
      setConfig(saved)
      setApiKey('')
      setMessage('LLM config saved successfully')
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Failed to save config')
    } finally {
      setSaving(false)
    }
  }

  const handleReset = async () => {
    setMessage('')
    try {
      const current = await resetLlmConfig()
      setConfig(current)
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
      const available = await listModels(apiUrl, apiKey || undefined, provider)
      setModels(available)
      if (available.length === 0) setMessage('No models returned by the provider')
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Could not list models from the provider URL')
    } finally {
      setLoadingModels(false)
    }
  }

  const handleReadiness = async () => {
    setChecking(true)
    setMessage('Checking the saved model with a short coaching request...')
    try {
      const result = await checkModelReadiness()
      setMessage(result.ready
        ? `Model ready. Validation took ${result.latency_seconds}s.`
        : (result.hint || 'The model is not ready. Check the provider, model and API key.'))
    } catch {
      setMessage('Could not validate the saved model. Check the backend connection.')
    } finally {
      setChecking(false)
    }
  }

  return (
    <main className="ml-20 md:ml-64 mt-16 p-6 min-h-screen">
      <div className="max-w-2xl space-y-5">
        <button type="button" onClick={handleReadiness} disabled={checking || saving}
          className="px-4 py-2 rounded-xl border border-primary/30 disabled:opacity-50">
          {checking ? 'Validating...' : 'Validate saved model'}
        </button>
        <div>
          <p className="text-xs font-bold tracking-widest text-primary uppercase">Settings</p>
          <h2 className="text-xl font-bold text-on-surface mt-1">LLM Provider</h2>
          <p className="text-sm text-on-surface-variant mt-1">
            Active model: <span className="font-semibold">{config.model || '—'}</span>
          </p>
        </div>

        <div>
          <label className="label">PROVIDER</label>
          <div className="flex flex-wrap gap-2 mb-2">
            {PROVIDER_PRESETS.map((preset) => (
              <button
                key={preset.id}
                type="button"
                onClick={() => selectPreset(preset.id)}
                aria-pressed={activePreset === preset.id}
                disabled={saving || checking || loadingModels || connecting}
                className={`px-3 py-2 rounded-xl border text-xs font-semibold ${activePreset === preset.id ? 'bg-primary/15 border-primary' : 'border-outline-variant'}`}
              >
                {preset.label}
              </button>
            ))}
          </div>
        </div>
        <div>
          <label htmlFor="llm-url" className="label">API URL</label>
          <input id="llm-url" value={apiUrl} onChange={(e) => setApiUrl(e.target.value)} className="input" placeholder="https://integrate.api.nvidia.com/v1" />
        </div>
        {provider === 'chatgpt' && (
          <div className="rounded-xl border border-outline-variant p-4 space-y-3">
            <p className="text-sm">{connection?.connected
              ? `Connected: ${connection.email || 'ChatGPT account'}. Plan usage ${connection.plan_enabled ? 'enabled' : 'not enabled'}.`
              : 'Connect an eligible ChatGPT plan. This uses your plan allowance; it does not import your chats.'}</p>
            <div className="flex flex-wrap gap-3">
              <button type="button" onClick={handleConnect} disabled={connecting}
                className="px-4 py-2 rounded-xl border border-outline-variant disabled:opacity-50">
                {connecting ? 'Preparing sign-in...' : 'Continue with ChatGPT'}
              </button>
              {connection?.connected && <button type="button" onClick={handleDisconnect}
                className="px-4 py-2 rounded-xl border border-outline-variant">Disconnect</button>}
              <a href="https://chatgpt.com/#settings" target="_blank" rel="noopener noreferrer" className="text-primary underline">Manage usage in ChatGPT</a>
            </div>
            {authUrl && <a href={authUrl} target="_blank" rel="noopener noreferrer" className="text-primary underline">Open ChatGPT sign-in</a>}
          </div>
        )}
        {provider === 'gemini' && <p className="text-sm text-on-surface-variant">
          Use a Google AI Studio API key. Free quota depends on your project and model; this is separate from the Gemini app.
          {' '}<a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener noreferrer" className="text-primary underline">Google AI Studio</a>
        </p>}
        {provider === 'opencode' && <p className="text-sm text-on-surface-variant">
          Start the dedicated OpenCode server as described in docs/LLM_PROVIDERS.md, then list connected models.
          Each provider uses its own quota. The password below is the local server password, not a model API key.
        </p>}
        {provider !== 'chatgpt' && <div>
          <label htmlFor="llm-key" className="label">{provider === 'opencode' ? 'OPENCODE SERVER PASSWORD' : 'API KEY'}</label>
          <input id="llm-key" value={apiKey} onChange={(e) => setApiKey(e.target.value)} type="password" className="input" placeholder={config.provider === provider && config.has_api_key ? "A credential is saved; leave empty to keep it" : "Enter credential if required"} />
        </div>}
        <div>
          <label htmlFor="llm-model" className="label">MODEL</label>
          <input id="llm-model" value={model} onChange={(e) => setModel(e.target.value)} className="input" placeholder="openai/gpt-oss-20b" />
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

        {message && <p role="status" aria-live="polite" className="text-sm text-on-surface-variant">{message}</p>}
      </div>
    </main>
  )
}
