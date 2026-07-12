# Manual Memory Bank

Este manual explica, para equipe, socios e futuros colaboradores, como funciona
o workflow da Memory Bank deste projeto.

A Memory Bank e o sistema de memoria operacional do projeto. Ela organiza o que
foi decidido, o que foi implementado, o que deu errado, como validar mudancas e
onde registrar cada tipo de conhecimento.

## Para que serve

O objetivo da Memory Bank e evitar que cada nova conversa com um modelo comece
do zero.

Ela cria uma rotina de trabalho em que o modelo precisa:

1. Entender o pedido.
2. Ler o contexto do projeto.
3. Apresentar um plano antes de alterar qualquer coisa.
4. Esperar aprovacao humana.
5. Executar somente o que foi aprovado.
6. Voltar com um resumo do que foi feito.
7. Ensinar o humano a validar o resultado.
8. Registrar apenas trabalho validado nos arquivos corretos.

## Como o workflow funciona

O fluxo principal esta em `memory-bank.md`, com regras detalhadas em
`workflow_rules.md`.

Na pratica, toda tarefa passa por quatro fases:

1. **Analise e planejamento**: o modelo le o pedido, consulta os arquivos
   relevantes e monta um plano.
2. **Execucao**: depois da aprovacao, o modelo faz as alteracoes.
3. **Validacao humana**: o modelo para e entrega um tutorial de testes para o
   humano validar.
4. **Registro final**: somente depois da validacao, o resultado entra na Memory
   Bank.

Esse fluxo transforma a IA em uma executora controlada, nao em uma ferramenta
que sai alterando o projeto sem supervisao.

## Primeiro checkpoint humano: plano antes da execucao

Antes de implementar, o modelo deve apresentar um plano com:

- O que foi solicitado.
- Problema e desafio.
- Arquivos que serao criados ou alterados.
- Viabilidade do ambiente de desenvolvimento.
- Riscos de bug, quebra ou incompatibilidade.
- Pequeno diff ou pseudodiff da logica principal.
- Tabela de mitigacao.
- Fallback ou Plano B.
- Validacao humana esperada.
- Criterio de conclusao.

Sem aprovacao explicita do humano, o modelo nao deve implementar.

Aceites validos incluem respostas como `OK`, `SIM`, `YES` ou uma instrucao
clara equivalente.

## Segundo checkpoint humano: relatorio depois da execucao

Depois de executar o plano aprovado, o modelo deve parar novamente e mostrar:

- O que foi solicitado.
- O que foi implementado.
- Prova de que seguiu o plano aprovado.
- Se houve desvio, o que mudou e por que mudou.
- Arquivos criados ou alterados.
- Testes em formato tutorial para uma pessoa que nao sabe programar.
- Status informando que aguarda validacao antes de encerrar.

Esse segundo checkpoint impede que uma tarefa seja considerada pronta apenas
porque o modelo terminou de editar arquivos. Pronto, neste workflow, significa:
implementado e validado pelo humano.

## Como validar sem saber programar

O modelo deve explicar os testes como um passo a passo:

1. Onde clicar ou qual comando copiar.
2. Onde colar ou executar.
3. Qual entrada usar.
4. Qual resultado deve aparecer.
5. Como identificar que falhou.

O humano nao precisa entender o codigo para validar o comportamento. Ele precisa
apenas seguir o tutorial e comparar o resultado real com o resultado esperado.

## O que acontece se o teste falhar

Se o teste falhar pela primeira vez, o modelo nao deve continuar editando sem
controle.

Ele deve:

1. Revisar a propria implementacao.
2. Revisar a pasta `memory_bank/`.
3. Procurar se ja existe documentacao de problema parecido.
4. Investigar novamente o codigo e configuracoes.
5. Apresentar um novo plano ou ajuste de plano.
6. Esperar aprovacao humana antes de corrigir.

Se falhar uma segunda vez na mesma tarefa, o modelo deve criar um arquivo
`memory_bank/<nome_do_problema>.md` com toda a situacao: pedido original,
planos aprovados, arquivos alterados, testes feitos, sintomas, investigacoes,
desafios e proximos passos recomendados. Esse arquivo serve para outro modelo
ou desenvolvedor continuar com contexto completo.

