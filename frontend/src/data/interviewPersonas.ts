export interface InterviewPersona {
  id: string
  label: string
  icon: string
}

export const INTERVIEW_PERSONAS: InterviewPersona[] = [
  { id: 'client-business-operations', label: 'Client Intake & Operations', icon: 'forum' },
  { id: 'customer-digital-onboarding', label: 'Customer Onboarding', icon: 'handshake' },
  { id: 'ai-workflow-automation', label: 'AI Workflow Automation', icon: 'smart_toy' },
]
