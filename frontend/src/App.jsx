import { createContext, useContext, useEffect, useState } from 'react';
import { clearAccessToken, getAccessToken, getCurrentUser, registerUser, signIn, signOut } from './api.js';

const NavigationContext = createContext(() => {});
const AuthContext = createContext({ user: null, onLogout: () => {} });

function useNavigation() {
  return useContext(NavigationContext);
}

function useAuth() {
  return useContext(AuthContext);
}

function Link({ to, children, className = '', ...props }) {
  const navigate = useNavigation();

  return (
    <a
      href={to}
      className={className}
      onClick={(event) => {
        if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        navigate(to);
      }}
      {...props}
    >
      {children}
    </a>
  );
}

function Brand() {
  return (
    <div className="brand">
      <svg className="brand-mark" fill="none" viewBox="0 0 40 40" aria-hidden="true">
        <path d="M20 3C11 3 4 12 4 22c0 10 8 15 16 15s16-5 16-15C36 12 29 3 20 3Z" fill="#C99A3E" />
        <path d="M20 9v26M11 15c5 3 8 8 9 14M29 15c-5 3-8 8-9 14" stroke="#0E2A20" strokeWidth="1.8" />
      </svg>
      <span className="brand-name">Verdiva</span>
    </div>
  );
}

function EmptyState({ title, children, action }) {
  return (
    <div className="empty-state">
      <div className="empty-icon" aria-hidden="true">•</div>
      <h3>{title}</h3>
      <p>{children}</p>
      {action}
    </div>
  );
}

function Login() {
  const [role, setRole] = useState('profissional');
  const [email, setEmail] = useState('');
  const [senha, setSenha] = useState('');
  const [rememberMe, setRememberMe] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const { onAuthenticated } = useAuth();

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    setBusy(true);
    try {
      const user = await signIn({
        email,
        senha,
        tipoUsuario: role === 'profissional' ? 'nutricionista' : 'cliente',
        rememberMe,
      });
      onAuthenticated(user);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="screen screen-login active">
      <section className="login-hero">
        <svg className="leaf-bg" fill="none" viewBox="0 0 200 200" aria-hidden="true">
          <path d="M100 10C60 10 20 50 20 100c0 55 45 90 80 90s80-35 80-90C180 50 140 10 100 10Z" fill="#EEDDB2" />
          <path d="M100 30v140M60 70c20 10 30 30 40 60M140 70c-20 10-30 30-40 60" fill="none" stroke="#16382A" strokeWidth="3" />
        </svg>
        <Brand />
        <div>
          <h1 className="login-hero-title">O acompanhamento nutricional, organizado do jeito que ele acontece na prática.</h1>
          <p className="login-hero-sub">Anamnese, avaliação corporal, planos alimentares e registro de refeições em um só lugar.</p>
        </div>
        <p className="login-hero-foot">Referências alimentares TACO e TBCA integradas à plataforma.</p>
      </section>
      <section className="login-form-wrap">
        <form className="login-form" onSubmit={handleSubmit}>
          <div className="role-toggle" aria-label="Tipo de acesso">
            <button type="button" className={role === 'profissional' ? 'active' : ''} onClick={() => setRole('profissional')}>Sou profissional</button>
            <button type="button" className={role === 'cliente' ? 'active' : ''} onClick={() => setRole('cliente')}>Sou cliente</button>
          </div>
          <h2>Acessar a plataforma</h2>
          <p className="login-sub">Entre com suas credenciais {role === 'profissional' ? 'profissionais' : 'de cliente'}.</p>
          <div className="field">
            <label htmlFor="email">E-mail</label>
            <input id="email" autoComplete="username" placeholder="voce@exemplo.com" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
          </div>
          <div className="field">
            <label htmlFor="password">Senha</label>
            <input id="password" autoComplete="current-password" type="password" value={senha} onChange={(event) => setSenha(event.target.value)} required />
          </div>
          <div className="field-row">
            <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 400, color: 'var(--text-muted)' }}>
              <input style={{ width: 'auto' }} type="checkbox" checked={rememberMe} onChange={(event) => setRememberMe(event.target.checked)} /> Lembrar de mim
            </label>
            <span style={{ color: 'var(--text-muted)' }}>Recuperação de senha indisponível</span>
          </div>
          {error && <p className="form-message error" role="alert">{error}</p>}
          <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? 'Entrando…' : 'Entrar'}</button>
          <p className="login-alt">Ainda não tem conta? <Link to="/cadastro">Cadastre-se</Link></p>
        </form>
      </section>
    </div>
  );
}

