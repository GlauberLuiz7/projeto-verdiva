import { useEffect, useState } from 'react';
import { clearAccessToken, getAccessToken, getCurrentUser, obterMinhaFoto, setUnauthorizedHandler, signOut } from './api.js';
import { EmptyState } from './components.jsx';
import { AuthContext, Link, NavigationContext } from './context.jsx';
import { CADASTRO_POR_CAMINHO, Login, PasswordRecovery, Registration } from './pages/Auth.jsx';
import { ClientDashboard, ClientMeals, ClientPlan, ClientProgress } from './pages/Client.jsx';
import {
  ProfessionalClientProfile,
  ProfessionalCalculators,
  ProfessionalClients,
  ProfessionalDashboard,
  ProfessionalLinkClient,
  ProfessionalNewClient,
} from './pages/Professional.jsx';
import { ProfessionalFoods } from './pages/Alimentos.jsx';
import { ProfessionalPlans } from './pages/Planos.jsx';
import { ClientAccount, ProfessionalAccount } from './pages/Conta.jsx';
import { PoliticaPrivacidade, TermosDeUso } from './pages/Legal.jsx';

function NotFound() {
  return (
    <div className="screen active">
      <main className="client-main">
        <section className="panel">
          <EmptyState title="Página não encontrada" action={<Link className="btn btn-primary" to="/">Voltar ao início</Link>}>
            O endereço acessado não corresponde a uma página da plataforma.
          </EmptyState>
        </section>
      </main>
    </div>
  );
}

