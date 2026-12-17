# Relatório final: prazo separado — aguardando validação humana

O relatório usava o prazo padrão de 25 segundos do cliente LLM. Agora
`get_report()` envia `INTERVIEW_REPORT_TIMEOUT`, padrão de 90 segundos.
Os limites das respostas durante a entrevista não foram alterados.
O valor configurável deve ser maior que zero e no máximo 110 segundos,
abaixo dos 120 segundos do cliente web. Não há novas dependências.

## Validar sem repetir a entrevista

1. Pare e inicie novamente o aplicativo pelo launcher.
2. Abra Settings. Selecione ChatGPT account novamente e o modelo usado na
   entrevista. A autorização OAuth fica salva; a seleção de provedor em runtime
   pode voltar ao padrão após reiniciar. Salve a configuração.
3. Se a tela de entrevista ainda mostrar o relatório com erro, clique em
   **Retry report** uma vez e aguarde até 90 segundos.
4. Se a interface perdeu a seleção da entrevista após reiniciar, abra esta
   URL no navegador para solicitar a análise da sessão salva:

   http://127.0.0.1:17400/api/interview/147c1cfd73b9/report

   Essa página exibe o relatório em formato de dados (JSON), com
   `overall_feedback`, notas, correções e transcrição. Isso confirma a geração,
   mas não restaura automaticamente o painel visual da sessão no frontend.
5. Se aparecer erro, copie a mensagem e as últimas linhas do log. Não repita
   a entrevista. A transcrição permanece salva para nova tentativa.

A solicitação usa a cota do modelo selecionado. Um prazo maior não garante
disponibilidade do provedor. Não foram executados testes nem solicitada uma
análise real pelo agente.

## Comandos para validação pelo usuário

No terminal, a partir da pasta do projeto:

```bash
cd backend
venv_backend/bin/python3 -m pytest -q tests/test_report_timeout.py
venv_backend/bin/ruff check app/core/config.py tests/test_report_timeout.py
```

Esperado: dois testes aprovados; a configuração de voz permanece intacta e
falhas não alteram a transcrição. Os testes usam respostas simuladas e não
consomem cota. Não foram executados automaticamente.
