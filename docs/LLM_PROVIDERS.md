# Provedores de modelos — implementação aguardando validação humana

As opções em Settings são NVIDIA, Local, OpenAI API, Google Gemini, ChatGPT
account, OpenCode e Custom. Entrevistas, Writing e relatórios compartilham o
mesmo cliente. Whisper/Kokoro continuam locais. Não há troca silenciosa de
provedor quando uma conexão falha.

## Preparar o backend

Foi acrescentado `PyJWT[crypto]>=2.10,<3` para verificar assinaturas de identidade.
O launcher atual prefere `backend/venv_backend` e usa o Python do sistema quando
esse ambiente não existe. Para preparar o ambiente que o launcher reconhece,
execute a partir da raiz do projeto:

```bash
cd backend
python3 -m venv --system-site-packages venv_backend
venv_backend/bin/python3 -m pip install -r requirements.txt
```

Se `venv_backend` já existir, execute somente a instalação de requirements nele.
Depois use o launcher Iniciar normalmente. Alternativamente, inicie apenas o
backend nesse terminal:

```bash
venv_backend/bin/python3 -m uvicorn app.main:app --host 127.0.0.1 --port 17400
```

Encerre primeiro a instância antiga pelo launcher Parar. Não use `--reload`.
Inicie o frontend normalmente (`npm run dev` em `frontend/`) e abra
http://localhost:5174 e clique em Settings no menu. Ajuste a porta se o Vite informar outra.

## Google Gemini

1. Crie uma chave em https://aistudio.google.com/apikey.
2. Selecione Google Gemini em Settings e informe a chave.
3. Clique **List models**, escolha um modelo de texto, depois **Save**.
4. Clique **Validate saved model**: deve aparecer `Model ready` com a latência.

A listagem não garante cota gratuita: confira modelo, limites e tratamento dos
dados do seu projeto no AI Studio. A cota da API é separada do aplicativo Gemini.
O adaptador usa `generateContent`, descarta partes de pensamento e recusa
respostas truncadas/bloqueadas.

## Conta ChatGPT

Requer execução local, `LOCAL_ONLY=true`, backend na mesma máquina do navegador
em `127.0.0.1:17400`, dependências instaladas e conta elegível para uso do plano.
Não exige chave de API.

1. Selecione **ChatGPT account** e clique **Continue with ChatGPT**.
2. Abra o link **Open ChatGPT sign-in** e autorize o uso do plano.
3. Depois da confirmação, volte à aba Settings. O foco atualiza o status.
4. Clique **List models**, escolha um modelo, **Save**, **Validate saved model**.
5. Use **Disconnect** para remover as credenciais locais. Revogue também o
   acesso nas configurações do ChatGPT se quiser encerrar a autorização remota.

Login usa state, nonce, PKCE S256 e validação da assinatura do ID token via JWKS.
Tokens ficam em `chatgpt_connection.json`, ao lado do SQLite de sessões (por
padrão `backend/data/`), com gravação atômica e permissão 0600. Não são retornados
à interface. A renovação usa o refresh token. Reiniciar o backend preserva a
conexão OAuth, mas a seleção do provedor continua sendo uma configuração de
runtime: selecione novamente ou configure os defaults no `.env`.

Esta é uma aplicação local de um usuário; não há separação de contas por usuário
web. O callback é fixo em
`http://127.0.0.1:17400/api/llm/chatgpt/callback`. Nova autorização só substitui a
conexão ativa depois de validar identidade e permissão. A inferência usa Responses
com streaming, `store=false`, e só aceita saída após `response.completed`.
Não importa histórico/memórias do ChatGPT e não utiliza sua interface de voz.

Se o provedor negar elegibilidade, consentimento ou registro, não há conexão
ativada. Use outra opção ou conecte sua conta no OpenCode quando suportado.

## OpenCode 2.x

O binário presente durante a implementação informou **v2.2.4**. A integração usa
`GET /api/model` e `POST /api/experimental/generate/text`, não a API antiga V1.
A geração é stateless e não inicia sessões de programação nem ferramentas.
Por ser uma API experimental, versões futuras podem exigir ajuste do adaptador.

1. Em um terminal, entre na pasta dedicada:

```bash
cd "/mnt/projetos/English Coah - RMV/tools/opencode-coach"
opencode
```

2. No OpenCode, use `/connect` para autorizar os provedores desejados e `/models`
   para verificar disponibilidade. Saia da interface quando terminar.
3. Nesse mesmo diretório, inicie um servidor dedicado com uma senha de sua
   escolha, mantendo a janela aberta:

```bash
read -r -s -p 'Senha do servidor OpenCode: ' OPENCODE_PASSWORD
export OPENCODE_PASSWORD
opencode serve --hostname 127.0.0.1 --port 4096
```

4. Em Settings, selecione **OpenCode**, URL `http://127.0.0.1:4096`, informe a
   senha do servidor e clique **List models**.
5. Selecione `provedor/modelo`, **Save**, depois **Validate saved model**.

A pasta dedicada contém configuração e perfil com todas as permissões negadas,
como defesa adicional para uso manual. A inferência do Coach chama diretamente
a rota stateless do servidor; não depende desse perfil nem altera a configuração
global do OpenCode. Credenciais dos provedores são gerenciadas pelo próprio
OpenCode. A senha do campo Settings é Basic Auth local, não a chave do modelo.
Cada provedor mantém os próprios limites e regras de uso; OpenCode não soma nem
fornece cotas universais. Não conectar planos restritos a programação sem verificar
se permitem entrevistas. Não há rotação automática de contas ou provedores.

## Validação humana

Não foram executados pytest, ruff, build, inferências pagas ou login de contas
pelo agente. Depois de instalar dependências, execute:

```bash
cd backend
venv_backend/bin/python3 -m pytest -q tests/test_provider_adapters.py
venv_backend/bin/python3 -m pytest -q
venv_backend/bin/ruff check app/services/provider_adapters.py app/services/chatgpt_auth.py app/services/llm_client.py app/api/llm_config.py app/core/runtime_config.py tests/test_provider_adapters.py
```

No frontend:

```bash
cd frontend
npm run build
```

Esperado: testes verdes e build sem erro. Eventuais dívidas de lint anteriores
precisam ser diferenciadas das alterações desta tarefa.

Para cada opção conectada, faça uma entrevista curta, solicite relatório e use
Writing. Verifique resposta natural, relatório disponível e nenhuma saída de
raciocínio/JSON falada. Volte a NVIDIA/Local e repita a validação para conferir
compatibilidade. A geração de validação, entrevista e relatório consome cota.

Cenários de falha: chave errada → mensagem de autenticação; servidor OpenCode
parado → indisponível; cota esgotada → aviso, sem migrar para outro modelo;
login cancelado → conta anterior preservada; disconnect → ChatGPT deixa de
validar; reinício → OAuth preservado e nenhuma chave exposta em GET /api/llm/config.

## Referências

- https://ai.google.dev/api/generate-content
- https://ai.google.dev/gemini-api/docs/rate-limits
- https://developers.openai.com/siwc/token-sharing-open-source/sign-in
- https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference
- https://opencode.ai/docs/api
- https://opencode.ai/docs/migrate-v1/