function Registration() {
  const navigate = useNavigation();
  const [role, setRole] = useState('cliente');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    const formElement = event.currentTarget;
    setError('');
    setSuccess('');
    setBusy(true);
    const form = new FormData(formElement);
    const payload = {
      tipo_usuario: role,
      nome: form.get('nome'),
      cpf: form.get('cpf'),
      data_nascimento: form.get('data_nascimento'),
      telefone: form.get('telefone'),
      email: form.get('email'),
      senha: form.get('senha'),
    };
    if (role === 'cliente') {
      payload.sexo = form.get('sexo');
      payload.atividade = form.get('atividade');
      payload.id_nutricionista = null;
    } else {
      payload.crn = form.get('crn');
    }

    try {
      await registerUser(payload);
      setSuccess('Cadastro realizado. Agora entre com seu e-mail e senha.');
      formElement.reset();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="screen screen-login active">
      <section className="login-hero">
        <Brand />
        <div>
          <h1 className="login-hero-title">Comece seu acompanhamento com a Verdiva.</h1>
          <p className="login-hero-sub">Crie sua conta para acessar a plataforma de nutrição.</p>
        </div>
        <p className="login-hero-foot">Seus dados serão enviados à API para cadastro.</p>
      </section>
      <section className="login-form-wrap registration-wrap">
        <form className="login-form registration-form" onSubmit={handleSubmit}>
          <div className="role-toggle" aria-label="Tipo de cadastro">
            <button type="button" className={role === 'cliente' ? 'active' : ''} onClick={() => setRole('cliente')}>Sou cliente</button>
            <button type="button" className={role === 'nutricionista' ? 'active' : ''} onClick={() => setRole('nutricionista')}>Sou profissional</button>
          </div>
          <h2>Criar conta</h2>
          <p className="login-sub">Preencha seus dados para se cadastrar como {role === 'cliente' ? 'cliente' : 'nutricionista'}.</p>
          <div className="field"><label htmlFor="register-name">Nome completo</label><input id="register-name" name="nome" autoComplete="name" maxLength="100" required /></div>
          <div className="field"><label htmlFor="register-cpf">CPF (11 dígitos)</label><input id="register-cpf" name="cpf" inputMode="numeric" pattern="[0-9]{11}" maxLength="11" required /></div>
          {role === 'nutricionista' && <div className="field"><label htmlFor="register-crn">CRN</label><input id="register-crn" name="crn" maxLength="20" required /></div>}
          <div className="field"><label htmlFor="register-birth">Data de nascimento</label><input id="register-birth" name="data_nascimento" type="date" required /></div>
          <div className="field"><label htmlFor="register-phone">Telefone</label><input id="register-phone" name="telefone" type="tel" maxLength="14" autoComplete="tel" required /></div>
          <div className="field"><label htmlFor="register-email">E-mail</label><input id="register-email" name="email" type="email" maxLength="255" autoComplete="email" required /></div>
          {role === 'cliente' && (
            <>
              <div className="field"><label htmlFor="register-sex">Sexo</label><input id="register-sex" name="sexo" maxLength="10" required /></div>
              <div className="field"><label htmlFor="register-activity">Pratica atividade física?</label><select id="register-activity" name="atividade" defaultValue="Sim" required><option value="Sim">Sim</option><option value="Não">Não</option></select></div>
            </>
          )}
          <div className="field"><label htmlFor="register-password">Senha (mínimo 8 caracteres)</label><input id="register-password" name="senha" type="password" minLength="8" autoComplete="new-password" required /></div>
          {error && <p className="form-message error" role="alert">{error}</p>}
          {success && <p className="form-message success" role="status">{success}</p>}
          <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? 'Cadastrando…' : 'Criar conta'}</button>
          <p className="login-alt"><button className="text-button" type="button" onClick={() => navigate('/')}>Voltar para o login</button></p>
        </form>
      </section>
    </div>
  );
}

