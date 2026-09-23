"""System-managed career personas used to start targeted practice interviews."""

from typing import Any

PERSONAS: dict[str, dict[str, Any]] = {
    "client-business-operations": {
        "job_title": "Client Intake & Operations Coordinator",
        "company": "AlphaVisa Flow",
        "location": "Lynn / Peabody, MA (On-site / Local)",
        "employment": "Full-Time (40 hours/week)",
        "compensation": "$20.00 - $24.00 / hour + Comprehensive Benefits",
        "overview": "A structured client intake and operations role focused on front-line service, document verification, accurate records, checklists, privacy, and daily office coordination.",
        "responsibilities": [
            "Greet clients and run the intake flow from first contact to complete documentation.",
            "Verify identity and eligibility documents and enter accurate records into CRM or database systems.",
            "Build and follow checklists that prevent missing paperwork and eliminate processing delays.",
            "Coordinate schedules for inquiries, scheduling, and procedural guidance.",
            "Protect sensitive client data following privacy and compliance rules.",
        ],
        "requirements": [
            "Customer service or front-desk experience with high attention to detail.",
            "Clear written and spoken English for client-facing communication.",
            "Comfort with CRM or database systems and document checklists.",
            "SOP compliance and data privacy discipline.",
        ],
        "skills": ["Intake", "Documentation", "CRM or database", "Checklists", "SOP compliance", "Data privacy", "Scheduling"],
        "focus": ["intake accuracy", "documentation", "scheduling", "privacy", "client-facing operations"],
    },
    "customer-digital-onboarding": {
        "job_title": "Customer Onboarding Specialist",
        "company": "Cloud Software / B2B SaaS",
        "location": "Remote (US-based)",
        "employment": "Full-Time or Fractional/Contract (20-40 hours/week)",
        "compensation": "$45.00 - $55.00 / hour or $85,000 - $95,000 / year",
        "overview": "A customer success role guiding new accounts through digital onboarding, activation, process mapping, health monitoring, issue resolution, adoption, and retention.",
        "responsibilities": [
            "Lead new customers through onboarding milestones and shorten time-to-value.",
            "Map customer processes and configure the workspace to match their workflow.",
            "Monitor account health signals and coordinate issue resolution with support.",
            "Run training sessions that improve adoption and retention.",
            "Track onboarding progress in CRM and report risks early.",
        ],
        "requirements": [
            "Experience with SaaS onboarding, customer success, or technical support.",
            "Familiarity with CRM, HubSpot, and ticket coordination.",
            "Strong facilitation and follow-up skills across time zones.",
        ],
        "skills": ["CRM", "HubSpot", "Process mapping", "Playbooks", "Ticket coordination", "Retention"],
        "focus": ["onboarding flow", "customer adoption", "CRM usage", "issue resolution", "retention"],
    },
    "ai-workflow-automation": {
        "job_title": "AI Workflow Automation Specialist",
        "company": "Operations Technology Team",
        "location": "Remote (US-based)",
        "employment": "Full-Time (Remote)",
        "compensation": "$90,000 - $115,000 / year + Tech Stipend & Benefits",
        "overview": "An advanced implementation role translating operational bottlenecks into functional workflows, integrating AI and low-code systems, and governing Human-in-the-Loop quality checkpoints.",
        "responsibilities": [
            "Analyze manual and document-heavy processes, map workflows, and define end-to-end functional requirements.",
            "Configure integration workflows using iPaaS platforms, n8n, REST APIs, webhooks, and AI task agents.",
            "Establish Human-in-the-Loop quality control frameworks for critical AI outputs and parsed data.",
            "Measure automation impact with delivery, accuracy, and cycle-time metrics.",
            "Document handoffs and train operations staff on new automated workflows.",
        ],
        "requirements": [
            "Hands-on experience with automation platforms (n8n, Zapier, Make) or APIs.",
            "Ability to map processes and write clear functional requirements.",
            "Python or JavaScript familiarity for glue code and data transforms.",
        ],
        "skills": ["n8n", "REST APIs", "Webhooks", "AI automation", "Human-in-the-Loop", "Functional testing", "SOPs"],
        "focus": ["process mapping", "automation design", "system validation", "handoffs", "measurable workflow improvements"],
    },
}


def get_persona(persona_id: str) -> dict[str, Any]:
    try:
        return PERSONAS[persona_id]
    except KeyError:
        raise ValueError(f"Unknown persona: {persona_id}") from None


def list_personas() -> list[dict[str, Any]]:
    return [{"id": persona_id, **persona} for persona_id, persona in PERSONAS.items()]


def persona_job_text(persona: dict[str, Any]) -> str:
    lines = [
        f"Job title: {persona.get('job_title', '')}",
        f"Company: {persona.get('company', '')}",
        f"Location: {persona.get('location', '')}",
        f"Employment: {persona.get('employment', '')}",
        f"Compensation: {persona.get('compensation', '')}",
        "",
        persona.get("overview", ""),
        "",
        "Responsibilities:",
        *[f"- {item}" for item in persona.get("responsibilities", [])],
        "",
        "Requirements:",
        *[f"- {item}" for item in persona.get("requirements", [])],
        "",
        f"Key skills: {', '.join(persona.get('skills', []))}",
    ]
    return "\n".join(lines)
