# English Coach RMV — entrega para validação humana (29/10/2026)

Status: implementação disponível no working tree; validação funcional pendente.
Nenhum pytest, ruff, build ou teste por voz foi executado pelo agente nesta entrega.
Foram feitas somente leitura/revisão de código, análise sintática sem imports de
Python e parsing sintático de TypeScript/TSX, além de `git diff --check`.

## Pedido e aderência ao plano aprovado

Consolidar o coach profissional a partir do histórico de falhas de julho a outubro,
incluindo a sessão 7bd637e87755. O usuário aprovou o plano com “entregue”.

| Frente aprovada | Implementação entregue |
|---|---|
| Continuidade | Resposta e identificador de turno persistidos antes da inferência; lock por sessão; cancelamento restaura snapshot completo; reanálise reutiliza o turno; falha técnica mantém a entrevista aberta |
| Coaching | Envelope obrigatório antes do avanço; apenas conteúdo final do provedor; sem promoção de reasoning; remoção de elogio literal e correção determinística baseada em transcrição ambígua; pergunta atual sincronizada com a fala; última resposta completa no prompt |
| Configuração | Troca de provedor limpa modelo na UI e não reaproveita a chave de outro; rejeição de GGUF em cloud; saúde confere modelo listado; inferência curta verifica JSON antes de iniciar |
| Experiência | Erro visível na sessão; Retry saved answer via RTVI; reconexão usa a mesma sessão; fim manual preserva ID e abre relatório; retry de relatório explícito, sem loop; nova entrevista limpa estado |
| Evidência | Logs por turno: atraso de transcrição após VAD, análise, preparação dos modelos e duração estimada da fala; regressões novas e atualizadas |
| Dados honestos | HUD e Dashboard deixam de apresentar notas, CEFR, progresso e sessões fictícias; falhas de Writing/relatório não são notas zero nem avaliações de sucesso |

## Decisões e desvios divulgados

- O fallback automático para outro provedor foi retirado. Uma falha agora mantém a
  configuração escolhida e oferece recuperação explícita; isso evita mudança
  silenciosa de modelo/contexto e a multiplicação de retries.
- Não foi feita troca automática de Whisper ou download/instalação de modelos.
  O orçamento padrão da análise é 30 s (`INTERVIEW_RESPONSE_TIMEOUT`), com uma
  tentativa HTTP por chamada. Retry de conteúdo vazio continua dentro desse
  orçamento global. O teste de prontidão tem limite global de 20 s.
- A escalada automática de respostas fracas passa pelo contrato normal do coach,
  que recebe número de tentativas e estágio. Pedido explícito de exemplo mantém
  geração dedicada com fatos da sessão e envelope obrigatório. Palavras-chave
  locais não forçam avanço contra a decisão estruturada.
- Agregação histórica real não foi construída: o Dashboard apresenta um estado
  sem avaliação agregada. Não atribui fluência/CEFR sem medição.
- Nenhuma regra de prompt editor foi alterada: prompts continuam em arquivo.
- Nenhum serviço foi reiniciado. O código só estará carregado depois do restart.
- Alterações preexistentes, index e worktree secundário foram preservados.
- Memory Bank permanece sem novas entradas até aprovação da validação humana.

## Arquivos desta entrega

Backend:
- `backend/.env.example`
- `backend/app/core/config.py`
- `backend/app/core/runtime_config.py`
- `backend/app/models/interview.py`
- `backend/app/db/session_store.py`
- `backend/app/services/llm_client.py`
- `backend/app/services/interview_coach.py`
- `backend/app/services/writing_coach.py`
- `backend/app/api/interview.py`
- `backend/app/api/llm_config.py`
- `backend/app/voice/processors.py`
- `backend/app/voice/pipecat_agent.py`
- `prompts/interview_coach/interview_prompt.txt`

Frontend:
- `frontend/src/api/client.ts`
- `frontend/src/hooks/useInterview.ts`
- `frontend/src/hooks/useVoiceWebSocket.ts`
- `frontend/src/pages/Interview.tsx`
- `frontend/src/pages/Settings.tsx`
- `frontend/src/pages/Dashboard.tsx`
- `frontend/src/pages/Writing.tsx`
- `frontend/src/components/HUDPanel.tsx`
- `frontend/src/components/Sidebar.tsx`
- `frontend/src/components/WelcomeCard.tsx`

Regressões/documentação:
- `backend/tests/test_turn_recovery.py` (novo)
- `backend/tests/test_conversational_flow.py`
- `backend/tests/test_llm_reasoning_fallback.py`
- `backend/tests/test_writing.py`
- Este documento.

## 1. Verificações de código — executar pelo humano

Abra um terminal e execute:

```bash
cd '/mnt/projetos/English Coah - RMV/backend'
python3 -m pytest -q
python3 -m ruff check .
```

O launcher atual usa o Python do sistema quando `venv_backend` não existe.
Se você recriou esse ambiente, use `venv_backend/bin/python3` no lugar de
`python3`. Se faltar módulo, registre o erro de dependência antes de prosseguir.

Esperado: pytest sem falhas. O histórico registra dívida anterior de ruff;
compare cada diagnóstico com o diff e envie a saída integral. Não execute
`ruff --fix`, `git clean` ou reset destrutivo como parte desta validação.