function ProfessionalSidebar({ current }) {
  const { user, onLogout } = useAuth();
  const links = [
    ['/profissional', 'Painel'],
    ['/profissional/clientes', 'Clientes'],
    ['/profissional/planos', 'Planos alimentares'],
  ];

  return (
    <aside className="sidebar">
      <Brand />
      <ul className="sidebar-nav">
        {links.map(([to, label]) => (
          <li key={to}><Link className={current === to ? 'active' : ''} to={to}>{label}</Link></li>
        ))}
        <li><a href="https://www.tbca.net.br/" target="_blank" rel="noreferrer">Alimentos (TACO/TBCA)</a></li>
      </ul>
      <div className="sidebar-foot">
        <div className="avatar" aria-hidden="true">{user?.nome?.slice(0, 1)?.toUpperCase() || 'N'}</div>
        <div className="who">{user?.nome || 'Profissional'}<div className="role">Nutrição</div></div>
        <button className="logout" type="button" onClick={onLogout}>Sair</button>
      </div>
    </aside>
  );
}

function ProfessionalLayout({ current, children }) {
  return (
    <div className="screen active">
      <div className="shell">
        <ProfessionalSidebar current={current} />
        <main className="main">{children}</main>
      </div>
    </div>
  );
}

function ProfessionalDashboard({ current }) {
  return (
    <ProfessionalLayout current={current}>
      <div className="page-head">
        <div><h1>Painel profissional</h1><p className="date">Resumo do acompanhamento</p></div>
      </div>
      <div className="cards-row">
        <div className="stat-card"><div className="n">0</div><div className="l">Clientes cadastrados</div></div>
        <div className="stat-card"><div className="n">0</div><div className="l">Avaliações registradas</div></div>
        <div className="stat-card"><div className="n">0</div><div className="l">Planos alimentares</div></div>
      </div>
      <section className="panel">
        <div className="panel-head"><h3>Clientes</h3></div>
        <EmptyState
          title="Nenhum cliente cadastrado"
          action={<Link className="btn btn-outline" to="/profissional/clientes">Ver lista de clientes</Link>}
        >
          Quando houver clientes cadastrados, eles aparecerão aqui. Não há informações de clientes de demonstração.
        </EmptyState>
      </section>
    </ProfessionalLayout>
  );
}

function ProfessionalClients({ current }) {
  return (
    <ProfessionalLayout current={current}>
      <div className="page-head"><div><h1>Clientes</h1><p className="date">Acompanhamentos cadastrados na plataforma</p></div></div>
      <section className="panel">
        <EmptyState title="Sua lista de clientes está vazia">
          Os dados de demonstração foram removidos. Os clientes aparecerão nesta área após serem cadastrados.
        </EmptyState>
      </section>
    </ProfessionalLayout>
  );
}

function ProfessionalPlans({ current }) {
  return (
    <ProfessionalLayout current={current}>
      <div className="page-head"><div><h1>Planos alimentares</h1><p className="date">Planos vinculados aos acompanhamentos</p></div></div>
      <section className="panel">
        <EmptyState title="Nenhum plano alimentar cadastrado">
          Os planos serão exibidos aqui depois de serem criados para um cliente.
        </EmptyState>
      </section>
    </ProfessionalLayout>
  );
}

