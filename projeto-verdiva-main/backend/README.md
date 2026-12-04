# Backend Flask da Verdiva

Flask 3 + SQLAlchemy + JWT, conectado a um MySQL 8 **já criado por scripts SQL** (a aplicação nunca cria nem altera tabelas sozinha).

## 1. Banco de dados

`sql/verdiva.sql` é o banco da Verdiva (31 tabelas) e o **único lugar onde o schema é alterado**: qualquer mudança de SQL entra dentro dele, no mesmo estilo do dump do Workbench. Ele já inclui `senha` (cliente e nutricionista), perfil de profissional com CRN opcional e único, as FKs de `alimento`, a tabela `consentimento_lgpd`, a `auth_password_reset_code` (códigos de recuperação de senha) e a `vinculo_cliente_codigo` (autorização do cliente para um profissional).

**Atenção: ele tem `DROP TABLE`, então importar apaga os dados das tabelas** (cadastros de teste, por exemplo). Exporte antes o que quiser guardar.

Para importar, crie o banco uma vez (`CREATE DATABASE IF NOT EXISTS verdiva DEFAULT CHARACTER SET utf8mb4;`) e use *Server > Data Import > Import from Self-Contained File* escolhendo o schema `verdiva`, ou, no terminal:

```powershell
mysql -u root -p verdiva < backend/sql/verdiva.sql
```

`sql/001_tabelas_seguranca_auth.sql` é um rascunho do logout com revogação do JWT, ainda não usado. Quando ele for implementado, as tabelas entram dentro do `verdiva.sql`.

### Banco que já existe (produção): migrações incrementais

Em um banco com dados, **nunca** importe o `verdiva.sql` (ele tem `DROP TABLE`). Rode as migrações em ordem; elas só acrescentam e podem ser repetidas sem efeito:

| Arquivo | O que faz |
|---|---|
| `sql/002_foto_perfil_e_meta_hidratacao.sql` | Cria `foto_perfil` e `meta_hidratacao` (com FK para `cliente`), se não existirem. |
| `sql/003_cpf_registro.sql` | Cria `cpf_registro` (um CPF por pessoa, cliente **ou** profissional) e copia os CPFs já cadastrados. A última consulta lista CPFs que já estavam repetidos entre as duas tabelas. |
| `sql/004_alimento_preparo.sql` | Cria `alimento_preparo` (modo de preparo dos alimentos próprios). Antes dela, só o modo de preparo fica indisponível. |
| `sql/007_cadastro_codigo_email.sql` | Cria `cadastro_codigo_email` (hash do código de 6 dígitos que confirma o e-mail no cadastro). **Rode antes de publicar o cadastro com código**: sem a tabela, ninguém consegue se cadastrar. |
| `sql/008_foto_refeicao.sql` | Cria `foto_refeicao` (foto da refeição por IA que o cliente autorizou enviar ao nutricionista; apagada junto com a refeição). **Rode antes de publicar** a foto para o nutricionista: sem a tabela, o diário responde 503. |
| `sql/009_plano_meta_nutricional.sql` | Cria `plano_meta_nutricional` (metas de kcal, proteínas, carboidratos, gorduras e fibras do plano alimentar; apagadas junto com o plano). **Rode antes de publicar** as metas: sem a tabela, os planos respondem 503. |
| `sql/010_sequencia_id.sql` | Cria `sequencia_id` (último ID entregue em cada tabela; só cresce, então um ID apagado nunca volta). **Rode antes de publicar** o contador: sem a tabela, nenhum registro novo é gravado (503). |
| `sql/011_remove_tabelas_sem_uso.sql` | Apaga 4 tabelas que o site nunca usou (`consulta`, `acompanhamento_nutricional`, `objetivo_nutricional`, `restricao_alimentar`). Rode o passo 1 (contagens) e só siga se forem todas 0. O banco fica com 30 tabelas. |
| `sql/012_bloqueio_login.sql` | Cria `bloqueio_login` (tentativas de login erradas por e-mail e por IP, guardados só como hash). Sem ela o login funciona, mas sem limite. |
| `sql/013_telefone_exterior.sql` | `telefone` de `cliente` e `nutricionista` de `varchar(14)` para `varchar(16)` (telefone de outro país: `+` + até 15 dígitos). **Rode antes de publicar.** |
| `sql/014_medida_caseira_por_profissional.sql` | Nome da medida caseira único por alimento **e por profissional** (cada um tem as suas). Nenhum dado muda. |