Em outro terminal:

```bash
cd '/mnt/projetos/English Coah - RMV/frontend'
npm run build
```

Esperado: TypeScript e Vite concluírem sem erros. Parsing sintático feito pelo
agente não substitui esta checagem de tipos/build.

## 2. Carregar a versão nova

Use as entradas existentes “Parar” e “Iniciar” do app. Alternativamente, feche
os processos antigos e inicie em terminais separados:

```bash
cd '/mnt/projetos/English Coah - RMV/backend'
python3 -m uvicorn app.main:app --port 17400
```

```bash
cd '/mnt/projetos/English Coah - RMV/frontend'
npm run dev
```

Não use `--reload` com voz. Abra http://localhost:5174 e recarregue a página.

## 3. Modelo e configuração

1. Abra Settings. Selecione o provedor real.
2. Informe URL e chave quando necessária; clique “List models”. Escolha um ID
   devolvido pelo servidor e salve.
3. Clique “Validate saved model”. Esperado: “Model ready” e tempo observado.
4. Se a validação falhar, confira URL, modelo e logs. A entrevista deve explicar
   a falha antes de abrir uma sessão de voz.
5. Troque de local para cloud. Esperado: o modelo local não permanece selecionado;
   a chave de outro provedor não é reutilizada. Um caminho GGUF não pode ser salvo
   como modelo cloud.

Essa validação executa uma inferência pequena e pode consumir cota do provedor.
O indicador de saúde indica disponibilidade; o botão verifica inferência.

## 4. Conversação por voz

1. Abra Interview, envie currículo e vaga/persona e inicie.
2. Responda: “In my last project, I created a dynamic checklist for client
   intake. It organized the documents and reduced case preparation from fifteen
   days to three or four days.”
3. Esperado: reconhecer o conteúdo e fazer no máximo uma pergunta pertinente.
   Nunca falar “Good detail on” com transcrição literal, JSON ou raciocínio.
4. Faça uma pausa natural de 2–3 s durante outra resposta. Esperado: não receber
   check-in no meio da fala. Complete a resposta antes de 90 s.
5. Peça “Please repeat the question.” Esperado: repetir a pergunta atual sem
   consumir pergunta concluída.
6. Peça uma explicação/tradução. Esperado: ajudar sem contar uma resposta fraca.
7. Peça “Can you give me an example?” Esperado: exemplo baseado em fatos fornecidos,
   sem inventar empresa, ferramenta ou métrica.
8. Dê uma resposta curta; depois reformule com mais clareza. Esperado: coaching
   curto, sem exigir inglês perfeito ou uma métrica obrigatória.
9. Repita o fluxo no modo manual: fale e use o botão/avatar do coach para concluir
   o turno. Esperado: análise somente após concluir o turno.

## 5. Recuperação sem repetir a resposta

1. Depois de iniciar a entrevista, torne o servidor LLM temporariamente
   indisponível, mantendo backend e navegador ativos.
2. Responda uma vez. Esperado: em até o orçamento configurado, orientação de
   recuperação; a sessão não é marcada como concluída e a resposta fica salva.
3. Restabeleça o LLM e clique “Retry saved answer”. Não fale de novo.
4. Esperado: uma análise, uma resposta do usuário no histórico e avanço no máximo
   uma vez. Microfone e contador voltam ao próximo turno após a fala do coach.
5. Para conferir persistência, reinicie só o backend durante uma falha pendente,
   mantendo a página aberta. Use “Reconnect to saved session”, depois reanalise.
6. Esperado: mesma sessão e resposta recuperadas do SQLite. Se o disco falhar, a
   interface deve avisar que não conseguiu salvar e pedir para manter a página
   aberta; não deve prometer persistência.

## 6. Encerramento, relatório e segunda sessão

1. Clique “Finish and view report”. Esperado: manter conversa e ID, encerrar a
   sessão e apresentar o relatório quando a análise terminar.
2. Se o LLM estiver indisponível, esperado: erro e “Retry report”; nenhuma nota
   inventada e nenhuma repetição automática contínua de requisições.
3. Restabeleça o modelo e tente o relatório novamente.
4. Clique “Start a new interview”. Faça outra sessão e confira que mensagens,
   relatório e erros da anterior não aparecem na nova.
5. Confira que Dashboard e HUD não mostram notas fixas nem identidade “Alex Chen”.
6. Em Writing, teste um texto válido. Depois simule LLM indisponível: o texto deve
   permanecer no editor e a falha não deve virar nota zero.

## Critério de aceite e limites

A entrega fica validada quando pytest/build forem aprovados pelo humano e o roteiro
por voz confirmar continuidade, uma pergunta por vez, ausência de raciocínio falado,
recuperação da resposta salva, encerramento com relatório e duas sessões isoladas.
Tempos reais dependem do modelo e da máquina; não há promessa de latência ainda
medida. O banco SQLite mantém compatibilidade por novos campos com defaults.
Locks são locais ao processo: este app local deve continuar com um único worker.
Reconectar preserva a sessão no backend; recarregar a página inteira ainda não é
um navegador de histórico de sessões.

Envie a saída dos comandos e, se houver falha por voz, horário, ID da sessão e
sintoma. O próximo passo é validar; `progress.md` só será atualizado depois disso.
