# Transferência: Qwen3.5 local pensa em voz alta (thinking vaza para o TTS)

Documento de transferência após a 2ª falha de validação da mesma tarefa
(regra de recuperação em `workflow_rules.md`). Para outro modelo ou
desenvolvedor continuar de onde parei.

## Pedido original
1. Erro `410 Gone` do modelo `openai/gpt-oss-120b` na NVIDIA (EOL em
   2026-09-03) — resolvido sem código (config já usava outro modelo).
2. Na sequência, com provider `local` + `Qwen3.5-9B` via llama.cpp em
   `http://127.0.0.1:41733/v1`, a entrevista transcrevia bem mas o coach
   falava *"no AI model is available"* (`call_llm() returned empty text`).

## Planos aprovados
- **Plano A (operacional)**: conferir modelo efetivo, resetar override só se
  ainda fosse `120b`, restart só se código antigo. Resultado: nenhum restart/
  reset feito (config já era `deepseek` e depois `Qwen`; backend já era atual).
- **Plano de recuperação (1ª falha)**: fallback de leitura em
  `_call_openai_compatible` — se `content` vier vazio, usar
  `reasoning_content`/`reasoning` e remover `<think>...</think>`. Aprovado com
  `OK` e implementado.

## O que foi implementado
- `backend/app/services/llm_client.py`: novo helper `_message_text()` +
  1 linha trocada no call site (`text = _message_text(...)`). Comportamento
  idêntico quando `content` vem preenchido.
- `backend/tests/test_llm_reasoning_fallback.py` (novo, 5 testes com HTTP
  falso): conteúdo normal, conteúdo vence raciocínio, fallback para
  raciocínio, strip de `<think>`, ambos vazios → `""`.
- Verificado só com `py_compile` (`COMPILE_OK`). Suite `pytest` e `ruff`
  **não** foram rodados pelo agente (regra do workflow) — ficaram como
  passos de validação humana.

## Arquivos criados ou alterados
- Alterado: `backend/app/services/llm_client.py`
- Criado: `backend/tests/test_llm_reasoning_fallback.py` (untracked no git)
- Nada mais foi tocado nesta tarefa.

## Testes que o humano rodou (evidência nos logs)
- Backend reiniciado às **07:43:29** (pid 49264), **depois** da edição
  (07:40) → o fix **está** no ar.
- Sessões de voz 07:46–07:51 com o Qwen (`session 0126c2f76603`):
  transcrição OK, `LLM call took ~13s`, mas as respostas enfileiradas para o
  TTS foram o raciocínio interno, ex.:
  - *"Okay, I need to respond as Alex, the interviewer and coach. The
    candidate started introducing themselves but their response was
    incomplete..."*
  - *"Thinking Process: 1. Analyze the Request: Role: Alex, thoughtful job
    interviewer and English interview coach..."*
  - *"The user wants me to act as Alex, the interviewer and coach, continuing
    the conversation..."*

## Sintomas exatos da falha (2ª validação)
O "vazio" sumiu, mas o coach **fala o próprio pensamento em voz alta** em
vez de falar a resposta da entrevista. O modelo não segue o envelope JSON
(`intent/answer_quality/advance/spoken_response/memory_updates`) e o
fallback de texto não-estruturado (`_spoken_from_unstructured`) repassa o
raciocínio inteiro ao TTS.

## O que já foi investigado
- `POST 41733/v1/chat/completions` ao vivo: HTTP 200 com `"content": ""` e
  texto em `"reasoning_content"` começando por `"Thinking Process:\n\n1.
  **Analyze the Request:**..."`; com `max_tokens` curto o raciocínio consome
  toda a cota (`finish_reason=length`).
- `/v1/models` local lista o Qwen com `"capabilities": ["completion"]`
  (só completion, sem `chat` explícito).
- Memory Bank: caso "empty-LLM fallback loop" (03/08, `bugs.md`/`backend.md`)
  e parser de envelope (`_parse_coaching_decision`,
  `_spoken_from_unstructured`, `sanitize_for_tts`) — nenhum deles espera
  prosa de raciocínio sem JSON.
- `git status`: além dos 2 arquivos desta tarefa, há outros modificados no
  worktree (não mexidos por mim — não commitar sem checar).

## O que já foi mudado
Só os 2 arquivos acima. Nenhum prompt, pipeline de voz, frontend ou config
foi alterado. `progress.md` **não** foi atualizado (sem validação).

## Desafios, suposições e causas suspeitas
1. O Qwen3.5 (thinking por padrão no llama.cpp/LM Studio) ignora o contrato
   JSON do prompt e raciocina em texto livre; o pipeline fala o que recebe.
2. Suposição: o servidor aceita desativar o pensamento via parâmetro
   (`enable_thinking: false` no estilo Qwen3 / `reasoning_effort` baixo) —
   **não verificado**; se rejeitar, precisa de plano B.
3. Risco do plano B (fatiar a "conclusão" do raciocínio com regex): frágil,
   pode cortar resposta real ou vazar pensamento parcial no TTS.

## Próximos passos recomendados (para quem assumir)
1. Confirmar no `backend/logs/app.log` se o campo que chega é `content` com
   prosa ou `reasoning_content` (define onde filtrar).
2. Tentativa 1 (limpa): enviar `enable_thinking: false` (ou equivalente do
   llama.cpp) **só para provider local** em `_call_openai_compatible` e
   validar 1 turno de voz — se o modelo responder direto no envelope JSON,
   fechar com testes + `pytest` + `ruff`.
3. Tentativa 2 (se 1 falhar): instrução curta no prompt local ("responda
   direto, sem mostrar raciocínio") + teste de voz.
4. Tentativa 3 (último recurso): extrair só a frase final do raciocínio no
   `_message_text` / `_spoken_from_unstructured`, com testes que garantam que
   pensamento nunca chega ao TTS.
5. Só após voz real OK: rodar `pytest` (esperado tudo verde, +5 testes novos),
   `ruff check .` (só preexistentes), atualizar `progress.md` (curto) +
   `backend.md`/`bugs.md` (detalhe) e fazer wrap-up.