**Rode a 003 antes de publicar a API que usa `cpf_registro`**: sem a tabela, os cadastros novos respondem 503.

```powershell
mysql -h <host> -u <usuario> -p <banco> < backend/sql/002_foto_perfil_e_meta_hidratacao.sql
mysql -h <host> -u <usuario> -p <banco> < backend/sql/003_cpf_registro.sql
mysql -h <host> -u <usuario> -p <banco> < backend/sql/004_alimento_preparo.sql
python scripts/verificar_banco.py   # deve terminar com TUDO CERTO
```

No Workbench: selecione o schema, abra o arquivo e execute tudo.

**Só falta a tabela de recuperação de senha e não quer apagar seus dados?** Em vez de reimportar tudo, rode no Workbench apenas o bloco `CREATE TABLE auth_password_reset_code` que está no `verdiva.sql`.

### Base de alimentos (TACO)

Depois de importar o `verdiva.sql`, carregue a TACO (4ª edição, NEPA/UNICAMP: 597 alimentos, 66 nutrientes por 100 g):

```powershell
python scripts/importar_taco.py
```

Pode rodar de novo sem duplicar. Os dados e a citação da fonte estão em `dados/taco/LEIA-ME.md`.
A **TBCA não é importada**: os termos dela proíbem a reprodução total ou parcial sem autorização da USP/FoRC.
Alimentos de outras fontes entram como “alimento próprio” do profissional, com a referência.

### Conferir se o banco está compatível com o código

Depois de rodar o script SQL (ou sempre que mexer no banco), com a venv ativa e o `.env` preenchido:

```powershell
python scripts/verificar_banco.py
```

O script só lê. Ele testa a conexão, confere tabelas e colunas dos models, avisa de colunas `NOT NULL` que o código não preenche e confirma as 4 chaves estrangeiras para `alimento`. Termina com `TUDO CERTO` ou lista o que falta.

**Cadastro não avança?** Olhe o terminal onde o Flask roda: falhas de banco (coluna ou tabela ausente, banco fora do ar) agora aparecem lá com o motivo exato. Quase sempre é o `verdiva.sql` novo ainda não importado.

## 2. Configuração

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Preencha o `.env` (nunca o versione). Gere as chaves com
`python -c "import secrets; print(secrets.token_urlsafe(32))"` e use valores diferentes para `FLASK_SECRET_KEY` e `JWT_SECRET_KEY`. Se faltar chave ou dado do banco, a aplicação recusa iniciar e diz o que falta.

## 3. Executar e testar

```powershell
python app.py          # API em http://127.0.0.1:5000
pytest                 # testes (SQLite em memória; não tocam no MySQL)
```

`GET /health` e `GET /health/db` verificam a API e a conexão com o banco.

## Confirmar a API de ponta a ponta

Com o Flask rodando (`python app.py`), em outro terminal dentro de `backend/`:

```powershell
python scripts/verificar_api.py                               # direto no Flask (porta 5000)
python scripts/verificar_api.py --url http://localhost:5173/api   # pelo proxy do Vite, como o navegador (com o `npm run dev` ligado)
```

Ele percorre 18 verificações: saúde da API e do banco, cadastro de nutricionista, estudante e cliente, CRN repetido e inválido, login, vínculo, painel, lista de clientes, anamnese e proteção de acesso. Cada passo mostra `[OK]` ou `[FALHA]` com o motivo.