function normalizePath(path) {
  const normalized = path.split(/[?#]/)[0].replace(/\.html$/, '').replace(/\/+$/, '') || '/';
  const legacyRoutes = {
    '/index': '/',
    '/painel-profissional': '/profissional',
    '/painel-cliente': '/cliente',
    '/meu-plano': '/cliente/plano',
    '/minha-evolucao': '/cliente/evolucao',
    '/registrar-refeicao': '/cliente/refeicoes',
    '/plano-alimentar': '/profissional/planos',
    '/perfil-cliente': '/profissional/clientes',
    '/nova-avaliacao': '/profissional/clientes',
    '/termos-de-uso': '/termos',
    '/politica-de-privacidade': '/privacidade',
  };
  return legacyRoutes[normalized] ?? normalized;
}

export default function App() {
  const [path, setPath] = useState(() => normalizePath(window.location.pathname));
  const [user, setUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(() => Boolean(getAccessToken()));
  const [foto, setFoto] = useState(null);

  // Foto do avatar: carregada à parte. Se falhar (ex.: tabela ainda não criada), fica o ícone.
  const usuarioChave = user ? `${user.tipo_usuario}:${user.id}` : '';
  useEffect(() => {
    setFoto(null);
    if (!usuarioChave) return undefined;
    let active = true;
    obterMinhaFoto()
      .then((dataUrl) => { if (active) setFoto(dataUrl); })
      .catch(() => {});
    return () => { active = false; };
  }, [usuarioChave]);

  useEffect(() => {
    const handlePopState = () => setPath(normalizePath(window.location.pathname));
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  // Token expirado no meio da sessão: limpa tudo; o efeito de rotas abaixo leva ao login.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearAccessToken();
      setUser(null);
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  useEffect(() => {
    if (!getAccessToken()) return undefined;
    let active = true;
    getCurrentUser()
      .then((currentUser) => { if (active) setUser(currentUser); })
      .catch((error) => {
        // Só descarta o token se a API o recusou (401, já tratado em api.js);
        // uma queda de rede ou erro 500 não deve deslogar a pessoa.
        if (error.status === 401) clearAccessToken();
      })
      .finally(() => { if (active) setAuthChecking(false); });
    return () => { active = false; };
  }, []);

  function navigate(to) {
    window.history.pushState({}, '', to);
    setPath(normalizePath(to));
    window.scrollTo(0, 0);
  }

  function handleAuthenticated(currentUser) {
    setUser(currentUser);
    navigate(currentUser.tipo_usuario === 'nutricionista' ? '/profissional' : '/cliente');
  }

  async function refreshUser() {
    setUser(await getCurrentUser());
  }

  async function handleLogout() {
    try {
      await signOut();
    } catch {
      clearAccessToken();
    } finally {
      setUser(null);
      navigate('/');
    }
  }

  const isProfessionalPath = path.startsWith('/profissional');
  const isClientPath = path.startsWith('/cliente');
  const isProtectedPath = isProfessionalPath || isClientPath;
  const cadastroMatch = path.match(/^\/cadastro\/(cliente|profissional)$/);

  useEffect(() => {
    if (authChecking) return;
    if (isProtectedPath && !user) {
      navigate('/');
      return;
    }
    if (user && (path === '/' || path === '/cadastro' || cadastroMatch || path === '/recuperar-senha')) {
      navigate(user.tipo_usuario === 'nutricionista' ? '/profissional' : '/cliente');
      return;
    }
    if (user?.tipo_usuario === 'cliente' && isProfessionalPath) navigate('/cliente');
    if (user?.tipo_usuario === 'nutricionista' && isClientPath) navigate('/profissional');
  }, [authChecking, isProtectedPath, isProfessionalPath, isClientPath, path, user]);

  const clienteMatch = path.match(/^\/profissional\/clientes\/(\d+)$/);

  let page;
  if (authChecking) {
    page = <div className="screen active session-loading">Verificando sua sessão…</div>;
  } else if (isProtectedPath && !user) {
    page = <Login />;
  } else if (
    (isProfessionalPath && user?.tipo_usuario !== 'nutricionista') ||
    (isClientPath && user?.tipo_usuario !== 'cliente')
  ) {
    page = <div className="screen active session-loading">Abrindo sua área…</div>;
  } else if (cadastroMatch) {
    page = <Registration tipo={CADASTRO_POR_CAMINHO[cadastroMatch[1]]} />;
  } else if (clienteMatch) {
    page = <ProfessionalClientProfile id={Number(clienteMatch[1])} current="/profissional/clientes" />;
  } else {
    switch (path) {
      case '/':
        page = <Login />;
        break;
      case '/cadastro':
        page = <Registration />;
        break;
      case '/recuperar-senha':
        page = <PasswordRecovery />;
        break;
      case '/termos':
        page = <TermosDeUso />;
        break;
      case '/privacidade':
        page = <PoliticaPrivacidade />;
        break;
      case '/profissional':
        page = <ProfessionalDashboard current={path} />;
        break;
      case '/profissional/clientes':
        page = <ProfessionalClients current={path} />;
        break;
      case '/profissional/clientes/novo':
        page = <ProfessionalNewClient current="/profissional/clientes" />;
        break;
      case '/profissional/clientes/vincular':
        page = <ProfessionalLinkClient current="/profissional/clientes" />;
        break;
      case '/profissional/alimentos':
        page = <ProfessionalFoods current={path} />;
        break;
      case '/profissional/calculadoras':
        page = <ProfessionalCalculators current={path} />;
        break;
      case '/profissional/planos':
        page = <ProfessionalPlans current={path} />;
        break;
      case '/profissional/conta':
        page = <ProfessionalAccount current={path} />;
        break;
      case '/cliente':
        page = <ClientDashboard current={path} />;
        break;
      case '/cliente/conta':
        page = <ClientAccount current={path} />;
        break;
      case '/cliente/plano':
        page = <ClientPlan current={path} />;
        break;
      case '/cliente/refeicoes':
        page = <ClientMeals current={path} />;
        break;
      case '/cliente/evolucao':
        page = <ClientProgress current={path} />;
        break;
      default:
        page = <NotFound />;
    }
  }

  return (
    <AuthContext.Provider value={{ user, onLogout: handleLogout, onAuthenticated: handleAuthenticated, refreshUser, foto, setFoto }}>
      <NavigationContext.Provider value={navigate}>
        {page}
        <footer className="rodape-creditos">Desenvolvido por Glauber Luiz - Arthur Bezerra</footer>
      </NavigationContext.Provider>
    </AuthContext.Provider>
  );
}
