# Frontend React da Verdiva

React 19 + Vite 6. Estrutura em `src/`:

| Arquivo | Conteúdo |
|---|---|
| `App.jsx` | Roteador simples (History API), sessão e guarda de rotas por tipo de conta |
| `api.js` | Todas as chamadas à API e o armazenamento do token |
| `alimentos.jsx` | Busca de alimento, linha de item (gramas ou medida caseira) e resumo de macronutrientes, usados no plano e nas refeições |
| `calculos.js` | Fórmulas das calculadoras (IMC, TMB, GET, RCQ, dobras cutâneas), como funções puras |
| `context.jsx` / `hooks.js` / `components.jsx` | Contextos, hooks (`useCarregar`, `useAtraso`) e componentes comuns |
| `pages/Auth.jsx` | Login, cadastro e recuperação de senha |
| `pages/Professional.jsx` | Painel, lista de clientes, perfil do cliente e anamnese |
| `pages/Client.jsx` | Área do cliente e escolha do nutricionista |
| `pages/Alimentos.jsx`, `pages/Planos.jsx`, `pages/Diario.jsx` | Base de alimentos, plano alimentar e diário de refeições |

## Executar junto com a API Flask

Abra dois terminais, a partir da raiz do repositório. No primeiro, a API:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python app.py
```

No segundo, o React/Vite:

```powershell
cd frontend
npm install
npm run dev
```

Abra o endereço mostrado pelo Vite (normalmente `http://localhost:5173`). O proxy do Vite encaminha `/api/*` para o Flask em `http://127.0.0.1:5000`, sem precisar de CORS no desenvolvimento. Se o Flask estiver em outra porta, inicie o Vite com `VERDIVA_API_URL` (no PowerShell: `$env:VERDIVA_API_URL='http://127.0.0.1:5001'; npm run dev`).

## Fluxos conectados

- Login, cadastro (com aceite LGPD e escolha opcional de nutricionista) e `GET /auth/me`. No cadastro de profissional, a pessoa informa se é estudante ou nutricionista; o campo de CRN só abre para nutricionista. Ao concluir o cadastro, a pessoa já entra na própria área (login automático).
- Recuperação de senha (`/recuperar-senha`, link “Esqueci minha senha” no login): e-mail → código de 6 dígitos recebido por e-mail → nova senha, já entrando na conta. O token de redefinição fica só em memória.
- Vínculos: no cadastro e no painel, o cliente escolhe o nutricionista na lista ou informa o CRN dele. O profissional (nutricionista ou estudante) traz um cliente que já tem conta em `/profissional/clientes/vincular`, com o código que o cliente recebe por e-mail.
- Cliente: escolher, trocar ou remover o nutricionista (`PATCH /cliente/nutricionista`).
- Nutricionista: resumo, lista de clientes com busca, **cadastro de cliente** (`/profissional/clientes/novo`, com peso, altura, medidas corporais e anamnese), perfil do cliente, anamnese com histórico de versões e avaliação corporal com histórico e IMC. A lista mostra o código do cliente e a data da última avaliação (a busca aceita nome ou código).
- Calculadoras (aba no perfil do cliente, já preenchida com a última avaliação, e página avulsa em `/profissional/calculadoras`): IMC e classificação OMS, faixa de peso adequado, TMB por Mifflin-St Jeor e Harris-Benedict, GET pelo fator de atividade, RCQ, risco pela cintura e % de gordura por Jackson & Pollock (3 ou 7 dobras) com Siri. Nada é salvo.
- Sessão expirada (401 em qualquer chamada autenticada) limpa o token e leva ao login.

- Alimentos (`/profissional/alimentos`): busca na TACO com filtro por categoria, detalhe com todos os nutrientes recalculados para qualquer porção, medidas caseiras e cadastro de alimento próprio.
- Plano alimentar (aba no perfil do cliente e página com todos os planos): refeições com horário, alimentos com quantidade em gramas ou medida caseira, orientações, totais calculados na hora, rascunho, ativação, conclusão e histórico. O cliente vê o plano ativo em “Meu plano”.
- Refeições: o cliente registra o que comeu em “Minhas refeições” e vê o diário (consumido × planejado e os últimos 7 dias); o profissional vê o mesmo na aba “Refeições” do cliente.

Ainda são telas vazias: evolução, registro de refeições (upload sem análise).

O token fica na sessão do navegador; com “Lembrar de mim”, no armazenamento local. O logout atual não revoga o token no servidor (a blocklist depende de `backend/sql/001_tabelas_seguranca_auth.sql`, ainda não aplicado).

## URL da API

Por padrão o frontend chama `/api`. Para outro ambiente, copie `.env.example` para `.env` e ajuste `VITE_API_BASE_URL`; o servidor precisa encaminhar essas rotas ao Flask.

## Build

```powershell
npm run build
```

## Créditos

- Bandeiras do seletor de país do telefone: fonte "Twemoji Country Flags" (`public/fonts/TwemojiCountryFlags.woff2`),
  do pacote `country-flag-emoji-polyfill` (MIT, TalkJS), com desenhos do [Twemoji](https://github.com/twitter/twemoji)
  © Twitter, licença [CC-BY 4.0](https://creativecommons.org/licenses/by/4.0/).