function ProfessionalClientData({ current, assessment = false }) {
  const title = assessment ? 'Nova avaliação antropométrica' : 'Perfil do cliente';

  return (
    <ProfessionalLayout current={current}>
      <Link className="back-link" to="/profissional/clientes">← Voltar aos clientes</Link>
      <div className="page-head"><div><h1>{title}</h1><p className="date">Nenhum cliente selecionado</p></div></div>
      {assessment ? (
        <section className="panel">
          <EmptyState title="Não há cliente para avaliar" action={<Link className="btn btn-outline" to="/profissional/clientes">Ver clientes</Link>}>
            Cadastre ou selecione um cliente antes de registrar uma avaliação. Nenhuma medição foi mantida.
          </EmptyState>
        </section>
      ) : (
        <>
          <div className="tabs" role="tablist" aria-label="Informações do cliente">
            <button className="tab active" type="button">Anamnese</button>
            <button className="tab" type="button">Avaliação corporal</button>
            <button className="tab" type="button">Histórico</button>
            <button className="tab" type="button">Plano alimentar</button>
          </div>
          <section className="panel">
            <EmptyState title="Nenhum dado de cliente disponível" action={<Link className="btn btn-outline" to="/profissional/clientes">Voltar à lista de clientes</Link>}>
              Selecione um cliente cadastrado para consultar anamnese, avaliações e plano alimentar.
            </EmptyState>
          </section>
        </>
      )}
    </ProfessionalLayout>
  );
}

function ClientHeader({ current }) {
  const { user, onLogout } = useAuth();
  const links = [
    ['/cliente', 'Painel'],
    ['/cliente/plano', 'Meu plano'],
    ['/cliente/refeicoes', 'Minhas refeições'],
    ['/cliente/evolucao', 'Minha evolução'],
  ];

  return (
    <header className="client-topbar">
      <Brand />
      <nav className="client-nav" aria-label="Navegação do cliente">
        {links.map(([to, label]) => <Link key={to} className={current === to ? 'active' : ''} to={to}>{label}</Link>)}
      </nav>
      <div className="client-account">
        <span className="client-account-name">{user?.nome || 'Cliente'}</span>
        <button className="logout client-logout" type="button" onClick={onLogout}>Sair</button>
      </div>
    </header>
  );
}

function ClientLayout({ current, children }) {
  return (
    <div className="screen active">
      <div className="client-shell">
        <ClientHeader current={current} />
        <main className="client-main">{children}</main>
      </div>
    </div>
  );
}

function ClientDashboard({ current }) {
  return (
    <ClientLayout current={current}>
      <h1 style={{ fontSize: 26 }}>Seu acompanhamento</h1>
      <p className="date" style={{ marginTop: 6 }}>As informações do seu plano aparecerão aqui.</p>
      <section className="panel">
        <EmptyState title="Ainda não há informações disponíveis">
          Quando um profissional iniciar seu acompanhamento, seu plano e suas orientações serão exibidos nesta área.
        </EmptyState>
      </section>
      <section className="panel" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 16, flexWrap: 'wrap' }}>
        <div><h3 style={{ marginBottom: 6 }}>Registrar uma refeição</h3><p style={{ color: 'var(--text-muted)', fontSize: 13.5 }}>Registre uma refeição para consultar depois.</p></div>
        <Link className="btn btn-primary" to="/cliente/refeicoes">Registrar refeição</Link>
      </section>
    </ClientLayout>
  );
}

function ClientPlan({ current }) {
  return (
    <ClientLayout current={current}>
      <h1 style={{ fontSize: 26 }}>Meu plano alimentar</h1>
      <p className="date" style={{ marginTop: 6 }}>Seu plano e orientações nutricionais</p>
      <section className="panel">
        <EmptyState title="Nenhum plano alimentar disponível">
          Seu plano aparecerá aqui quando for cadastrado pelo profissional responsável pelo acompanhamento.
        </EmptyState>
      </section>
    </ClientLayout>
  );
}

function ClientProgress({ current }) {
  return (
    <ClientLayout current={current}>
      <h1 style={{ fontSize: 26 }}>Minha evolução</h1>
      <p className="date" style={{ marginTop: 6 }}>Avaliações registradas no acompanhamento</p>
      <section className="panel">
        <EmptyState title="Nenhuma avaliação registrada">
          Quando houver avaliações, seu histórico de evolução será exibido nesta página.
        </EmptyState>
      </section>
    </ClientLayout>
  );
}

