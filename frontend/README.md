# Frontend React da Verdiva

## Executar junto com a API Flask

Abra dois terminais. No primeiro, inicie a API:

```powershell
cd "C:\Users\Ryzen 5 - 2400G\Desktop\Verdiva\backend"
.\.venv\Scripts\Activate.ps1
python app.py
```

No segundo, inicie o React/Vite:

```powershell
cd "C:\Users\Ryzen 5 - 2400G\Desktop\Verdiva\frontend"
npm install
npm run dev
```

Abra o endereço local mostrado pelo Vite, normalmente `http://localhost:5173`. O proxy do Vite encaminha `/api/*` para o Flask em `http://127.0.0.1:5000`, sem precisar configurar CORS durante o desenvolvimento. Se mudar a porta do Flask, atualize o destino em `vite.config.js`.

## Fluxos conectados

- Login de cliente e nutricionista em `POST /auth/login`.
- Cadastro em `POST /auth/cadastro/cliente` e `POST /auth/cadastro/nutricionista`.
- Consulta e validação de sessão em `GET /auth/me`.
- Logout em `POST /auth/logout`, seguido pela remoção local do token.

O token é guardado na sessão do navegador por padrão. Se “Lembrar de mim” estiver marcado, fica no armazenamento local até expirar ou o usuário sair. A rota de logout atual não revoga o token no servidor; a blocklist depende das tabelas adicionais ainda não aplicadas.

As telas de painel, planos, refeições e evolução continuam sendo estados de interface. O backend ainda não possui APIs para carregar ou salvar esses dados.

## URL da API

Por padrão, o frontend chama `/api`, encaminhado pelo proxy do Vite. Para um ambiente com outro proxy, copie `.env.example` para `.env` e ajuste `VITE_API_BASE_URL` para a base pública da API. Esse servidor precisa encaminhar `/auth` ao backend Flask.

## Verificar build

```powershell
npm run build
```