- Passa direto no Flask e falha pelo proxy: o problema está no `vite.config.js` (porta do Flask) ou no frontend.
- Falha já em `/health/db`: o Flask não conecta no MySQL (`.env`); rode `scripts/verificar_banco.py`.
- Falha no cadastro com 503: veja o terminal do Flask, que mostra o erro exato do banco.

**Ele grava no banco** (contas `smoke.*@example.com`). No final imprime o SQL para apagar exatamente o que criou.

## Endpoints

| Método e rota | Acesso | Descrição |
|---|---|---|
| `POST /auth/cadastro/cliente`, `/auth/cadastro/nutricionista` | público | Exige CPF com dígitos válidos e `aceite_termos: true`. Profissional envia `tipo_profissional` (`estudante` ou `nutricionista`); só `nutricionista` precisa de `crn`. O CRN é padronizado (`crn3 12345` vira `CRN-3/12345`) e único (repetido = 409). Isto valida o **formato**, não a autenticidade do registro |
| `POST /auth/login` | público | `{email, senha, tipo_usuario?}`; devolve JWT |
| `POST /auth/senha/esqueci` | público | `{email, tipo_usuario}`; envia por e-mail um código de 6 dígitos (vale 15 min). Responde igual exista ou não a conta. No máximo 1 código por minuto e 5 por hora |
| `POST /auth/senha/verificar` | público | `{email, tipo_usuario, codigo}`; devolve `token_redefinicao`, um JWT de 10 min que só serve para a rota abaixo. 5 tentativas por código |
| `POST /auth/senha/redefinir` | token de redefinição | `{nova_senha}` (mínimo 8). O token vale uma vez só: depois da troca ele para de funcionar |
| `GET /auth/me` | logado | Perfil; cliente recebe o nutricionista vinculado, profissional recebe `tipo_profissional` e `crn` |
| `POST /auth/logout` | logado | Encerra a sessão no cliente (sem revogação no servidor ainda) |
| `GET /nutricionistas?crn=` | público | Só `id`, `nome` e `crn`; **apenas nutricionistas com CRN** (estudantes não aparecem nem podem ser escolhidos por clientes). Com `?crn=`, procura pelo CRN, aceitando as mesmas variações de digitação do cadastro |
| `PATCH /cliente/nutricionista` | cliente | `{id_nutricionista: int \| null}` |
| `GET /profissional/resumo` | nutricionista | Totais e clientes recentes |
| `GET /profissional/clientes?q=` | nutricionista | Clientes vinculados a ele |
| `GET /profissional/clientes/<id>` | nutricionista | Perfil (404 se não for cliente dele) |
| `GET/POST /profissional/clientes/<id>/anamnese` | nutricionista | Histórico; cada POST cria uma nova versão |
| `POST /profissional/clientes` | nutricionista ou estudante | Cadastra um cliente já vinculado: dados pessoais, `aceite_termos`, `avaliacao` (`peso` em kg e `altura` em cm obrigatórios, medidas corporais opcionais) e `anamnese` opcional, tudo em uma transação. Sem senha: o cliente cria a dele em “Esqueci minha senha” |
| `GET/POST /profissional/clientes/<id>/avaliacoes` | nutricionista | Histórico de avaliações corporais (peso, altura, IMC calculado, circunferências, % de gordura, massa magra); cada POST cria uma nova |
| `GET /alimentos?q=&categoria=&pagina=` | logado | Busca na TACO e nos alimentos próprios visíveis (do profissional logado ou do profissional do cliente). Todas as palavras precisam aparecer no nome; o MySQL ignora acentos. Traz energia e macronutrientes por 100 g |
| `GET /alimentos/<id>` | logado | Todos os nutrientes (por 100 g, “não analisado” sem valor), a fonte e as medidas caseiras |
| `GET /alimentos/categorias`, `GET /alimentos/nutrientes` | logado / profissional | Categorias para o filtro; nutrientes aceitos no cadastro de alimento próprio |
| `POST /alimentos` | profissional | Alimento próprio: `nome`, `categoria`, `estado_preparo?`, `referencia?`, `nutrientes` `{nome: valor por 100 g}` (energia obrigatória) |
| `POST /alimentos/<id>/medidas` | profissional | Medida caseira: `{descricao, quantidade_g}` (ex.: “1 colher de sopa cheia” = 25 g). Compartilhada entre profissionais |
| `GET/POST /profissional/clientes/<id>/planos` | profissional | Planos do cliente / novo plano: `nome_plano`, `data_inicio`, `data_fim?`, `objetivo?`, `orientacoes?`, `itens` (`nome_refeicao`, `horario?`, `id_alimento`, `quantidade`, `unidade_medida` `g` ou `medida` + `id_medida_caseira`, `orientacao?`), `ativar?` |
| `GET/PUT /profissional/planos/<id>` | profissional responsável (RN03) | Plano com refeições, gramas e nutrientes calculados, totais por refeição e do dia e histórico. PUT substitui cabeçalho e itens (não vale para concluído/cancelado) |
| `POST /profissional/planos/<id>/status` | profissional responsável | `ATIVO`, `CONCLUIDO` ou `CANCELADO`, tudo registrado em `historico_plano_alimentar`. Ativar conclui o plano ativo anterior |
| `GET /profissional/planos` | profissional | Planos de todos os clientes vinculados |
| `GET /cliente/plano` | cliente | Plano ATIVO (somente leitura) |
| `POST /cliente/refeicoes`, `GET /cliente/refeicoes?data=`, `DELETE /cliente/refeicoes/<id>` | cliente | Registra a refeição (itens como no plano), grava o resumo nutricional e o dia em `historico_alimentar`. O GET devolve o diário: refeições, total, planejado no plano ativo e últimos 7 dias |
| `GET /profissional/clientes/<id>/refeicoes?data=` | profissional | O mesmo diário, para acompanhar o cliente |
| `POST /profissional/clientes/vincular/solicitar` | nutricionista ou estudante | `{email}` de um cliente que já tem conta. O cliente recebe um e-mail dizendo quem pediu o acompanhamento (e quem deixará de acompanhá-lo, se houver), com um código de 6 dígitos. Responde igual exista ou não o e-mail; 409 se ele já é seu cliente |
| `POST /profissional/clientes/vincular/confirmar` | nutricionista ou estudante | `{email, codigo}`: com o código que o cliente repassou, ele entra na base do profissional. O código só vale para quem o pediu, uma vez, por 15 min, com 5 tentativas |

Regras: papel errado responde 403; cliente inexistente ou de outro profissional responde 404 (não revela IDs). Hashes de senha e CPF nunca saem nas respostas.

## E-mail (recuperação de senha)

Preencha `MAIL_*` no `.env`. Com Gmail: `MAIL_SERVER=smtp.gmail.com`, `MAIL_PORT=587`, `MAIL_USE_TLS=true`, `MAIL_USERNAME` com o e-mail e `MAIL_PASSWORD` com uma **senha de app** (Conta Google > Segurança > Verificação em duas etapas > Senhas de app), nunca a senha normal. `MAIL_DEFAULT_SENDER` é opcional (usa o `MAIL_USERNAME`).

Sem e-mail configurado e com `FLASK_DEBUG=true`, o código não é enviado: ele aparece no terminal do Flask, para testar o fluxo. Com `FLASK_DEBUG=false`, a rota responde 503.

## Mensagem de termos (LGPD)

O aceite é gravado em `consentimento_lgpd` com a versão `VERSAO_TERMOS` (em `routes/autenticacao.py`). O texto do checkbox é provisório: o grupo precisa redigir a política de privacidade real e, ao alterá-la, subir a versão.
