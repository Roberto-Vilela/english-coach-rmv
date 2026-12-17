import { useState, type ReactNode } from 'react'
import { motion } from 'framer-motion'
import type { InterviewContext, InterviewPrepareResponse } from '../api/client'
import CandidateMemoryPanel from './CandidateMemoryPanel'
import { INTERVIEW_PERSONAS } from '../data/interviewPersonas'

interface SetupData {
  jobTitle: string; jobDescription: string; resumeText: string
  jobSource: 'url' | 'pdf' | 'text'; jobUrl?: string; jobText?: string; jobPdf?: File; resumePdf?: File
  practiceQuestion?: string; customQuestions?: string; turnMode: 'automatic' | 'manual'; maxQuestions: number
  context?: InterviewContext
  personaId?: string
}
interface Props {
  onStart: (data: SetupData) => Promise<void>
  onPrepare: (data: SetupData) => Promise<InterviewPrepareResponse>
  loading?: boolean; micError?: string | null
}
const PRESETS = [
  ['forum', 'Full Interview', 'Adaptive multi-phase interview.', ''],
  ['person', 'Tell Me About Yourself', 'Practice a concise intro.', 'Tell me about yourself.'],
  ['work', 'Why This Role', 'Show role fit and motivation.', 'Why do you want this role?'],
  ['bolt', 'Greatest Strength', 'Back up a strength with an example.', "What's your greatest strength, with a concrete example?"],
  ['handshake', 'Handling Conflict', 'Show constructive conflict resolution.', 'Tell me about a time you faced a conflict at work and how you handled it.'],
  ['smart_toy', 'AI-Driven Project', 'Highlight an AI project outcome.', 'Describe a project where you used AI tools to improve a process.'],
  ['checklist', 'Prioritization', 'Show structured thinking under pressure.', 'How do you prioritize tasks when everything feels urgent?'],
  ['lightbulb', 'Mistake & Lesson', 'Turn a mistake into a growth story.', 'Tell me about a mistake you made and what you learned from it.'],
  ['flag', 'Future Goals', 'Align your goals with the role.', 'Where do you see yourself in the next few years?'],
  ['help', 'Questions For Them', 'Ask something that shows engagement.', 'Do you have any questions for me?'],
] as const

