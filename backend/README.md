# API de Nutrição

Projeto final de apresentação de curso.

API para o banco MySQL existente, com Flask, Flask-SQLAlchemy, Flask-JWT-Extended, Flask-Mail, Werkzeug, PyMySQL e `python-dotenv`. O Workbench administra o servidor; o Flask conecta-se diretamente ao MySQL. A aplicação não executa `create_all()`, migrações ou alterações automáticas no esquema.

## Banco analisado

A conexão configurada no `.env` foi usada para inspecionar as tabelas em modo somente leitura. Foram encontradas 22 tabelas. Os modelos desta etapa mapeiam `cliente` e `nutricionista`:

- `cliente`: `id_cliente` (PK), `nome` VARCHAR(100), `cpf` VARCHAR(11) único, `data_nascimento` DATE, `telefone` VARCHAR(14), `email` VARCHAR(255) único, `id_nutricionista` INTEGER opcional (FK), `sexo` VARCHAR(10), `atividade` VARCHAR(3) e `senha` VARCHAR(255).
- `nutricionista`: `id_nutricionista` (PK), `nome` VARCHAR(100), `cpf` VARCHAR(11) único, `crn` VARCHAR(20), `data_nascimento` DATE, `telefone` VARCHAR(14), `email` VARCHAR(255) único e `senha` VARCHAR(255).

Os IDs das duas tabelas podem coincidir. Por isso, os JWTs usam identidade `cliente:<id>` ou `nutricionista:<id>` e claim `tipo_usuario`. A restrição de e-mail é por tabela; se o mesmo e-mail existir nas duas, o login não seleciona uma conta arbitrariamente.

## Requisitos e instalação (Windows / PowerShell)

Instale Python 3.10 ou superior e confira a versão:

```powershell
py --version
```

Dentro desta pasta (`backend`):

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Se o PowerShell impedir a ativação, use o terminal `cmd` e execute `.venv\Scripts\activate.bat`.

## Configuração

Edite `.env` localmente. Preencha `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` e `DB_PASSWORD` com os dados do servidor e do banco existentes. Não envie credenciais por chat. Gere chaves separadas para `FLASK_SECRET_KEY` e `JWT_SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Execute o comando duas vezes e use um valor diferente para cada variável. Não reutilize a senha do MySQL. O `.env` é ignorado pelo `.gitignore`; este diretório não está atualmente dentro de um repositório Git.

O driver escolhido é PyMySQL, incluído em `requirements.txt`. O URI SQLAlchemy usa `mysql+pymysql` e codifica corretamente caracteres especiais na senha.

## Executar e verificar a conexão

```powershell
python app.py
```

- `GET http://127.0.0.1:5000/health` — verifica se o Flask está ativo.
- `GET http://127.0.0.1:5000/health/db` — executa apenas `SELECT 1`; não altera dados.

## API de autenticação

Envie `Content-Type: application/json`. Erros JSON usam o campo `erro`. Senhas são armazenadas como hash Werkzeug e nunca retornadas.

### `POST /auth/cadastro/cliente` — público

```json
{
  "nome": "Ana Silva",
  "cpf": "12345678901",
  "data_nascimento": "2000-01-31",
  "telefone": "11999999999",
  "email": "ana@example.com",
  "id_nutricionista": null,
  "sexo": "Feminino",
  "atividade": "Sim",
  "senha": "uma-senha-segura"
}
```

Retorna `201` com mensagem e ID. `id_nutricionista` é opcional/nulo ou deve referir um nutricionista existente. CPF precisa ter 11 dígitos; e-mail precisa ser válido; senha precisa ter pelo menos 8 caracteres. Ausência/formato inválido: `400`; e-mail/CPF duplicado: `409`; nutricionista inexistente: `404`.

### `POST /auth/cadastro/nutricionista` — público

```json
{
  "nome": "Bruno Lima",
  "cpf": "98765432100",
  "crn": "CRN-3 12345",
  "data_nascimento": "1990-06-15",
  "telefone": "11988887777",
  "email": "bruno@example.com",
  "senha": "outra-senha-segura"
}
```

Retorna `201` com mensagem e ID. Os mesmos erros `400` e `409` se aplicam.

### `POST /auth/login` — público

```json
{"email": "ana@example.com", "senha": "uma-senha-segura", "tipo_usuario": "cliente"}
```

`tipo_usuario` é opcional para clientes que chamam a API diretamente; quando informado, use `cliente` ou `nutricionista`. Sucesso `200`: `{"access_token":"...", "tipo_usuario":"cliente"}` (ou `nutricionista`). Credenciais incorretas ou e-mail não encontrado retornam a mesma resposta `401`. O token expira em 30 minutos por padrão; configure `JWT_ACCESS_TOKEN_MINUTES`.

### `GET /auth/me` — exige JWT

Envie `Authorization: Bearer <token>`. Retorna `200` com ID, nome, e-mail e tipo do usuário. Token ausente, inválido ou expirado retorna JSON `401`.

### `POST /auth/logout` — exige JWT

Envie `Authorization: Bearer <token>`. A rota informa que o token permanece válido até expirar; o frontend deve apagar o token localmente. O esquema atual não possui blocklist, então este logout não revoga o JWT no servidor.

## Recuperação e revogação efetiva

O esquema atual não tem tabela para armazenar hashes de códigos de recuperação, tentativas, limites de solicitação nem JWTs revogados. Não usei tabelas de negócio para esses dados e não alterei o banco. Portanto, as rotas de recuperação ainda não estão habilitadas. Um rascunho SQL aditivo, ainda não executado, está em [sql/001_tabelas_seguranca_auth.sql](sql/001_tabelas_seguranca_auth.sql). Ele propõe uma tabela de blocklist de JWT, uma tabela de códigos de recuperação e uma tabela para invalidar os tokens anteriores após redefinir a senha. Revise e autorize essa alteração antes de executá-la no Workbench; depois disso, as rotas poderão ser implementadas e testadas com persistência real.

## Configurar e-mail

Preencha `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USE_SSL`, `MAIL_USERNAME`, `MAIL_PASSWORD` e `MAIL_DEFAULT_SENDER` no `.env`. Para Gmail com verificação em duas etapas, normalmente é necessária uma senha de app, caso a opção esteja disponível. O envio SMTP ainda não foi configurado nem testado.

## Testes

Instale os requisitos e `pytest` (`pip install pytest`), depois execute `pytest`. Os testes usam SQLite em memória; não criam, limpam nem modificam registros do MySQL real.

## Erros comuns

- **Conexão recusada:** confira se o MySQL está ativo, host/porta e acesso de rede.
- **Banco desconhecido:** preencha `DB_NAME` com o nome exato do banco existente.
- **Access denied:** confira usuário, senha e permissões desse usuário no MySQL.
- **Não conecta fora da máquina:** `localhost` aponta para a máquina onde o Flask está rodando; use o host acessível do servidor MySQL.
- **Falha SMTP:** confira servidor, porta, TLS/SSL e credenciais; Gmail pode exigir senha de app.
- **JWT inválido:** faça login novamente e envie exatamente `Authorization: Bearer <token>`.
