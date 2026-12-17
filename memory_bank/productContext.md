# Product Context: English Coach - RMV

> Atualizado 2026-10-15 (B1): produto real, não mais plano.

## 1. Problem Solved
Entrevista de emprego em inglês + escrita profissional sem loop de feedback personalizado. O app entrega: simulado por voz com coach que reage ao conteúdo real (não script), retry com micro-correção, modelo de resposta na escalada, relatório com exemplos/correções/ações e writing coach com correção lado a lado.

## 2. How It Works (real)
1. Setup: PDF do resume (obrigatório) + vaga (URL/PDF/texto) ou persona ou practice/custom question → `POST /api/interview/prepare` → `POST /api/interview/start` (retorna `ws_url`).
2. Voz: navegador ↔ `ws /api/interview/voice/ws?session_id=...` (Pipecat: VAD → Whisper `small` → LLM envelope JSON → Kokoro). Contadores só avançam com `advance=true`.
3. Encerramento: `interview-completed` → `GET /api/interview/{id}/report` (scores + exemplos + estrutura STAR).
4. Writing: editor + template → `POST /api/writing/analyze` (corrected/improved + corrections tipadas + score).
5. Settings só troca provider LLM (nvidia/local/openai/custom); prompts são arquivos versionados.

## 3. User Experience Goals
- **Clarity**: turnos falados curtos (1–4 frases, <80 palavras), sem rubrica/jargão no áudio.
- **Personalization**: foco por fase (introduction→closing), `eco_user_id` anônimo estável, relatório ancorado em fatos da sessão.
- **Engagement**: countdown 90s, HUD, check-in em silêncio 8s, modo manual push-to-talk; Dashboard exibe dados demo (marcar como tal até agregação real — B4).