export default function InterviewSetup({ onStart, onPrepare, loading, micError }: Props) {
  const [preparing, setPreparing] = useState(false)
  const [prepareError, setPrepareError] = useState<string | null>(null)
  const [warnings, setWarnings] = useState<string[]>([])
  const [data, setData] = useState<SetupData>({ jobTitle: '', jobDescription: '', resumeText: '', jobSource: 'text', turnMode: 'automatic', maxQuestions: 10 })
  const usingPersona = Boolean(data.personaId)
  const update = <K extends keyof SetupData>(field: K, value: SetupData[K]) => setData((prev) => {
    const next = { ...prev, [field]: value }
    if (['jobSource', 'jobUrl', 'jobText', 'jobPdf', 'resumePdf'].includes(field as string)) {
      next.jobTitle = ''
      next.jobDescription = ''
      next.resumeText = ''
      if (field === 'jobSource') next.personaId = undefined
    }
    return next
  })
  const prepare = async () => {
    setPreparing(true); setPrepareError(null)
    try {
      const result = await onPrepare(data)
      setData((prev) => ({ ...prev, jobTitle: result.job_title || result.context?.job.title || prev.jobTitle, jobDescription: result.job_description, resumeText: result.resume_text, context: result.context, personaId: result.persona_id || prev.personaId }))
      setWarnings(result.warnings)
    } catch (error) { setPrepareError(error instanceof Error ? error.message : 'Could not process the inputs.') } finally { setPreparing(false) }
  }
  const selectPersona = (personaId: string) => setData((prev) => ({ ...prev, personaId, jobSource: 'text', jobUrl: undefined, jobPdf: undefined, jobText: '', jobTitle: '', jobDescription: '', resumeText: '', context: undefined }))
  const sourceReady = usingPersona ? true : data.jobSource === 'url' ? Boolean(data.jobUrl) : data.jobSource === 'pdf' ? Boolean(data.jobPdf) : Boolean(data.jobText?.trim())
  const ready = Boolean(data.jobDescription && data.resumeText)
  return <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="w-full max-w-[1600px]">
    <div className="grid grid-cols-1 lg:grid-cols-[1.3fr_1fr] gap-5">
      <div className="glass-card rounded-xl p-5 border-t border-white/5 lg:h-fit lg:sticky lg:top-6">
        <div className="flex items-center gap-2 mb-1"><span className="material-symbols-outlined text-primary text-xl">quiz</span><h3 className="font-headline-lg text-base text-on-surface">Practice Mode</h3></div>
        <p className="text-xs text-on-surface-variant mb-4">Pick a focused topic, or run the full adaptive interview.</p>
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">{PRESETS.map(([icon, title, description, question]) => { const selected = data.practiceQuestion === question || (!data.practiceQuestion && !question); return <button key={title} type="button" onClick={() => update('practiceQuestion', question || undefined)} className={`text-left p-3 rounded-xl border transition-all ${selected ? 'bg-primary/15 border-primary' : 'bg-surface-container-lowest border-outline-variant hover:border-primary/40'}`}><span className={`material-symbols-outlined text-base ${selected ? 'text-primary' : 'text-on-surface-variant'}`}>{icon}</span><p className="text-xs font-semibold text-on-surface mt-2">{title}</p><p className="text-[11px] text-on-surface-variant leading-snug mt-0.5">{description}</p></button> })}</div>
        <div className="mt-5 border-t border-white/5 pt-4"><h3 className="font-headline-lg text-base text-on-surface mb-1">Interview Controls</h3><p className="text-xs text-on-surface-variant mb-3">Choose how the coach handles your turns.</p><div className="grid grid-cols-2 gap-2">{([['automatic', 'Auto Detect'], ['manual', 'Click to End']] as const).map(([mode, label]) => <button key={mode} type="button" onClick={() => update('turnMode', mode)} className={`p-3 rounded-xl border text-left text-xs font-semibold ${data.turnMode === mode ? 'bg-primary/15 border-primary text-on-surface' : 'bg-surface-container-lowest border-outline-variant text-on-surface-variant'}`}>{label}</button>)}</div><select value={data.maxQuestions} onChange={(e) => update('maxQuestions', Number(e.target.value))} className="w-full mt-3 bg-surface-container-lowest border border-outline-variant rounded-xl px-4 py-3 text-on-surface text-sm outline-none">{[7, 8, 10, 12].map((count) => <option key={count} value={count}>{count} questions</option>)}</select></div>
      </div>
      <div className="glass-card rounded-xl p-8 border-t border-white/5">
        <div className="flex items-center gap-3 mb-6"><div className="w-10 h-10 bg-primary/10 rounded-lg flex items-center justify-center"><span className="material-symbols-outlined text-primary">assignment</span></div><div><h2 className="font-headline-lg text-xl text-on-surface">Interview Setup</h2><p className="text-sm text-on-surface-variant">Add the vacancy and your resume. We will extract the relevant details.</p></div></div>
        <div className="space-y-5">
          <div>
            <div className="flex items-center justify-between mb-2"><label className="label mb-0">PRE-CONFIGURED CAREER PERSONAS</label><span className="text-[11px] text-on-surface-variant">Optional shortcut</span></div>
            <div className="grid gap-2 md:grid-cols-3">{INTERVIEW_PERSONAS.map((persona) => <button key={persona.id} type="button" onClick={() => selectPersona(persona.id)} aria-pressed={data.personaId === persona.id} className={`rounded-xl border p-4 text-left transition-all ${data.personaId === persona.id ? 'border-primary bg-primary/15' : 'border-outline-variant bg-surface-container-lowest hover:border-primary/50'}`}><div className="flex items-center gap-2"><span className={`material-symbols-outlined text-lg ${data.personaId === persona.id ? 'text-primary' : 'text-on-surface-variant'}`}>{persona.icon}</span><span className="text-xs font-semibold text-on-surface">{persona.label}</span></div></button>)}</div>
          </div>
          {usingPersona ? <div className="rounded-xl border border-primary/20 bg-primary/5 p-4"><div className="flex items-center justify-between gap-3"><div><p className="text-[11px] uppercase tracking-wider text-primary mb-1">JOB SOURCE</p><p className="text-sm font-semibold text-on-surface">System persona</p><p className="text-xs text-on-surface-variant">The full vacancy is already configured in the backend for this persona.</p></div><button type="button" onClick={() => setData((prev) => ({ ...prev, personaId: undefined, jobTitle: '', jobDescription: '', resumeText: '', context: undefined }))} className="shrink-0 font-semibold text-primary hover:underline">Use custom vacancy</button></div></div> : <><div><label className="label">JOB SOURCE</label><div className="grid grid-cols-3 gap-2">{([['text', 'Paste text', 'edit_note'], ['url', 'Job link', 'link'], ['pdf', 'Job PDF', 'picture_as_pdf']] as const).map(([source, label, icon]) => <button key={source} type="button" onClick={() => update('jobSource', source)} className={`p-3 rounded-xl border text-left ${data.jobSource === source ? 'bg-primary/15 border-primary' : 'bg-surface-container-lowest border-outline-variant'}`}><span className="material-symbols-outlined text-primary text-lg">{icon}</span><p className="text-xs font-semibold text-on-surface mt-1">{label}</p></button>)}</div></div>{data.jobSource === 'url' && <Field label="JOB URL"><input value={data.jobUrl || ''} onChange={(e) => update('jobUrl', e.target.value)} type="url" placeholder="https://company.com/careers/job-title" className="input" /></Field>}{data.jobSource === 'text' && <Field label="FULL JOB DESCRIPTION"><textarea value={data.jobText || ''} onChange={(e) => update('jobText', e.target.value)} rows={7} placeholder="Paste the complete job description, responsibilities, requirements, and company information" className="input resize-none" /></Field>}{data.jobSource === 'pdf' && <FilePicker label="JOB DESCRIPTION PDF" file={data.jobPdf} onChange={(file) => update('jobPdf', file)} />}</>}
          <FilePicker label="RESUME PDF" file={data.resumePdf} onChange={(file) => update('resumePdf', file)} />
          {ready && <>
            <Field label="JOB TITLE"><input value={data.jobTitle} onChange={(e) => update('jobTitle', e.target.value)} placeholder="Title extracted from the vacancy (optional)" className="input" /></Field>
            <PreparationSummary context={data.context} jobDescription={data.jobDescription} />
          </>}
          <CandidateMemoryPanel resumeText={data.resumeText} />
          <Field label="CUSTOM QUESTIONS (OPTIONAL)"><textarea value={data.customQuestions || ''} onChange={(e) => update('customQuestions', e.target.value || undefined)} rows={3} placeholder="Add one or two questions, one per line." className="input resize-none" /></Field>
        </div>
        {warnings.length > 0 && <div className="mt-4 p-3 bg-yellow-500/10 border border-yellow-500/30 rounded-xl text-yellow-300 text-xs">{warnings.join(' ')}</div>}
        {(micError || prepareError) && <div className="mt-4 p-3 bg-red-500/10 border border-red-500/30 rounded-xl text-red-400 text-xs text-center">{prepareError || micError}</div>}
        {!ready && <button onClick={prepare} disabled={preparing || !sourceReady || !data.resumePdf} className="mt-6 w-full bg-primary-container hover:bg-primary text-on-primary-container font-bold py-3.5 rounded-xl disabled:opacity-50">{preparing ? 'Processing inputs...' : 'Process job and resume'}</button>}
        {ready && <button onClick={() => onStart(data)} disabled={loading} className="mt-6 w-full bg-primary-container hover:bg-primary text-on-primary-container font-bold py-3.5 rounded-xl disabled:opacity-50">{loading ? 'Starting Interview...' : 'Start Interview'}</button>}
      </div>
    </div>
  </motion.div>
}

