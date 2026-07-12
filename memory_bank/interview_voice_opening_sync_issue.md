# Interview Voice Opening Sync Issue

## Original request

O usuário pediu que o módulo `interview` entregasse uma experiência de mock interview adaptativa, parecida com uma IA moderna de entrevista, com perguntas guiadas por perfil, descrição da vaga e regras, ajustando a conversa conforme as respostas.

## Approved plans

### Plan 1

- Implementar estado adaptativo da entrevista.
- Reescrever prompt e estratégia do entrevistador.
- Ajustar frontend para refletir o novo fluxo.

### Plan 2

- Corrigir falha de validação do fluxo de voz:
  - evitar texto fantasma;
  - remover duplicação entre `audio_start` e `transcript`;
  - fazer a primeira fala sair em áudio;
  - ajustar sample rate do áudio antes do envio.

## What was implemented

### Adaptive interview changes

- Sessão de entrevista passou a guardar:
  - `interview_phase`
  - `current_focus`
  - `covered_topics`
  - `candidate_signals`
  - `turn_count`
  - `max_turns`
- Foi criado `backend/app/services/interview_strategy.py`.
- O prompt `prompts/interview_coach/interview_prompt.txt` foi reescrito para comportamento de entrevistador real.
- REST e WebSocket passaram a usar a mesma estratégia adaptativa.

### Voice flow fixes attempted

- O backend passou a enviar áudio da primeira fala ao conectar o WebSocket.
- O frontend passou a tratar `audio_start` só como sinal de áudio, sem criar mensagem nova.
- O backend deixou de retornar `"[transcription unavailable]"` como se fosse fala do usuário.
- O frontend passou a fazer resample do áudio para `16kHz` antes de enviar ao backend.
- `backend/requirements.txt` foi atualizado com `edge-tts` e `faster-whisper`.

## Files created or changed

- `backend/app/models/interview.py`
- `backend/app/services/interview_strategy.py`
- `backend/app/services/interview_coach.py`
- `backend/app/api/interview.py`
- `backend/app/api/voice_interview.py`
- `backend/app/voice/agent.py`
- `prompts/interview_coach/interview_prompt.txt`
- `frontend/src/hooks/useInterview.ts`
- `frontend/src/hooks/useVoiceWebSocket.ts`
- `frontend/src/pages/Interview.tsx`
- `frontend/src/api/client.ts`
- `backend/requirements.txt`

## What tests the human ran

- Tentou subir backend e frontend localmente.
- Validou a tela da entrevista manualmente.
- Testou o início da entrevista e o comportamento do áudio.

## Exact failure symptoms reported by the human

### First failure

- O modelo não disse o texto inicial.
- Já apareceu um texto na tela da conversa.
- O áudio do usuário não foi capturado corretamente.
- Foi criado um texto que o usuário não disse.

### Second failure

- O texto aparece na tela antes de a IA começar a falar.

## What was already investigated

- Inspeção do fluxo entre:
  - `startInterview` REST
  - conexão WebSocket
  - evento `session_started`
  - evento `transcript`
  - evento `audio_start`
- Verificado que havia mistura entre:
  - pergunta inicial retornada pela API REST;
  - renderização imediata da timeline no frontend;
  - reprodução posterior do áudio via WebSocket.
- Verificado que o frontend consome `interview.messages` antes do áudio começar.
- Verificado que o backend envia `audio_start` para a primeira fala logo após `session_started`, mas a UI já tem a mensagem da primeira pergunta por causa do fluxo REST.

## What was already changed

- Removida mensagem estática inicial do frontend.
- A timeline passou a consumir eventos do WebSocket com deduplicação simples.
- O backend passou a sintetizar a primeira fala do entrevistador.
- O frontend deixou de tratar `audio_start` como nova mensagem.
- O fallback textual de transcrição indisponível foi removido.
- O áudio do microfone passou por resample para `16kHz`.

## Main challenges, assumptions, and suspected causes

### Main challenge

Sincronizar corretamente o momento em que a primeira pergunta aparece na tela com o momento em que a primeira fala realmente começa no pipeline de áudio.

### Assumptions

- O produto desejado parece exigir que o texto da IA apareça sincronizado com a fala, e não imediatamente no retorno REST.
- A primeira pergunta talvez devesse entrar na timeline apenas quando:
  - o áudio começar; ou
  - o WebSocket emitir um evento explícito de `assistant_transcript`.

### Suspected causes

1. `frontend/src/hooks/useInterview.ts` ainda injeta a primeira pergunta no estado `messages` assim que o REST `/interview/start` responde.
2. `frontend/src/pages/Interview.tsx` ainda faz `setMessages(interview.messages)` antes do áudio do WebSocket começar.
3. O contrato atual divide a abertura em dois canais:
   - texto inicial via REST;
   - áudio inicial via WebSocket.
4. O ideal talvez seja unificar a abertura:
   - ou o REST não retorna a pergunta renderizável;
   - ou o frontend só mostra a primeira pergunta quando receber um evento do WebSocket indicando início real da fala.

## Recommended next steps for another model or developer

1. Decidir um contrato único para a primeira pergunta.
2. Opção mais limpa:
   - REST `/interview/start` retorna `session_id`, `status`, `phase`, `focus`;
   - a primeira pergunta textual e sonora chega somente pelo WebSocket.
3. Alternativa:
   - manter a pergunta no REST, mas não renderizar `interview.messages` até receber `audio_start` ou `transcript` do assistant.
4. Revisar:
   - `frontend/src/hooks/useInterview.ts`
   - `frontend/src/pages/Interview.tsx`
   - `backend/app/api/interview.py`
   - `backend/app/api/voice_interview.py`
5. Se quiser UX realmente sincronizada, considerar:
   - evento dedicado `assistant_opening`;
   - renderização progressiva do texto ao começar o áudio.

