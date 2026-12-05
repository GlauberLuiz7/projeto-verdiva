# CLAUDE.md — Projeto Verdiva

Contexto do projeto para qualquer sessão do Claude (web, desktop ou outro computador).
Fonte: conversas com o Glauber (out–nov/2026), histórico do git e o código.

## Como trabalhar aqui (leia primeiro)

- **Este arquivo é a memória do projeto.** Antes de mudar qualquer coisa, leia-o. Depois de cada mudança,
  atualize-o **no mesmo commit**: acrescente uma linha em "Histórico de alterações" e ajuste regras,
  decisões ou pendências que mudaram.
- **O repositório está ligado ao site em produção.** Push na `main` publica na Vercel na hora
  (https://projeto-verdiva.vercel.app). Teste antes de commitar.
- Só faça commit/push quando o Glauber pedir. Sem segredos no repositório: senhas, tokens e strings de
  conexão ficam nos `.env*` (ignorados pelo git). Cite só o NOME da variável.
- Nunca mexa no banco de produção sem autorização explícita. Nunca importe o `verdiva.sql` completo num
  banco com dados (ele tem `DROP TABLE`).
- Responda em português, de forma direta. O Glauber usa Windows + VS Code + PowerShell: comandos para ele
  rodar devem estar em sintaxe de PowerShell (`;` em vez de `&&`).

## Visão geral

- **Verdiva**: plataforma web de acompanhamento nutricional. É o **projeto final (TCC) de faculdade** do Glauber,
  sem empresa constituída (sem CNPJ).
- **Quem usa:**
  - **Profissional**: nutricionista (com CRN) ou estudante de nutrição (sem CRN). Cadastra e acompanha
    clientes: anamnese, avaliação corporal, calculadoras, base de alimentos, plano alimentar, meta de água
    e diário de refeições.
  - **Cliente**: vê o plano, registra refeições, acompanha a evolução e escolhe o nutricionista pelo CRN.
- **Objetivo:** centralizar o atendimento nutricional. O diferencial é a **IA que analisa a foto da refeição**
  (Gemini, do Google) e estima os alimentos e as gramas; os nutrientes vêm da TACO.
- Baseado no "Levantamento de Requisitos da Plataforma de Nutrição" (RF01–RF11, RNF01–05, RN01–05).
  Na conferência de 10/11/2026: ~72% no total; RF 85%, RNF 92%, RN 26%.

## Stack e estrutura

| Camada | Tecnologia |
|---|---|
| Frontend | React 19 + Vite 6, roteador próprio (History API), CSS puro em um arquivo |
| Backend | Flask 3, Flask-SQLAlchemy, Flask-JWT-Extended, Flask-Mail, PyMySQL |
| Banco | MySQL 8 no desenvolvimento; **TiDB Cloud Starter** (MySQL compatível, grátis, SSL) em produção desde 30/11/2026 |
| Deploy | Vercel (Services: frontend + backend) |
| Testes | pytest (SQLite em memória) |

```
projeto-verdiva/                  raiz do repositório (vercel.json, CLAUDE.md)
└─ projeto-verdiva-main/
   ├─ backend/
   │  ├─ app.py                   create_app(): registra os blueprints, erros JSON, /health e /health/db
   │  ├─ vercel_app.py            entrada na Vercel: tira o prefixo /api antes do Flask
   │  ├─ config.py                lê o .env (banco, JWT, e-mail, SSL)
   │  ├─ security.py              @papel_requerido("cliente"|"nutricionista") → g.usuario_id, g.tipo_usuario
   │  ├─ validators.py            CPF (dígitos verificadores), CRN (normaliza para CRN-3/12345)
   │  ├─ models/                  um arquivo por tabela (cliente, nutricionista, plano, refeicao, cpf_registro…)
   │  ├─ routes/                  blueprints: autenticacao, recuperacao_senha, conta, cliente_conta,
   │  │                           profissional, vinculo, nutricionistas, alimentos, planos, refeicoes
   │  │                           comum.py = helpers e serializers compartilhados (evita import entre blueprints)
   │  ├─ services/                codigos (hash de código), email_service, nutricao (cálculo de nutrientes),
   │  │                           ia_foto (Gemini + ligação com a TACO + assinatura do resultado)
   │  ├─ scripts/                 importar_taco.py, verificar_banco.py, verificar_api.py
   │  ├─ sql/                     verdiva.sql (schema completo) + migrações 00X_*.sql
   │  ├─ dados/taco/              CSVs da TACO 4ª ed. (NEPA/UNICAMP)
   │  └─ tests/test_autenticacao.py   todos os testes da API
   └─ frontend/
      ├─ css/style.css            todo o CSS (tokens em :root, seções por funcionalidade)
      └─ src/
         ├─ App.jsx               rotas, sessão, foto do avatar no contexto
         ├─ api.js                todas as chamadas à API e o token
         ├─ components.jsx        Avatar, BotaoMenu (☰), BotaoSair, BuscaCrn, formatadores (CPF, datas)
         ├─ GraficoEvolucao.jsx   gráfico SVG de evolução corporal
         ├─ MetaAgua.jsx          meta de água (cliente e editor do profissional)
         ├─ EditorFoto.jsx        recorte da foto de perfil
         ├─ FotoRefeicao.jsx      "Registrar por foto" (reduz a foto, chama a IA) e o quadro de revisão
         └─ pages/                Auth, Client, Professional, Conta, Planos, Diario, Alimentos, Legal
```

## Como rodar localmente

- **Backend** (em `projeto-verdiva-main/backend`):
  `python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt; python app.py`
  (API em http://127.0.0.1:5000).
- **Frontend** (em `projeto-verdiva-main/frontend`): `npm install; npm run dev` (http://localhost:5173).
  O proxy do Vite leva `/api` ao Flask (porta mudável com `VERDIVA_API_URL`).
- **Banco local:** crie o schema `verdiva` e importe `backend/sql/verdiva.sql` (só em banco vazio). Depois
  rode `python scripts/importar_taco.py` (pode repetir sem duplicar). Confira com
  `python scripts/verificar_banco.py`, que deve terminar com "TUDO CERTO".
- **Testes:** `python -m pytest -q` no backend. Usam SQLite em memória e nunca tocam no MySQL.
  Frontend: `npm run build` precisa passar. Para mudanças de tela, testar no navegador em 375/768/1024 px.
- **Variáveis de ambiente** (só nomes; valores ficam no `.env`, nunca no git):
  - Backend: `FLASK_SECRET_KEY`, `JWT_SECRET_KEY`, `JWT_ACCESS_TOKEN_MINUTES`, `FLASK_DEBUG`, `DB_HOST`,
    `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_SSL`, `DB_SSL_CA`, `MAIL_SERVER`, `MAIL_PORT`,
    `MAIL_USE_TLS`, `MAIL_USE_SSL`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_DEFAULT_SENDER`,
    `GEMINI_API_KEY` (chave do Google AI Studio), `GEMINI_MODEL` (padrão `gemini-3.5-flash-lite,gemini-flash-lite-latest,gemini-3.8-flash,gemini-3.5-flash`; lista
    "principal,reserva": se o principal der 503/500/504 duas vezes, 404 ou demorar mais de 20 s, usa o próximo; prazo total de 45 s).
  - Frontend: `VITE_API_BASE_URL` (padrão `/api`); no `vite.config.js`, `VERDIVA_API_URL`.
  - Arquivos locais (no `.gitignore`): `backend/.env` (banco local), `backend/.env.nuvem` e
    `backend/.env.vercel` (banco da nuvem, o mesmo configurado na Vercel).

## Deploy

- `vercel.json` na raiz define **dois services**:
  - frontend (Vite) em `projeto-verdiva-main/frontend/`;
  - backend (Flask) em `projeto-verdiva-main/backend/`, com entrada `vercel_app:app`.
  - `/api/*` vai para o backend e o resto para o frontend, com reescrita SPA para `index.html`.
- `vercel_app.py` remove o prefixo `/api`, então as rotas do Flask não têm `/api` (igual ao proxy do Vite).
- **Todo push na `main` publica automaticamente.** O status aparece no GitHub (contexto "Vercel"). Para
  conferir: `gh api repos/GlauberLuiz7/projeto-verdiva/commits/<sha>/status`.
- **Banco de produção: TiDB Cloud Starter** (plano grátis, $0, AWS us-east-1, perto da Vercel iad1), banco
  `verdiva`, porta 4000, `DB_SSL=true` e `DB_SSL_CA` vazio (conexão criptografada).
  - O **Aiven** foi usado até 30/11/2026, quando o período de teste acabou e o serviço foi desligado (pede
    cartão). Os dados de lá **não foram migrados**: o TiDB começou com as 30 tabelas e a TACO.
  - `/api/health/db` mostra `provedor` (TiDB Cloud/Aiven/local) e `motivo` da falha (senha recusada, banco
    inexistente, endereço inacessível, SSL), sem expor endereço nem senha.
  - Antes, com o Aiven:
  - Com `DB_SSL=true`, `DB_SSL_CA` aceita o caminho do `ca.pem` ou o próprio conteúdo do certificado. Na
    Vercel vai o conteúdo, que é gravado num arquivo temporário.
  - O Glauber vê o banco pelo **Navicat** (e pelo Workbench).
- **Mudança de schema em produção:** rode a migração **antes** do push que depende dela.
- Depois do deploy: `/api/health` e `/api/health/db` devem responder 200.
- **Login lento no primeiro acesso = cold start** (medido em 30/11): com o servidor ativo, cada chamada da API leva
  ~0,4 s e a conferência de senha (scrypt) ~0,12 s. Depois de minutos parado, a Vercel desliga o backend e o
  primeiro acesso espera ele religar (Python + Flask + conexão TLS com o TiDB). Solução sem código: um serviço
  gratuito (ex.: cron-job.org) acessando `/api/health/db` a cada 5 min. No dia da apresentação, abrir o site antes.
- **E-mail** (código de recuperação de senha e vínculo profissional–cliente): Gmail por SMTP
  (`MAIL_SERVER`, `MAIL_PORT` 587, TLS), usando uma **senha de app** do Google em `MAIL_PASSWORD`.
  - Se os códigos não chegarem, teste o login SMTP com as credenciais do `.env.vercel`, sem enviar nada.
    `535 5.7.8 Username and Password not accepted` = senha de app inválida ou revogada (por exemplo,
    depois de trocar a senha da conta Google).
  - Para corrigir: gerar uma nova senha de app (exige verificação em 2 etapas). Atualizar
    `MAIL_PASSWORD` na Vercel e fazer **Redeploy**, porque variável nova só vale após novo deploy.
    Atualizar também o `.env` e o `.env.vercel` locais.
  - Se o envio falhar, a API responde 503 e o código não é salvo, então ele não conta no limite de
    1 envio por minuto e 5 por hora.

## Banco de dados e migrações

- **`sql/verdiva.sql`:** schema completo (31 tabelas: −4 na 011, +1 na 012), estilo dump do Workbench. Tem `DROP TABLE`: serve só
  para banco novo e vazio.
  - Toda mudança de schema entra nele **e** numa migração incremental.
  - Atualize `TOTAL_TABELAS_ESPERADO` em `scripts/verificar_banco.py` e a contagem no `backend/README.md`.
- **Migrações incrementais** (`sql/00X_nome.sql`): só acréscimos (`CREATE TABLE IF NOT EXISTS`,
  `INSERT ... WHERE NOT EXISTS`) e seguras para rodar de novo.
  - `001_tabelas_seguranca_auth.sql`: rascunho, não aplicado (revogação de JWT no logout).
  - `002_foto_perfil_e_meta_hidratacao.sql`: aplicada em produção.
  - `003_cpf_registro.sql`: aplicada em produção em 11/11/2026. Cria `cpf_registro`, copia os CPFs
    existentes e lista os CPFs que já estavam repetidos.
  - `004_alimento_preparo.sql`: aplicada em produção em 16/11/2026. Cria `alimento_preparo` (modo de
    preparo do alimento próprio).
  - `007_cadastro_codigo_email.sql`: aplicada em produção (TiDB) em 04/12/2026 pelo Glauber, no console.
    Cria `cadastro_codigo_email` (hash do código/PIN do cadastro). Sem ela ninguém consegue se cadastrar.
  - `008_foto_refeicao.sql`: cria `foto_refeicao` (foto da refeição por IA enviada ao nutricionista, FK com
    ON DELETE CASCADE para `refeicao`). Aplicada em produção (TiDB) em 04/12/2026 pelo Glauber, antes do push.
    Sem ela o diário responde 503.
  - `009_plano_meta_nutricional.sql`: cria `plano_meta_nutricional` (metas do plano, FK ON DELETE CASCADE para
    `plano_alimentar`). Aplicada em produção (TiDB) em 04/12/2026 pelo Glauber, pelo Navicat, antes do push.
  - `010_sequencia_id.sql`: cria `sequencia_id` (contador de IDs por tabela). Aplicada em produção (TiDB) em 04/12/2026 pelo Glauber, antes do push.
    Sem ela, nenhum registro novo é gravado (503).
  - `011_remove_tabelas_sem_uso.sql`: **apaga** `consulta`, `acompanhamento_nutricional`, `objetivo_nutricional` e
    `restricao_alimentar` (do modelo original; o site nunca as usou e nada aponta para elas). Única migração que apaga:
    rodar antes o passo 1 (contagens = 0). Decisão do Glauber em 04/12/2026. O código não depende dela (pode rodar
    antes ou depois do push). Banco passa a 30 tabelas. Aplicada em produção (TiDB) em 04/12/2026 pelo Glauber, pelo Navicat.
  - `012_bloqueio_login.sql`: cria `bloqueio_login` (limite de tentativas de login). Sem ela o login funciona, mas sem
    limite (fica no log). 31 tabelas. Aplicada em produção (TiDB) em 04/12/2026 pelo Glauber, antes do push.
  - `013_telefone_exterior.sql`: `telefone` de `cliente` e `nutricionista` passa de `varchar(14)` para `varchar(16)`
    (telefone de outro país com `+` e até 15 dígitos). Só aumenta a coluna. Aplicada em produção (TiDB) em 04/12/2026 pelo Glauber, antes do push.
  - `014_medida_caseira_por_profissional.sql`: troca o índice único de `medida_caseira` de (alimento, descrição) para
    (alimento, descrição, profissional). Nenhum dado muda; o código não depende dela (sem ela, só o nome repetido
    entre profissionais continua dando 409). Rodar de novo dá "Duplicate key name" = já aplicada. Aplicada em produção
    (TiDB) em 04/12/2026 pelo Glauber (a 1ª tentativa caiu por timeout da conexão do Navicat; reconectar resolveu).
- **Para aplicar:** Workbench/Navicat (selecionar o schema e executar o arquivo) ou
  `mysql -h <host> -u <usuario> -p <banco> < backend/sql/00X_*.sql`. Depois rode
  `python scripts/verificar_banco.py`.
- **Para testar uma migração sem tocar em nada real:** crie um banco temporário separado no MySQL local
  (ex.: `verdiva_teste_migracao`), carregue um schema antigo com dados, rode a migração 2×, confira e
  apague o banco.
- **IDs em sequência, escolhidos pela aplicação** (`models/ids_sequenciais.py`). No TiDB Starter o banco desliga
  quando fica parado e, ao religar, descarta os IDs reservados: mesmo com `AUTO_ID_CACHE=1` (já aplicado em todas as
  tabelas) o AUTO_INCREMENT pulava de 4000 em 4000 (clientes 124002, 128002…).
  - A tabela `sequencia_id` guarda o último número entregue por tabela e **só cresce**. Antes da gravação, os
    registros novos reservam um bloco: `max(ultimo_id, maior ID da tabela) + quantidade`, num único
    `INSERT … ON DUPLICATE KEY UPDATE`, numa transação curta e separada (a trava não acompanha o pedido nem o
    envio do e-mail). Pedido que falha deixa um buraco de 1, nunca número repetido.
  - Por quê não "maior ID + 1" (versão de `889ff99`, substituída): apagar o registro de maior ID devolvia o
    número, e a conta nova herdava a foto, o consentimento e o token da conta apagada (achado da revisão de QA).
    A versão com `GET_LOCK` também segurava a trava durante o envio do e-mail.
  - Testado no MySQL: 10 gravações simultâneas em sequência sem erro, 1ª vez de uma tabela com 8 simultâneas,
    apagar o maior não reaproveita. (`INSERT IGNORE` + `UPDATE` separados davam deadlock.)
  - Vale para toda tabela com PK inteira única que não é FK. Os IDs antigos com saltos continuam.
- **E-mail:** `send_email` usa tempo-limite de 15 s no SMTP (o Flask-Mail não define nenhum).
- **Datas:** `meta_hidratacao.atualizado_em` é gravado pela API em UTC; a API envia ISO com `+00:00`.

## Regras de negócio e decisões (com o porquê)

- **Contas e papéis:** cliente e nutricionista ficam em tabelas separadas. O JWT leva
  `tipo_usuario` e a identidade `tipo:id`, e `papel_requerido` barra o papel errado (403).
  - O profissional só vê os **próprios** clientes. Cliente de outro profissional responde 404, para não
    revelar IDs.
- **Estudante x nutricionista:** estudante não tem CRN e **não aparece para clientes**. Ele traz clientes
  cadastrando-os ou pelo vínculo por código no e-mail.
  - O CRN é validado só no formato e é único. Ainda não há verificação junto ao conselho.
- **CPF único entre cliente e profissional, garantido pelo banco** (tabela `cpf_registro`, PK = CPF,
  gravada na mesma transação da conta).
  - Por quê: uma pessoa = um CPF. Uma consulta antes de inserir não segura cadastros simultâneos; a PK
    sim. Testado com concorrência real no MySQL.
  - Vale no cadastro, no "Cadastrar cliente" do profissional e na troca de CPF em "Meus dados".
  - Mensagem: "Este CPF já está cadastrado na Verdiva (como cliente ou profissional)."
- **Telefone com país** (seletor com bandeira desde 04/12/2026, `CampoTelefone` em `components.jsx`): começa no
  Brasil; a lista `PAISES_TELEFONE` tem ~50 países (Américas, Europa, lusófonos e outros).
  - **Brasil:** guardado **só com dígitos** (DDD + número: 10 fixo, 11 celular), como antes; a tela mostra
    `(11) 91234-5678` ao lado de 🇧🇷 +55. A API (`normalizar_telefone` em `validators.py`) aceita a máscara, tira o
    `+55` e recusa letras, DDD com 0, celular sem 9 e tamanho errado.
  - **Outro país:** guardado como `+` + código + número (`+351912345678`), padrão E.164: 8 a 15 dígitos, sem regra
    por país. Colar um número com `+código` troca o país sozinho. Exibição: `mostrarTelefone` → "🇵🇹 +351 912345678".
  - Coluna `telefone` passou a `varchar(16)` (migração 013). Telefones antigos fora do padrão aparecem como estão.
  - **Bandeiras no Windows:** o Windows não desenha bandeiras em emoji; a fonte "Twemoji Country Flags" (Twemoji ©
    Twitter, CC-BY 4.0, via `country-flag-emoji-polyfill`) fica em `frontend/public/fonts/` e só é baixada quando
    aparece uma bandeira (`unicode-range`). Sem biblioteca nova no JS.
  - Vale no cadastro, em "Meus dados" e no "Cadastrar cliente".
- **O cliente escolhe o nutricionista só pelo CRN, sem lista pública.**
  - No cadastro, o CRN é opcional ("informe depois, no painel"). No painel: Vincular, Trocar e Remover
    vínculo.
  - `GET /nutricionistas` exige `?crn=` e responde 400 sem ele, e devolve só nome e CRN (sem o ID).
  - **O vínculo também é só pelo CRN, nunca pelo ID** (desde 04/12/2026): cadastro com `crn_nutricionista`,
    painel com `PATCH /cliente/nutricionista {"crn": "..."}` (`null` remove). Mandar `id_nutricionista` dá 400.
    Por quê: com os IDs em sequência, aceitar o ID deixava percorrer todos os nutricionistas e, vinculado, ver os
    alimentos próprios de qualquer um (achado da revisão de segurança). Helper: `nutricionista_por_crn` em `comum.py`.
  - Por quê: privacidade dos profissionais. O cliente informa o CRN de quem já conhece.
- **Profissional cadastra cliente:** com avaliação inicial e anamnese opcional. O cliente não recebe senha:
  cria a dele em "Esqueci minha senha".
  - **Vínculo com cliente que já tem conta:** o cliente recebe um código por e-mail e o repassa ao
    profissional (autorização dele).
- **Cadastro começa pela escolha do tipo de conta** (desde 05/12/2026): "Cadastre-se" abre `/cadastro`, que pergunta
  "Você é cliente ou nutricionista?"; cada opção vai direto ao formulário (`/cadastro/cliente` ou `/cadastro/profissional`,
  que também podem ser abertos direto por link). No formulário o seletor "Sou cliente / Sou profissional" continua.
- **Cadastro confirmado por código (PIN) no e-mail** (cliente e profissional que se cadastram sozinhos):
  - "Criar conta" manda os dados para `POST /auth/cadastro/<tipo>/codigo`, que valida **tudo** (CPF, e-mail,
    CRN, idade, aceite) antes de enviar o e-mail; a pessoa digita o código e só então
    `POST /auth/cadastro/<tipo>` (com `codigo`) cria a conta. Por quê: provar que o e-mail é dela antes de
    a conta existir, e avisar de CPF/e-mail repetido antes de ela esperar o e-mail.
  - Código de 6 dígitos, 15 min, 5 tentativas, 1 envio por minuto (429 "Aguarde…") e 5 por hora, preso ao
    e-mail **e** ao tipo de conta. Guardado só como hash em `cadastro_codigo_email`. Código novo invalida o
    anterior; só é marcado como usado na mesma transação que cria a conta.
  - O cliente criado pelo profissional não passa por isso (não tem senha nem faz login antes da recuperação).
  - **Depende do e-mail (Gmail SMTP) funcionando:** se o envio falhar, ninguém consegue se cadastrar (503).
  - Nos testes, `CADASTRO_EXIGE_CODIGO = False` no `ConfigTeste` (suíte antiga); os testes do PIN usam
    `ConfigComCodigo` (igual à produção, onde o padrão é exigir).
- **Limite de tentativas de login** (desde 04/12/2026, `services/limite_login.py`, tabela `bloqueio_login`):
  - **Por e-mail:** 5 senhas erradas em 15 min bloqueiam aquele e-mail por 15 min (429 "Tente de novo em N min ou use
    Esqueci minha senha", sem conferir a senha). Login certo zera; **redefinir a senha desbloqueia** (saída para quem
    teve a conta trancada de propósito). E-mail inexistente conta igual (não revela se existe). A chave **ignora
    acentos e maiúsculas** ("Ána@" = "ana@"), como a collation `_ai_ci` do banco; antes cada grafia tinha contador próprio.
  - **Por rede (IP):** 100 senhas erradas em 15 min bloqueiam o IP por 15 min, inclusive a senha certa, com mensagem
    própria ("a partir desta rede", sem mandar redefinir a senha). Era 20: numa rede compartilhada (Wi-Fi da faculdade,
    CGNAT) poucas pessoas errando travavam todo mundo (revisão de QA/segurança). Não libera a senha certa porque aí o
    robô continuaria testando e saberia quando acertou.
  - **IP:** o último endereço do `X-Forwarded-For` (a Vercel o grava e sobrescreve contra falsificação). `X-Real-IP`
    não é usado: a Vercel não documenta que o protege.
  - Soma das falhas no banco (`falhas = falhas + 1`), um commit por contador. Chaves só como hash sha256.
  - Se a tabela faltar ou o banco falhar nesse ponto, o login segue sem limite: nunca derruba o login.
  - Por quê no banco e não na memória: na Vercel cada pedido pode cair numa instância diferente.
- **Recuperação de senha:** só pede o e-mail e envia um código. Códigos (senha e vínculo) são guardados
  apenas como hash e expiram.
- **"Meus dados" (`/conta`):** cada um edita os próprios dados (nome, e-mail, telefone, nascimento, CPF;
  o cliente também sexo e atividade; o nutricionista também o CRN).
  - Trocar o e-mail (que é o login) exige a senha atual.
  - O tipo de perfil não muda por ali. O estudante não ganha CRN, porque isso o tornaria público.
- **Foto de perfil:**
  - O navegador recorta, com arrastar, zoom e prévia, e envia um JPEG pequeno, que fica na tabela
    `foto_perfil`.
  - A API só aceita JPEG de até 300 KB, conferindo a assinatura do arquivo.
  - O nutricionista vê a foto dos próprios clientes.
- **Meta de água:**
  - Quem define é o nutricionista, com sugestão de 35 ml/kg da última avaliação; o cliente vê na tela
    inicial.
  - Limites em `META_AGUA_MINIMA`/`MAXIMA` (0,5–10 L), que a API envia ao front; as mensagens são
    geradas a partir deles.
  - Só `"litros": null` remove a meta; texto vazio dá 400, para nunca apagar por engano.
  - Se a carga falhar, a tela mostra erro e "Tentar novamente" e não deixa sobrescrever.
- **Refeições:**
  - Ao escolher a refeição, aparecem primeiro as do plano ativo, e os alimentos do plano já vêm
    preenchidos (menos trabalho manual).
  - Os valores vêm da TACO, em gramas ou em medida caseira. Não dá para registrar refeição no futuro.
- **Plano alimentar:** só o profissional responsável cria ou altera (RN03). Status: rascunho, ativo,
  concluído ou cancelado; o cliente vê o plano ativo.
  - **O plano é de quem o fez** (desde 04/12/2026): o profissional só lista, abre e edita os planos que ele
    criou, de clientes ainda vinculados a ele. Quando o cliente troca de nutricionista ou remove o vínculo
    (painel ou vínculo por código), os planos em aberto do anterior são encerrados: ATIVO → CONCLUIDO e
    RASCUNHO → CANCELADO, com linha no histórico em nome do autor ("o cliente trocou de nutricionista").
    O cliente (e o "planejado" do diário) só vê o plano ATIVO do nutricionista atual. A tela pede confirmação
    antes de trocar/remover. Helpers: `trocar_nutricionista` e `plano_ativo` em `comum.py`.
    Por quê: antes, o cliente seguia com o plano antigo e o nutricionista novo abria e editava o plano do outro.
  - **Metas do dia (opcionais):** antes das refeições, o editor tem "Metas do dia": kcal, proteínas, carboidratos,
    gorduras e fibras (g). Mostra a % das calorias de cada macro (4/4/9 kcal/g) e, enquanto o plano é montado,
    "Planejado × metas" com barra (verde = ±10%, dourado = abaixo, vermelho = acima). O detalhe do plano (e o
    cliente) também mostram o comparativo.
  - API: `metas` no POST/PUT do plano (`{"calorias": 1800, "proteinas_g": 90, ...}`, vazio = sem meta daquele
    nutriente). Sem a chave `metas` na edição, mantém as atuais; `null` ou tudo vazio remove. Limites em
    `METAS_PLANO` (`models/plano.py`). Tabela separada (`plano_meta_nutricional`) pelo mesmo motivo do
    `alimento_preparo`.
- **Minha evolução:** histórico de avaliações (sem as observações internas do profissional) e um
  **gráfico SVG próprio**.
  - O gráfico mostra uma medida por vez (peso, IMC, % gordura, massa magra, circunferências), com eixo
    único (escalas diferentes não se misturam).
  - Tem dica de valor ao passar o mouse, tocar ou usar as setas.
  - Na aba "Avaliação corporal" do profissional também.
- **Painel inicial do cliente** (`ResumoAcompanhamento.jsx`): linha do tempo com as datas das consultas
  (cada avaliação corporal), da anamnese e do início do plano; última avaliação; cálculos (IMC, peso saudável,
  TMB Mifflin, cintura, RCQ, com as fórmulas de `calculos.js`) e a anamnese mais recente.
  - Não existe agenda de consultas no site: "consulta" = avaliação registrada pelo profissional.
  - O cliente não vê as `observacoes` da anamnese nem da avaliação (anotações internas do profissional).
    `GET /cliente/anamnese` devolve a mais recente e o total.
  - Os cálculos aparecem como estimativa, com aviso de que quem orienta é o nutricionista.
- **Termos de Uso (`/termos`) e Política de Privacidade (`/privacidade`)**, no padrão LGPD, marcados como
  **projeto acadêmico** (sem CNPJ).
  - O cadastro tem 2 caixas obrigatórias: aceite dos termos e consentimento específico para dados de
    saúde.
  - A versão é `VERSAO_TERMOS` (igual no back e no front), registrada em `consentimento_lgpd`.
- **Base de alimentos:** TACO importada. A **TBCA não é importada** (a licença USP/FoRC proíbe reprodução);
  ela aparece só como link.
- **Alimento próprio do nutricionista** (Alimentos → "+ Alimento próprio"): nome, categoria, preparo,
  referência, **modo de preparo** e tabela nutricional por 100 g. Entra no plano alimentar como um da TACO.
  - **Exclusivo de quem criou:** outros nutricionistas não acham na busca, não abrem (404) e não usam em
    plano (400). Os clientes do autor também o veem, para o plano e as refeições funcionarem.
  - O modo de preparo fica na tabela `alimento_preparo`, separada de `alimento`. Por quê: toda busca da
    TACO lê `alimento`; se uma coluna nova faltasse no banco, a busca quebraria para todos.
- **Medidas caseiras são de quem criou** (desde 04/12/2026, `medidas_visiveis` em `routes/alimentos.py`): cada
  profissional vê e usa só as próprias medidas ("1 concha = 80 g"); o cliente vê as do nutricionista dele. Medida
  sem autor (de conta excluída, mantida só porque um plano/refeição antigo a usa) não aparece para ninguém.
  Exceção: ao **salvar de novo** um plano, valem também as medidas que ele já usava, e na refeição do cliente as do
  plano ativo dele (`medidas_ja_usadas` em `validar_itens`); a tela mostra essa medida a partir do próprio item.
  Por quê: planos de antes de 04/12 podem usar a medida de outro profissional e deixavam de poder ser salvos (QA). Plano e refeição recusam (400) medida de outro. Nome único por alimento **e** por
  profissional (migração 014). Por quê: antes todas apareciam para todos, um profissional podia usar a medida errada
  de outro e não conseguia criar uma com o mesmo nome (achado da revisão de QA).
  - O formulário e o detalhe abrem **acima** da lista. Antes abriam no fim da página e o botão parecia não
    funcionar.
- **Registro de refeição por foto com IA (Gemini)** — RF09, RF10 por foto, RN05:
  - O botão "Registrar por foto" (câmera no celular) reduz a foto no navegador (até 1280 px, JPEG) e chama
    `POST /cliente/refeicoes/analisar-foto`. O Gemini devolve só **nomes e gramas estimadas** (JSON com
    esquema fixo); **os nutrientes vêm da TACO**, pela nossa base. Por quê: números confiáveis e fáceis de
    defender; a IA só reconhece.
  - Cada nome é ligado à TACO (ou aos alimentos próprios do nutricionista) pela **raiz** das palavras
    ("bovino" = "bovina"), com sinônimos ("bife" → "carne"); vísceras só vêm primeiro se a IA as citar. Exige **pelo menos
    metade das palavras**; senão aparece "não encontrado", porque é melhor isso do que um alimento errado.
  - O cliente **revisa antes de salvar**: troca por outra opção da tabela, ajusta gramas e remove itens. A
    análise nada salva; a refeição só é gravada quando ele confirma.
  - O resultado volta assinado (`itsdangerous`, validade de 1 h, preso ao cliente), então não dá para
    forjar uma "análise da IA".
  - Ao salvar: `origem_calculo = INTELIGENCIA_ARTIFICIAL`, uma linha em `analise_foto_refeicao` (JSON da
    IA e confiança média) e linhas em `alimento_identificado` com CONFIRMADO ou REJEITADO. O selo
    "Estimativa por IA (foto)" aparece no diário do cliente e do nutricionista.
  - **Foto para o nutricionista (04/12/2026):** na revisão aparece "Enviar esta foto ao meu nutricionista",
    **já marcada** e desmarcável a cada refeição (decisão do Glauber). Marcada, o navegador manda uma versão
    menor (1024 px, JPEG) junto com a refeição e ela fica em `foto_refeicao` (JPEG de até 1 MB, assinatura
    conferida; só aceita em refeição com `analise_ia`). Desmarcada, a foto não é guardada.
    - O diário traz só `tem_foto`; a imagem vem sob demanda ("Ver foto da refeição") por
      `GET /cliente/refeicoes/<id>/foto` e `GET /profissional/clientes/<id>/refeicoes/<id>/foto` (só o
      nutricionista vinculado; outro recebe 404).
    - Apagar a refeição apaga a foto. `analise_foto_refeicao.caminho_imagem` = `foto_refeicao` ou
      `(foto não armazenada)`.
    - Por quê a caixa por refeição: a política anterior (v2) prometia não guardar a foto; a autorização na
      hora vale também para quem aceitou a v2, sem precisar de fluxo de re-aceite. Política agora `2026-12-v3`.
  - Sem `GEMINI_API_KEY`, a análise responde 503 com mensagem clara e o resto do site segue normal.
    Chamada por REST (urllib), sem biblioteca nova. Tempo-limite de 20 s por modelo e 45 s no total.
  - **Modelos:** o `gemini-2.5-flash` não está mais disponível para chaves novas (404); o padrão passou a
    `gemini-3.8-flash`, que às vezes responde 503 ("high demand"). Por isso há tentativa de novo e modelo reserva.
  - Em 30/11 todos os "flash" completos davam 503 e levavam a análise a 43 s; os **lite** respondiam em ~1,6 s
    com o mesmo resultado (5 alimentos, gramas e confiança iguais). Por isso o padrão começa pelo lite.
- **Logout:** confirma ("Deseja sair?") e apaga o token no navegador. O JWT segue válido até expirar.
- **Excluir minha conta** (LGPD, desde 04/12/2026): no fim de "Meus dados", fechado por padrão. Pede a senha e a
  palavra EXCLUIR; `POST /conta/excluir {"senha", "confirmacao"}`. Regras em `services/exclusao_conta.py`, que apaga
  tudo **explicitamente, dos filhos para o pai** (sem depender de CASCADE, porque em produção há FKs RESTRICT).
  - **Cliente:** apaga a conta e todos os dados (refeições com foto e análise da IA, avaliações, anamneses, planos,
    meta de água, códigos, foto de perfil, consentimentos e o `cpf_registro`, que libera o CPF). O nutricionista continua.
  - **Profissional:** só se não tiver clientes vinculados **nem** registros no histórico de clientes (plano,
    avaliação, anamnese, histórico de plano, ou alimento próprio usado em refeição/plano); senão 409 com o motivo.
    Por quê: esses registros são o acompanhamento de saúde dos clientes e não podem sumir com a conta dele.
    Apaga os alimentos próprios (não usados) e as medidas caseiras dele sem uso; as usadas em plano/refeição
    antigos ficam sem autor, invisíveis (antes ficavam para todos: quem saía deixava medidas "de herança").
  - Se uma tabela nova passar a apontar para `cliente`/`nutricionista`, inclua-a em `exclusao_conta.py`.
  - Testado também no MySQL local com o `verdiva.sql` real (banco temporário, apagado depois).

## Convenções

- **Commits** em português, assunto curto no imperativo/presente ("Adiciona…", "Corrige…",
  "Mostra…"), corpo com tópicos e a linha `Co-Authored-By` do Claude. Trabalha-se direto na `main`.
- **Código em português:** nomes de funções e variáveis, comentários e mensagens da API ("Campo obrigatório
  ou inválido: nome.").
- **Backend:**
  - Validação levanta `ValueError` e responde 400. `@tratar_banco` converte erro de banco em 503.
  - Sempre `@papel_requerido`. Só SQLAlchemy ORM, sem SQL montado à mão.
  - Serializers compartilhados ficam em `routes/comum.py`.
- **Testes:** cada mudança de API ganha teste em `tests/test_autenticacao.py`. Não esconder falhas.
  - O SQLite dos testes **não aplica chaves estrangeiras** por padrão; o MySQL/TiDB sim (todas `RESTRICT`).
    Para testar exclusões, ligue `PRAGMA foreign_keys=ON` no teste (ver o de apagar refeição por foto).
- **Frontend:**
  - Componentes funcionais. Sem bibliotecas novas sem necessidade (o gráfico e o recorte de foto são
    próprios).
  - Todo o CSS em `css/style.css`, com tokens (`--dark-1`, `--gold`, `--sage`…), fontes Fraunces e
    IBM Plex Sans.
  - Manter a identidade visual: verde-escuro + dourado.
  - **Créditos em todas as páginas** (`App.jsx`, `.rodape-creditos`): "Desenvolvido por Glauber Luiz - Arthur Bezerra",
    minimalista por pedido do Glauber: sem barra nem fundo, letra pequena quase da cor da tela, no canto inferior direito,
    por cima do fim da página (margem negativa), sem ocupar espaço nem bloquear cliques.
- **Responsividade** (obrigatória em telas novas):
  - Quebras em 900px (menu vira ☰), 640px (uma coluna) e 520px.
  - Sem rolagem lateral; tabelas largas rolam dentro de `.table-scroll`.
  - Campos com 16px no celular, para o iPhone não dar zoom.
- **Gráficos:** cor de dado validada (`#2E7D4F`), um eixo por gráfico, dica (tooltip) e tabela ao lado.
- **Preferências do Glauber:**
  - Cuidado máximo, porque o site está no ar.
  - Testar antes de commitar e mostrar o que foi testado.
  - Explicar passo a passo quando ele precisar executar algo.
  - Mudanças pequenas e focadas.
- **Cuidado com abas antigas no VS Code:** em 30/11, `.env`, `.env.vercel` e `components.jsx` foram
  sobrescritos por versões antigas (provavelmente abas abertas sendo salvas). Antes de commitar, conferir o
  `git diff`; se um arquivo voltou no tempo, restaurar com `git restore`.
- **Limite do computador:** só ~3,6 GB de RAM (às vezes 0,1 GB livre). Builds e navegador de teste podem
  ficar lentos ou travar; isso não é bug do código.

## Pendências e ideias futuras

- **IA de foto — próximos passos:**
  - **Funcionando no site publicado** (30/11/2026), testada pelo Glauber: `GEMINI_API_KEY` na Vercel e modelo lite primeiro.
  - Hoje o profissional **vê** o selo e a foto (se o cliente enviou), mas ainda não **edita** nem comenta a refeição.
  - Não há limite de análises por cliente (custo/cota do Gemini).
- **E-mail (código de recuperação e de vínculo):** em 30/11 a senha de app nos `.env` locais ainda era
  recusada pelo Gmail (535). Conferir se a da Vercel funciona.
- **Antes da IA, o Glauber quer** importar mais tabelas (IBGE, outras), outras formas de cálculo e
  **aminoácidos** (`dados/taco/amino-acids.csv` ainda não usado), removendo repetidos.
- **Requisitos que faltam:**
  - RN01/RN02: contratos e acesso após o vencimento.
  - RN04: aprovação do profissional antes de aparecer.
  - RF01: formação e especialidades no cadastro do profissional.
- **Termos novos (2026-11-v1):** quem se cadastrou antes não deu o novo aceite (não há fluxo de re-aceite).
- **Segurança e contas:**
  - Logout sem revogação do JWT (rascunho em `sql/001`).
  - Troca de e-mail sem código de confirmação.
  - E-mail repetido entre cliente e profissional faz o login sem tipo falhar.
- **Dados antigos:** CPFs repetidos de antes da regra continuam (a migração 003 lista); metas de água
  antigas podem ter a hora deslocada.
- **Pequenos:**
  - Falta `favicon` (404).
  - O `backend/README.md` cita `.env.example`, que não existe no backend.
  - Sem modo escuro.

## Histórico de alterações

Uma linha por entrega (data · commit · o quê). Acrescente aqui a cada mudança.

- 2026-10-16 · `5b93975`, `74236aa` · Login funcionando; projeto separado em backend e frontend.
- 2026-10-28 · `b7bab9f`–`2d4ea65` · Recuperação de senha por código no e-mail; profissional (e estudante)
  cadastra cliente com avaliação e anamnese; CRN no cadastro e vínculo por código; importação da TACO;
  calculadoras (RF06); primeiras tentativas de deploy.
- 2026-10-29 · PR #1 (`9bb67d5`) · Deploy na Vercel com Services; MySQL na nuvem (Aiven) com SSL;
  `.env.nuvem`/`.env.vercel` no `.gitignore`.
- 2026-10-29/30 · `26509dd`–`6cd474b` · CPF só com números e máscara 000.000.000-00; confirmação de logout;
  título do login menor; refeição preenchida com os alimentos do plano; escolha da refeição em lista.
- 2026-10-31 · `b1fd192`, `79d0431` · Avatar com foto e recorte; página "Meus dados"; foto do cliente para
  o nutricionista; CPF/CRN editáveis.
- 2026-11-03 · PR #2 (`50d333a`) · Histórico de avaliações em "Minha evolução".
- 2026-11-10 · `8554a42` · CPF único entre cliente e profissional; meta de água; Termos e Política de
  Privacidade (projeto acadêmico); consentimento em 2 caixas.
- 2026-11-11 · `dd8ceeb` · 10 correções da revisão: tabela `cpf_registro` (PK de CPF, concorrência),
  migrações 002/003 aplicadas em produção, meta de água robusta, datas em UTC, serializers em `comum.py`.
- 2026-11-11 · `70f97b0` · Site responsivo (menu ☰, tabelas, cards, abas) e gráfico de evolução corporal
  (cliente e profissional).
- 2026-11-12 · `830b42e` · Cliente escolhe o nutricionista só pelo CRN; API sem lista pública.
- 2026-11-13 · `45cdf90` · CLAUDE.md com o contexto do projeto.
- 2026-11-13 · `8e95b4a` · Códigos por e-mail não chegavam: o Gmail recusa a senha de app (535).
  A troca da senha é com o Glauber (Google + Vercel). No código: falha no envio desfaz o código, que não
  conta mais no limite de envios (antes, depois de corrigir a senha, novos pedidos eram ignorados por até 1 h).
- 2026-11-16 · `6723c0f` · Alimento próprio exclusivo do nutricionista, com modo de preparo (tabela
  `alimento_preparo`, migração 004) e tabela nutricional; formulário e detalhe abrem acima da lista.
  O commit `7abbe50`, feito em outra máquina, nunca chegou ao GitHub; esta versão o substitui.
- 2026-11-16 · (este commit) · Migração 004 aplicada em produção (verificar_banco: TUDO CERTO, 30 tabelas).
- 2026-11-30 · (este commit) · IA de foto da refeição com Gemini: análise que só reconhece alimentos e gramas,
  ligação com a TACO, revisão pelo cliente, registro em `analise_foto_refeicao`/`alimento_identificado` e
  selo no diário. Política de Privacidade 2026-11-v2. Sem migração (as tabelas já existiam).
- 2026-11-30 · `8a8d470` · IA de foto (ver linha anterior) publicada.
- 2026-11-30 · `8272a16` · Aiven desligado (fim do teste); produção migra para o TiDB Cloud. `/health/db`
  passa a informar provedor e motivo da falha.
- 2026-11-30 · (este commit) · `config.py` limpa espaços/aspas e aceita `DB_HOST` colado com `mysql://`, `https://`
  ou `:porta` (erros comuns no painel da Vercel); `/health/db` mostra porta, DNS, SSL e nome do banco.
- 2026-11-30 · (este commit) · IA de foto passa a usar primeiro o Gemini **lite** (1,6 s, mesma qualidade); os flash completos ficam de reserva.
- 2026-11-30 · `2f4c516` · IA de foto com o Gemini lite primeiro: testada e funcionando no site publicado.
- 2026-11-30 · CLAUDE.md: IA de foto confirmada no ar; login lento explicado (cold start) e como evitar.
- 2026-11-30 · (este commit) · Corrige "Apagar refeição" para refeições feitas por foto: apaga antes a análise da IA
  (`alimento_identificado`, `analise_foto_refeicao`), que a FK RESTRICT do MySQL/TiDB bloqueava (503).
- 2026-11-30 · (este commit) · Painel inicial do cliente com consultas (avaliações), anamnese, cálculos e as datas;
  `GET /cliente/anamnese` (sem as observações do profissional).
- 2026-12-04 · (este commit) · Cadastro confirmado por código (PIN) de 6 dígitos no e-mail: tabela
  `cadastro_codigo_email` (migração 007, 31 tabelas), `POST /auth/cadastro/<tipo>/codigo` e etapa "Confirme seu
  e-mail" na tela de cadastro. Migração 007 aplicada no TiDB antes do push (31 tabelas).
- 2026-12-04 · (este commit) · Foto da refeição por IA fica para o nutricionista avaliar, com autorização do
  cliente em cada refeição (caixa já marcada): tabela `foto_refeicao` (migração 008, 32 tabelas), "Ver foto da
  refeição" no diário do cliente e do profissional; Política de Privacidade `2026-12-v3`. Migração 008 aplicada no TiDB.
- 2026-12-04 · (este commit) · Telefone com máscara `+55 (DDD) 91234-5678`, só números, guardado só com dígitos e
  validado na API (cadastro, "Meus dados" e cadastro de cliente pelo profissional).
- 2026-12-04 · (este commit) · Metas nutricionais do plano (kcal, proteínas, carboidratos, gorduras, fibras) definidas
  antes das refeições, com comparativo planejado × meta: tabela `plano_meta_nutricional` (migração 009, 33 tabelas).
- 2026-12-04 · (este commit) · IDs novos em sequência (maior ID + 1, com fila por tabela), sem os saltos de 4000 do
  TiDB Starter. Sem migração.
- 2026-12-04 · (este commit) · Revisão de QA/segurança: IDs passam a vir de um contador que só cresce
  (`sequencia_id`, migração 010, 34 tabelas), sem reaproveitar o ID de registro apagado e sem trava durante o
  envio do e-mail; tempo-limite de 15 s no SMTP.
- 2026-12-04 · `35ce916` · Cliente só se vincula ao nutricionista pelo CRN (cadastro e painel); a API recusa o ID
  e a busca por CRN não devolve mais o ID. Sem migração.
- 2026-12-04 · `ddddc3c` · Plano é de quem o fez: trocar ou remover o nutricionista encerra os planos do
  anterior; o novo não vê nem edita os planos do outro. Sem migração.
- 2026-12-04 · `f43ec47` · "Excluir minha conta" em "Meus dados" (senha + EXCLUIR): cliente apaga tudo;
  profissional só sem clientes nem histórico em clientes. Remove do schema as 4 tabelas sem uso
  (migração 011, 30 tabelas).
- 2026-12-04 · `e2968ee` · Limite de tentativas de login (5 por e-mail / 20 por IP em 15 min → 15 min de bloqueio;
  redefinir a senha desbloqueia): tabela `bloqueio_login` (migração 012, 31 tabelas). Migrações 011 e 012 aplicadas no TiDB pelo Glauber.
- 2026-12-04 · `57dc2a0` · Telefone com seletor de país (bandeira + código, Brasil por padrão); exterior guardado
  como `+código+número` (migração 013, coluna `varchar(16)`); fonte de bandeiras para o Windows.
- 2026-12-04 · `ec42db4` · Medidas caseiras exclusivas de quem criou (e dos clientes dele); nome único por
  profissional (migração 014, aplicada); conta excluída não deixa medidas visíveis para todos.
- 2026-12-04 · `23f8965` · Corrige o `ec42db4`: plano antigo com medida de outro profissional (ou sem autor) volta
  a poder ser salvo, e o cliente a registrar a refeição do plano.
- 2026-12-04 · (este commit) · Limite de login: rede (IP) 20 → 100 com mensagem própria; e-mail sem acento/maiúscula na
  chave; IP pelo último X-Forwarded-For; soma atômica das falhas. Sem migração.
- 2026-12-05 · (este commit) · Cadastro pergunta primeiro "cliente ou nutricionista?" e abre direto o formulário do tipo
  escolhido (`/cadastro/cliente`, `/cadastro/profissional`). Só frontend, sem migração.
- 2026-12-05 · (este commit) · Rodapé "Desenvolvido por Glauber Luiz - Arthur Bezerra" em todas as páginas. Só frontend.
- 2026-12-05 · (este commit) · Créditos minimalistas: sem a barra verde, texto pequeno e claro no canto inferior direito.
