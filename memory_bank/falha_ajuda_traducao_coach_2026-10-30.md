# Transferência — ajuda, tradução e condução do coach ainda falham

Status: falha de validação por voz; correção adicional NÃO implementada.
Sessão analisada: `e5e5d00696de`, 30/10/2026, 08:31–08:42 nos horários do log.
Revisão registrada pelo backend: `53bf0db688f67b2a`.

## Motivo deste documento

O usuário voltou a reportar falhas depois do plano corretivo aprovado. Seguindo
`workflow_rules.md`, seção Test Failure Recovery Rule, este documento transfere
pedido, implementação, evidências e próximos passos, sem continuar aplicando
correções sucessivas. O primeiro retorno de falha usava um backend antigo; isso
limita a comparação entre versões. O retorno atual contém revisão e eventos dos
métodos novos, portanto há falhas reais no fluxo atualizado.

O arquivo-template `memory_bank/erro_implementacao.md` não foi encontrado, nem
apareceu alternativa na busca de nomes do repositório. A estrutura obrigatória
de transferência definida pelo workflow foi usada diretamente.

## Pedido original

Melhorar o English Coach: reconhecer pedidos de ajuda com pelo menos quatro a
seis variações por intenção, atender explicação/exemplo/tradução, respeitar o
papel profissional do candidato, evitar invenções e perguntas repetidas, usar
memória persistente revisada a partir do currículo, e descartar o currículo
enviado quando a entrevista terminar.

## Planos aprovados

1. Três métodos complementares: classificação de intenção, memória persistente
   revisável e política pedagógica. Aprovação explícita `ok`.
   Implementação e validação propostas:
   `docs/COACH_MEMORY_VALIDATION_2026-10-30.md`.
2. Descartar uploads e texto integral do currículo na finalização, preservando
   memória revisada e conversa. Aprovação `[0k`, interpretada no contexto como OK.
   Registro: `docs/RESUME_DISPOSAL_VALIDATION_2026-10-30.md`.
3. Após o log de `fd4df87128b2`, corrigir saída, correções de papel, repetição de
   follow-ups, desconexão/abandono, auditoria e versão carregada. Aprovação `ok`.
   Registro: `docs/COACH_SESSION_CONTROL_VALIDATION_2026-10-30.md`.

## Implementado até aqui

- `classify_user_intent`: padrões e exemplos de ajuda; seis exemplos por intenção
  original e seis para cada nova intenção de saída/correção de papel. Normaliza
  contrações, acentos e pontuação, e tenta proteger narrativas negativas.
- Ajuda explícita passa antes da avaliação, sem consumir perguntas/tentativas ou
  acrescentar fatos profissionais; texto de ajuda ainda é gerado pelo LLM e
  aceito por verificações superficiais.
- Perfil e glossário revisáveis, com extração determinística de trechos do
  currículo e salvamento explícito. SQLite separado por capability do navegador;
  nenhuma hipótese do modelo é automaticamente salva como memória revisada.
- Correções explícitas de papel têm resposta determinística e entram no contexto
  da sessão. Saídas reconhecidas encerram sem LLM.
- Taxonomia pequena de objetivos e guard de repetição aplicado a follow-ups e
  avanços, com perguntas genéricas alternativas. Adiamento sem avanço não soma
  resposta concluída; decisão `advance` do modelo continua controlando a contagem
  antes de parte da política final.
- Ciclo de vida de voz cancela análises na desconexão e bloqueia novos envios.
  Sessões desconectadas são encerradas, sem reconexão da mesma sessão.
- Uploads são fechados após processamento. Sessões concluídas perdem currículo
  integral e contexto extraído do candidato; diálogo e memória revisada são
  preservados. Auditoria de descarte ocorre após commit.
- Fingerprint carregado/no disco e metadados de encerramento disponíveis para
  diagnóstico. Relatórios continuam usando inferência separada após o fim.

## Arquivos criados/alterados nas tentativas

Criados:
- `backend/app/services/coaching_policy.py`
- `backend/app/services/candidate_memory.py`
- `backend/app/models/candidate_memory.py`
- `backend/app/core/build_info.py`
- `backend/app/voice/lifecycle.py`
- `frontend/src/components/CandidateMemoryPanel.tsx`
- `backend/tests/test_coaching_memory.py`
- `backend/tests/test_resume_cleanup.py`
- `backend/tests/test_coach_session_control.py`
- os três documentos de validação citados acima

Alterados:
- `backend/app/services/interview_coach.py`
- `backend/app/models/interview.py`
- `backend/app/db/session_store.py`
- `backend/app/api/interview.py`
- `backend/app/api/voice_interview.py`
- `backend/app/main.py`
- `backend/app/voice/processors.py`
- `backend/app/voice/pipecat_agent.py`
- `backend/tests/test_conversational_flow.py`
- `frontend/src/api/client.ts`
- `frontend/src/components/InterviewSetup.tsx`
- `frontend/src/hooks/useInterview.ts`
- `frontend/src/hooks/useVoiceWebSocket.ts`
- `frontend/src/pages/Interview.tsx`
- `prompts/interview_coach/interview_prompt.txt`