function ClientMeals({ current }) {
  const [fileName, setFileName] = useState('');

  return (
    <ClientLayout current={current}>
      <h1 style={{ fontSize: 26 }}>Registrar refeição</h1>
      <p className="date" style={{ marginTop: 6 }}>Selecione uma foto para anexar ao registro.</p>
      <label className="upload-box" htmlFor="meal-photo" style={{ display: 'block', marginTop: 22 }}>
        <svg fill="none" stroke="currentColor" strokeWidth="1.6" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 16V4M12 4l-4 4M12 4l4 4" /><path d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2" />
        </svg>
        <div style={{ fontWeight: 600 }}>Selecione uma foto da refeição</div>
        <p>Arquivos JPG ou PNG</p>
      </label>
      <input
        className="file-input"
        id="meal-photo"
        type="file"
        accept="image/jpeg,image/png"
        onChange={(event) => setFileName(event.target.files?.[0]?.name ?? '')}
      />
      {fileName && <p className="notice" role="status">Arquivo selecionado: {fileName}. A análise e o salvamento ainda não estão conectados.</p>}
      <section className="panel">
        <EmptyState title="Nenhuma refeição registrada">
          Os registros feitos durante o acompanhamento serão exibidos nesta área.
        </EmptyState>
      </section>
    </ClientLayout>
  );
}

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
  const normalized = path.replace(/\.html$/, '').replace(/\/+$/, '') || '/';
  const legacyRoutes = {
    '/index': '/',
    '/painel-profissional': '/profissional',
    '/painel-cliente': '/cliente',
    '/meu-plano': '/cliente/plano',
    '/minha-evolucao': '/cliente/evolucao',
    '/registrar-refeicao': '/cliente/refeicoes',
    '/plano-alimentar': '/profissional/planos',
  };
  return legacyRoutes[normalized] ?? normalized;
}

export default function App() {
  const [path, setPath] = useState(() => normalizePath(window.location.pathname));
  const [user, setUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(() => Boolean(getAccessToken()));

  useEffect(() => {
    const handlePopState = () => setPath(normalizePath(window.location.pathname));
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  useEffect(() => {
    if (!getAccessToken()) return;
    let active = true;
    getCurrentUser()
      .then((currentUser) => { if (active) setUser(currentUser); })
      .catch(() => { clearAccessToken(); })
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

  const isProfessionalPath = path.startsWith('/profissional') || path === '/perfil-cliente' || path === '/nova-avaliacao';
  const isClientPath = path.startsWith('/cliente');
  const isProtectedPath = isProfessionalPath || isClientPath;

  useEffect(() => {
    if (authChecking) return;
    if (isProtectedPath && !user) {
      navigate('/');
      return;
    }
    if (user && (path === '/' || path === '/cadastro')) {
      navigate(user.tipo_usuario === 'nutricionista' ? '/profissional' : '/cliente');
      return;
    }
    if (user?.tipo_usuario === 'cliente' && isProfessionalPath) navigate('/cliente');
    if (user?.tipo_usuario === 'nutricionista' && isClientPath) navigate('/profissional');
  }, [authChecking, isProtectedPath, isProfessionalPath, isClientPath, path, user]);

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
  } else switch (path) {
    case '/':
      page = <Login />;
      break;
    case '/cadastro':
      page = <Registration />;
      break;
    case '/profissional':
      page = <ProfessionalDashboard current={path} />;
      break;
    case '/profissional/clientes':
      page = <ProfessionalClients current={path} />;
      break;
    case '/profissional/planos':
      page = <ProfessionalPlans current={path} />;
      break;
    case '/perfil-cliente':
      page = <ProfessionalClientData current="/profissional/clientes" />;
      break;
    case '/nova-avaliacao':
      page = <ProfessionalClientData current="/profissional/clientes" assessment />;
      break;
    case '/cliente':
      page = <ClientDashboard current={path} />;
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

  return (
    <AuthContext.Provider value={{ user, onLogout: handleLogout, onAuthenticated: handleAuthenticated }}>
      <NavigationContext.Provider value={navigate}>{page}</NavigationContext.Provider>
    </AuthContext.Provider>
  );
}
