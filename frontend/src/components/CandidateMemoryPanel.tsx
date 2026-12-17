import { useEffect, useRef, useState } from 'react'
import { deleteCandidateMemory, draftCandidateMemory, getCandidateMemory, saveCandidateMemory, type CandidateMemory, type MemoryEntry } from '../api/client'

const EMPTY: CandidateMemory = { entries: [] }
const GROUPS = [['fact', 'Professional facts'], ['term', 'Names and vocabulary'], ['preference', 'Learning preferences']] as const

export default function CandidateMemoryPanel({ resumeText }: { resumeText: string }) {
  const [memory, setMemory] = useState<CandidateMemory>(EMPTY)
  const [busy, setBusy] = useState(true)
  const [available, setAvailable] = useState(false)
  const [message, setMessage] = useState('Loading saved profile…')
  const revision = useRef(0)

  useEffect(() => {
    let active = true
    getCandidateMemory().then((saved) => {
      if (active) { setMemory(saved); setAvailable(true); setMessage(saved.entries.length ? 'Saved profile loaded. Edits take effect after saving.' : 'Nothing saved yet. Import suggestions or add your own.') }
    }).catch(() => { if (active) setMessage('Could not load the profile. Reload this page before editing.') })
      .finally(() => { if (active) setBusy(false) })
    return () => { active = false }
  }, [])

  const edit = (kind: MemoryEntry['kind'], value: string) => {
    revision.current += 1
    setMemory((previous) => ({ entries: [
      ...previous.entries.filter((entry) => entry.kind !== kind),
      ...value.split('\n').filter((line) => line.trim()).map((line): MemoryEntry => {
        const text = line.trim()
        const original = previous.entries.find((entry) => entry.kind === kind && entry.text === text)
        return original || { text, kind, source: 'user' }
      }),
    ] }))
    setMessage('Unsaved changes. Review each line, then save to confirm.')
  }

  const run = async (action: 'draft' | 'save' | 'delete') => {
    setBusy(true)
    const currentRevision = revision.current
    try {
      if (action === 'draft') {
        const draft = await draftCandidateMemory(resumeText)
        if (currentRevision === revision.current) {
          setMemory((previous) => {
            const seen = new Set(previous.entries.map((entry) => entry.text.toLowerCase()))
            return { entries: [...previous.entries, ...draft.entries.filter((entry) => !seen.has(entry.text.toLowerCase()))].slice(0, 80) }
          })
          setMessage('Suggestions added, not saved. Remove incorrect details; saving confirms all remaining lines.')
        }
      } else if (action === 'save') {
        const saved = await saveCandidateMemory(memory)
        setMemory(saved)
        setMessage('Profile saved for future interviews in this browser.')
      } else {
        await deleteCandidateMemory()
        setMemory(EMPTY)
        setMessage('Saved profile deleted. Previous interview transcripts are kept separately.')
      }
    } catch {
      setMessage('The operation failed. Your changes are still here; try again.')
    } finally { setBusy(false) }
  }

  return <section aria-labelledby="learner-memory-title" className="rounded-xl border border-outline-variant bg-surface-container-lowest/60 p-4 space-y-4">
    <div className="flex items-start gap-3">
      <span className="material-symbols-outlined text-primary" aria-hidden="true">psychology</span>
      <div><h3 id="learner-memory-title" className="font-headline-lg text-base text-on-surface">Your coaching memory</h3>
        <p className="text-xs text-on-surface-variant mt-1">Keep reviewed facts and vocabulary for future interviews. One item per line. You control what is saved.</p></div>
    </div>
    {GROUPS.map(([kind, label]) => <label key={kind} className="block text-xs text-on-surface-variant">
      <span className="block mb-2">{label}</span>
      <textarea aria-label={label} disabled={busy || !available} rows={kind === 'preference' ? 2 : 3} maxLength={12000}
        value={memory.entries.filter((entry) => entry.kind === kind).map((entry) => entry.text).join('\n')}
        onChange={(event) => edit(kind, event.target.value)} className="input resize-y w-full disabled:opacity-50"
        placeholder={kind === 'term' ? 'Project names, tools, human in the loop…' : kind === 'preference' ? 'Short questions; simple English…' : 'Your actual role and responsibilities…'} />
    </label>)}
    <p role="status" aria-live="polite" className="text-xs text-on-surface-variant">{message}</p>
    <div className="flex flex-wrap gap-3 text-xs">
      <button type="button" disabled={busy || !available || !resumeText} onClick={() => run('draft')} className="rounded-lg border border-outline-variant px-3 py-2 text-on-surface disabled:opacity-50">Suggest from resume</button>
      <button type="button" disabled={busy || !available || memory.entries.length > 80 || memory.entries.some((entry) => entry.text.length > 240)} onClick={() => run('save')} className="rounded-lg bg-primary-container px-3 py-2 font-semibold text-on-primary-container disabled:opacity-50">Review complete · Save</button>
      <button type="button" disabled={busy || !available} onClick={() => run('delete')} className="rounded-lg border border-outline-variant px-3 py-2 text-error disabled:opacity-50">Delete saved profile</button>
    </div>
    <p className="text-[11px] text-on-surface-variant">Up to 80 items, 240 characters each. A new browser has a separate profile. Vocabulary helps the coach interpret uncertain terms; it does not automatically change your transcript.</p>
  </section>
}