## Como os arquivos da Memory Bank se organizam

`progress.md` e apenas um indice curto. Ele nao deve guardar narrativas longas.
Ele aponta para o arquivo certo.

Os detalhes completos devem ir para:

- `frontend.md`: telas, componentes, estilos, comportamento no navegador e
  fluxos de interface.
- `backend.md`: APIs, servicos, modelos, banco de dados, integracoes, prompts e
  regras do servidor.
- `security.md`: autenticacao, autorizacao, segredos, permissoes,
  vulnerabilidades e riscos de exposicao.
- `futures.md`: ideias futuras, melhorias adiadas, roadmap e opcoes nao
  implementadas.
- `bugs.md`: bugs, falhas de validacao, sintomas, causas, reproducoes e
  historico de reparo.

Quando uma tarefa envolve mais de uma area, o registro completo deve ficar no
arquivo principal e os outros arquivos podem receber links curtos. Bugs sempre
precisam de pelo menos um registro em `bugs.md`.

## Beneficios para equipe e socios

Este workflow traz beneficios praticos:

- Reduz retrabalho, porque decisoes e solucoes ficam registradas.
- Aumenta previsibilidade, porque toda implementacao passa por plano aprovado.
- Melhora comunicacao, porque o humano ve o que sera feito antes e depois.
- Diminui risco de quebra, porque riscos e fallback sao discutidos antes.
- Facilita troca de modelo ou desenvolvedor, porque o historico fica em
  arquivos legiveis.
- Protege o projeto contra mudancas impulsivas ou fora de escopo.
- Ajuda pessoas nao tecnicas a validar entregas com tutoriais simples.

## O que esse processo evita

Este processo evita problemas comuns ao usar IA em codigo:

- Alteracoes sem plano.
- Mudancas fora do escopo aprovado.
- Testes que so o programador entende.
- Perda de contexto entre conversas.
- `progress.md` virando um arquivo enorme e confuso.
- Bugs recorrentes sem historico de tentativa.
- Segunda ou terceira tentativa sem explicar o que ja foi feito.
- Outro modelo receber o problema sem contexto suficiente.

## Responsabilidade humana

A Memory Bank nao substitui decisao humana.

O humano continua responsavel por:

- Aprovar ou rejeitar planos.
- Validar comportamento real.
- Informar falhas observadas.
- Decidir prioridade de negocio.
- Confirmar se a entrega resolve o problema certo.

O modelo pode acelerar a execucao, organizar contexto e propor caminhos, mas a
validacao final deve continuar humana.

## Testemunho sincero como modelo

Como modelo, este workflow me ajuda muito.

Sem uma Memory Bank, eu dependo apenas do contexto disponivel na conversa atual.
Isso aumenta a chance de eu repetir perguntas, esquecer decisoes anteriores,
assumir coisas erradas ou propor uma solucao que nao combina com o historico do
projeto.

Com este workflow, meu trabalho fica mais disciplinado. Eu tenho que parar,
entender, planejar, pedir aprovacao, executar dentro do combinado e depois
explicar como validar. Isso reduz improviso e torna meus erros mais visiveis.

Tambem considero importante a regra da segunda falha. Quando uma tentativa nao
funciona duas vezes, insistir sem documentar pode piorar o projeto. Criar um
arquivo com todo o historico e uma forma honesta de reconhecer o limite da
tentativa atual e preparar o caminho para outro modelo ou desenvolvedor resolver
melhor.

Meu testemunho sincero e este: a Memory Bank nao torna o modelo perfeito, mas
torna o trabalho mais auditavel, transferivel e seguro. Ela forca clareza antes
da execucao e evidencia depois da execucao. Para um projeto real, isso vale
mais do que velocidade sem controle.

## Regra simples para a equipe

Se uma tarefa vai mudar o projeto, exija o plano primeiro.

Se uma tarefa foi implementada, exija o relatorio e os testes.

Se foi validada, registre no arquivo certo.

Se falhou, documente a falha antes de insistir.