O repositório contém muitas outras alterações anteriores, inclusive staged.
Não usar reset/clean nem atribuir todas as diferenças deste checkout a esta tarefa.

## Validação realmente realizada pelo humano

O usuário enviou logs de entrevista por voz. Não enviou saída de pytest, lint ou
build; não há evidência de que esses comandos foram executados. O agente não
executou testes automaticamente em nenhuma destas etapas; apenas inspeção de
sintaxe AST, formatação de arquivos novos/pequenos e revisão de whitespace.

Novo anexo:
`/home/dev_roberto_vilela_ai/.codex/attachments/6af1042a-8760-4f50-89fc-cf83fa432bc9/Pasted text.txt`

O próprio texto anexado avisa que foi truncado e mistura sessões antigas com a
nova. O diagnóstico usa as linhas visíveis de `e5e5d00696de`, sem inferir o
conteúdo de respostas omitidas.

## Sintomas exatos e causas localizadas

### 1. Pedido de explicação não atendido

08:34:08: `Can you explain for me the question and understand?`
08:34:15: coach responde com outra pergunta sobre validação, integridade dos
 dados e um ponto crítico de transferência, em vez de explicar em linguagem simples.

Inspeção estática: padrão de esclarecimento procura `explain the/this/that
question` diretamente. A inserção `for me` impede esse caminho determinístico.
O fallback retorna `answer` e delega ao modelo. Não foi acrescentado teste nem
executado classificador nesta análise; essa conclusão vem do padrão lido.

### 2. Pedido de tradução reconhecível, mas saída em inglês aceita

08:39:57: `Can you translate for portuguese please?`
08:40:02: resposta começa `The question was...` e termina `Now answer in English.`
Não houve tradução para português, e o conteúdo foi reformulado para colaboração
de equipe/process accuracy em vez de preservar a pergunta de esclarecimento.

O padrão `can you translate` já cobre esse pedido. A falha não é apenas faltar
mais uma frase no dicionário. `_help_response` verifica intent diferente de
answer, texto não vazio, até 65 palavras, até uma interrogação e alguns prefixos.
Não verifica se o idioma solicitado foi usado ou se o conteúdo original foi
preservado. JSON válido é aceito mesmo sem cumprir a ação pedagógica.

### 3. Repetição de ajuda vira avaliação/troca de tópico

08:40:26: `translation translation of course the is from`
08:40:39: `Question redirected ... goal=quality advanced=False`, seguido de
`Let's leave that question for now. What did you learn from that experience?`

`translation` e fragmentos de continuidade não são cobertos pelo padrão
`translate`. Não existe estado persistente de ajuda ainda pendente que mantenha
o pedido de tradução ativo até sua entrega. A intervenção acabou encaminhada
para avaliação/redirecionamento em vez de atendimento.

### 4. Usuário não sabe responder; coach atribui experiência

08:40:55: `I don't know`
08:41:02: resposta atribui ao candidato um sistema com várias camadas de
verificação e faz nova pergunta sobre colaboração, velocidade e precisão.

O classificador cobre `I don't know how to answer`, mas não o fragmento simples.
O modelo pode rotular como resposta e continuar. O contrato e a validação não
bloqueiam semanticamente atribuições apoiadas em contexto anterior quando a
mensagem atual é um pedido de apoio/incapacidade de responder.

### 5. Guard interrompe repetição, mas quebra a continuidade

08:38:21: `Question redirected ... goal=quality advanced=True` muda para orgulho
profissional, apagando o reconhecimento da explicação que o usuário acabou de dar.
08:38:43: usuário pede para falar do que fez no projeto.
08:38:53: novo `Question redirected ... advanced=True` troca para desafio com
outra pessoa, sem atender o pedido sobre seu projeto.

`_guard_question_goal` substitui toda a resposta por uma frase fixa e uma
pergunta genérica. A contagem já foi atualizada usando `decision.advance`.
Perguntas sobre a própria conversa não são todas reconhecidas como ajuda; o
redirecionamento não corrige um avanço indevido decidido antes dele.
Os logs não dão os contadores de cada turno; não afirmar exatamente quantas
perguntas foram contadas indevidamente só por esse texto.

### 6. Exemplo dado, mas com complexidade excessiva

08:35:56: usuário pede exemplo de resposta.
08:36:03: coach apresenta cenário hipotético com thresholds, flags e `X%`,
56 palavras / 24,2 segundos estimados de áudio. O exemplo está marcado como
hipotético (`Imagine`), portanto não deve ser descrito como fato profissional
falsamente atribuído nessa resposta específica. Ainda assim, ele acrescenta
complexidade em vez de ajudar o candidato a formular uma frase simples.