function Field({ label, children }: { label: string; children: ReactNode }) { return <div><label className="label">{label}</label>{children}</div> }
function FilePicker({ label, file, onChange }: { label: string; file?: File; onChange: (file?: File) => void }) { return <Field label={label}><label className="flex items-center gap-3 cursor-pointer rounded-xl border border-dashed border-outline-variant bg-surface-container-lowest px-4 py-4 hover:border-primary/60"><span className="material-symbols-outlined text-primary">upload_file</span><span className="text-sm text-on-surface truncate">{file ? file.name : 'Choose a PDF file'}</span><input type="file" accept="application/pdf,.pdf" className="sr-only" onChange={(e) => onChange(e.target.files?.[0])} /></label></Field> }

function PreparationSummary({ context, jobDescription }: { context?: InterviewContext; jobDescription: string }) {
  const job = context?.job
  const candidate = context?.candidate
  return <div className="space-y-3">
    <div className="flex items-center gap-2 rounded-xl border border-green-500/25 bg-green-500/10 px-3 py-2 text-xs text-green-300"><span className="material-symbols-outlined text-base">check_circle</span><span>Inputs processed. Review the coaching focus before starting.</span></div>
    <div className="grid gap-3 md:grid-cols-2">
      <SummaryCard icon="work" title="Job snapshot">
        <p className="font-semibold text-on-surface">{job?.title || 'Role to be confirmed'}</p>
        {job?.company && <p>{job.company}{job.seniority ? ` · ${job.seniority}` : ''}</p>}
        <SummaryItems label="Key skills" items={job?.required_skills || []} />
        <SummaryItems label="Main responsibilities" items={job?.responsibilities || []} />
      </SummaryCard>
      <SummaryCard icon="person" title="Your profile">
        <p className="text-on-surface">{candidate?.headline || 'Resume imported successfully'}</p>
        <SummaryItems label="Matching skills" items={context?.matching_skills || []} />
        <SummaryItems label="Possible gaps" items={context?.possible_gaps || []} empty="No obvious gap detected" />
      </SummaryCard>
    </div>
    <div className="rounded-xl border border-primary/20 bg-primary/5 p-3">
      <p className="text-[11px] uppercase tracking-wider text-primary mb-2">Interview focus</p>
      <div className="flex flex-wrap gap-2">{(context?.interview_focus || ['role alignment']).map((item) => <span key={item} className="rounded-full bg-primary/10 px-2.5 py-1 text-xs text-on-surface">{item}</span>)}</div>
      {!context && <p className="mt-2 text-xs text-on-surface-variant whitespace-pre-wrap line-clamp-3">{jobDescription}</p>}
    </div>
  </div>
}

function SummaryCard({ icon, title, children }: { icon: string; title: string; children: ReactNode }) { return <div className="rounded-xl border border-outline-variant bg-surface-container-lowest/60 p-3 text-xs text-on-surface-variant space-y-2"><div className="flex items-center gap-2 text-primary"><span className="material-symbols-outlined text-base">{icon}</span><span className="font-semibold text-on-surface">{title}</span></div>{children}</div> }
function SummaryItems({ label, items, empty = 'Not identified' }: { label: string; items: string[]; empty?: string }) { return <div><p className="text-[10px] uppercase tracking-wider text-on-surface-variant/70">{label}</p><p className="line-clamp-3">{items.length ? items.join(' · ') : empty}</p></div> }
