# Comparação — O que foi feito em outubro × Sistema hoje (2026-12-16)

> Revisão estática (somente leitura) de código e documentação. Nenhum teste,
> build, inferência ou restauração de backend foi executado pelo agente.
> Status de validação humana de outubro/novembro continua **pendente**: os
> documentos de validação seguem marcados "aguardando validação humana".

## Resumo

O trabalho de outubro continua presente no código atual. As mudanças de 07–09/11
(endereçamento de falhas de ajuda/tradução, provedores LLM, prazo do relatório)
foram adicionadas sobre a mesma base. O que está defasado são os registros do
Memory Bank e o README, não a implementação de outubro.

## 1. Entregas de outubro — estado hoje

| Entrega (outubro) | Evidência no código hoje | Situação |
|---|---|---|
| Coach memory revisável (30/10) | `app/services/coaching_policy.py`, `app/services/candidate_memory.py`, `app/models/candidate_memory.py`, `frontend/src/components/CandidateMemoryPanel.tsx`, `tests/test_coaching_memory.py` | Presente |
| Session control (30/10) | `app/core/build_info.py` + `GET /api/health` com `coach_revision`/`source_revision`/`restart_required`; `app/voice/lifecycle.py` usado em `pipecat_agent.py`/`processors.py`; `_guard_question_goal()`; auditoria `Resume discarded` após commit em `db/session_store.py` | Presente |
| Descarte do currículo (30/10) | `InterviewSessionState.discard_resume()`, `resume_discarded_at`, limpeza no save de sessão concluída; `tests/test_resume_cleanup.py` | Presente |
| Agentes profissionais (29/10) | `.opencode/agents/app-experience.md`, `coach-core.md`, `qa-memory-guardian.md` | Presente |
| Revisão de 15/10 — dívidas | `backend/pyproject.toml`, `frontend/.env.example`, `.gitignore` (pycache/dist/data/logs), header `X-Admin-Token` no shutdown, Settings sem stale-state, Memory Bank alinhado | Corrigidas |
| Revisão de 15/10 — pendências | Hooks mortos (`useSpeechRecognition`, `useSpeechSynthesis`, `useBackendTTS`), `three`/`@types/three` sem uso, sem testes/lint no frontend, `GET/PUT /api/config/prompts` inertes, `POST /writing-session` legada, `api/tts.py` não montado | Abertas |

## 2. Falha de 30/10 (`memory_bank/falha_ajuda_traducao_coach_2026-10-30.md`) × hoje

| Ponto do log de 30/10 | Estado hoje |
|---|---|
| `explain for me the question` não reconhecido | Padrão `clarify` aceita `explain (?:for|to) me the question` |
| Tradução respondida em inglês aceita | Prompt de ajuda exige português do Brasil, proíbe pergunta em inglês; triagem conservadora rejeita inglês (`the question was`/`answer in english`) |
| Fragmentos repetidos de tradução viravam avaliação | `pending_help_intent`/`pending_help_question` mantêm o pedido ativo; padrão `^translation`/`^translate` |
| `I don't know` simples | `classify_user_intent` trata `I don't know` curto como `formulate` |
| Relatório estourando 25 s | `INTERVIEW_REPORT_TIMEOUT=90` (máx. 110) em `config.py` + `llm_client.get_report()` |
| `_guard_question_goal` troca a resposta inteira por pergunta genérica | Inalterado (mesmo comportamento de redirecionamento) |
| Exemplo longo/complexo | Ainda depende do modelo (prompt/`choose_coaching_action` apenas orientam) |
| Glossário sem hotwords no Whisper | Ainda limitado: memória melhora interpretação, não o STT |
| Latência da análise falada | Sem alteração de modelo/transcrição; apenas o relatório ganhou prazo próprio |

Nenhuma validação humana foi registrada para essas correções; os documentos
continuam "aguardando validação humana".

## 3. Mudanças de 07–09/11 além de outubro

- LLM multi-provedor: `app/services/provider_adapters.py` (Gemini `generateContent`,
  OpenCode 2.x, ChatGPT Responses streaming), `app/services/chatgpt_auth.py`
  (OAuth PKCE/state/nonce, JWKS, tokens 0600 em `backend/data/`), `PyJWT[crypto]>=2.10,<3`.
- `INTERVIEW_REPORT_TIMEOUT` configurável (padrão 90 s) em `config.py`/`llm_client.py`/`.env.example`.
- Frontend Settings com provedores novos e `client.ts` atualizado.

## 4. Versões conferidas no ambiente

- Backend: FastAPI 0.138.0, Pydantic 2.13.4, Pipecat 1.5.0, faster-whisper 1.2.1,
  Kokoro-ONNX 0.5.0, PyJWT 2.15.1, httpx 0.28.1, pytest 9.2.0, ruff 0.15.22.
- Frontend: Node 22.23.0, React 19, Vite 6.0.7, TypeScript 5.7.2.
- OpenCode CLI: 2.2.4 (confere com `docs/LLM_PROVIDERS.md`).
- Versão do app: 0.1.0 em `backend/app/main.py` e `frontend/package.json`.

## 5. Ajustes aplicados nesta data

- README: removido `--reload` do quick start, incluído fallback de interpretador,
  launcher e nota de prompts/provedores.
- Memory Bank: `activeContext.md`, `backend.md`, `frontend.md`, `techContext.md`
  e `progress.md` atualizados ao estado atual (outubro/novembro registrados como
  código feito, aguardando validação humana).
- Criado este documento comparativo.

## Validação humana sugerida

1. `git log --oneline -5` — commits de outubro/novembro e ajustes de docs.
2. `cd backend && venv_backend/bin/python3 -m pytest` — esperado suíte verde.
3. `cd backend && venv_backend/bin/ruff check .` — esperado só dívidas preexistentes.
4. `cd frontend && npm run build` — esperado build sem erros.
5. `./start_app.sh` e abrir `http://127.0.0.1:17400/api/health` — esperado
   `coach_revision` igual a `source_revision`.