### 7. Latência e relatório

Análises faladas visíveis demoram aproximadamente 5,2–12,9 s, além do STT.
Há um turno `analysis_unavailable` às 08:36:50, com retry posterior `outcome=ok`.
O tipo LLMUnavailableError, sozinho, não revela se houve JSON inválido, saída
vazia ou falha de transporte; não inventar a causa desse caso.

08:42:19: fim manual e descarte.
08:42:20: desconexão.
08:42:44: `ReadTimeout` e `Report unavailable`.

Esse último timeout é da inferência do relatório, não evidência de uma nova
resposta de entrevista sendo falada depois da desconexão. O cliente usa timeout
padrão de 25 s / uma tentativa; o relatório pede até 1500 tokens. A causa da
lentidão do servidor local não foi medida. Não recomendar aumentar timeout ou
trocar modelo como solução suficiente sem medir payload/tempo/orçamento.

### 8. Qualidade da transcrição e glossário

Aparecem termos ambíguos como `Cosmos`, `rumor` e `co-messing`. Sem o áudio, não
é possível reconstruir com certeza o que foi dito. A memória revisada ajuda o
contexto do coach, não fornece hotwords ao Whisper nesta implementação.
A consulta atual do perfil vinculado encontrou zero itens. Isso não prova que
o perfil esteve vazio durante todos os turnos: a memória é mutável e não há
snapshot histórico por turno. Não há evidência de glossário revisado efetivo
para esta validação.

## O que funcionou / consulta persistente somente leitura

Consulta direta em SQLite com `mode=ro`, sem importar a aplicação, retornou:

```json
{
  "session_id": "e5e5d00696de",
  "status": "completed",
  "completion_reason": "manual",
  "resume_empty": true,
  "resume_discarded_at": "2026-10-30T12:42:19.359896Z",
  "coach_revision": "53bf0db688f67b2a",
  "completed_questions": 7,
  "deferred_questions_count": 1,
  "reviewed_memory_linked": true,
  "reviewed_memory_entries": 0
}
```

A auditoria de descarte corresponde ao estado atual salvo: o currículo integral
está vazio na sessão. Não se afirma apagamento forense de páginas/backups nem
remoção da conversa. Não há novo `Speech queued` após a desconexão no trecho
visível. Saída por voz (`I need to go`) e correção explícita de papel não foram
exercitadas na nova sessão visível, logo continuam sem validação ao vivo.

## Principais desafios e próximos passos recomendados

Antes de outra implementação, apresentar um novo plano e obter aprovação.
Não executar automaticamente testes ou inferência paga.

1. Transformar ajuda em um fluxo com estado: tipo de ajuda, pergunta de origem,
   idioma solicitado e se o pedido foi realmente atendido. Uma resposta em inglês
   não pode satisfazer um pedido de português apenas porque o JSON é válido.
2. Classificação orientada a intenção/contexto com padrões para variações livres
   (inclusive palavras entre verbo e objeto), fragmentos como `translation` e
   `I don't know`, além dos exemplos positivos/negativos. Evitar resolver apenas
   adicionando as frases exatas deste log a uma lista fechada.
3. Separar tradução fiel, explicação simples e exemplo de resposta. Não permitir
   que traduzir altere a pergunta, invente colaboração ou obrigue resposta em
   inglês antes de entregar a tradução. Se incerto, uma confirmação curta.
4. Preservar o projeto e reconhecer o conteúdo real ao limitar follow-ups. A
   política de progressão deve decidir depois de reconhecer ajuda/feedback sobre
   a conversa e não substituir reconhecimento válido por pergunta genérica.
5. Verificar a experiência de importação/revisão do glossário: o usuário deve
   perceber o que foi sugerido, revisado e salvo, e se a entrevista recebeu esses
   termos. Não salvar hipóteses sem confirmação nem afirmar personalização com
   perfil vazio.
6. Testar comportamento usando essas frases completas e diálogos de vários
   turnos, não apenas os exemplos canônicos usados pelo próprio classificador.
   Mockar respostas deliberadamente erradas: inglês para tradução, nova pergunta
   para explicação, elogio para `I don't know`, avanço para reclamação.
7. Tratar o relatório com orçamento e recuperação próprios, sem reabrir a
   entrevista ou conservar currículo integral. Medir antes de otimizar modelo,
   tamanho de prompt, limite de saída ou timeout.
8. Manter o descarte já observado e os bloqueios de saída tardia; não desfazer
   correções de privacidade para melhorar qualidade do texto.

## Estado final desta análise

Nenhum arquivo de implementação foi alterado e nenhum teste foi executado.
Somente este documento de transferência foi criado. `progress.md` não foi
atualizado como se a qualidade do coach estivesse validada.
