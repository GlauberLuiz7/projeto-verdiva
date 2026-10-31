import { useState } from 'react';
import { apagarRefeicao, listarNutricionistas, obterMeuDiario, obterMeuPlano, vincularNutricionista } from '../api.js';
import { Avatar, BotaoSair, Brand, BuscaCrn, EmptyState, ErrorMessage, Loading } from '../components.jsx';
import { Link, useAuth } from '../context.jsx';
import { useCarregar } from '../hooks.js';
import { DiarioView, NovaRefeicao } from './Diario.jsx';
import { PlanoVisualizacao } from './Planos.jsx';

function ClientHeader({ current }) {
  const { user, foto } = useAuth();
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
        <Link className={`account-link${current === '/cliente/conta' ? ' active' : ''}`} to="/cliente/conta" title="Meus dados">
          <Avatar foto={foto} />
          <span className="client-account-name">{user?.nome || 'Cliente'}</span>
        </Link>
        <BotaoSair className="logout client-logout" />
      </div>
    </header>
  );
}

export function ClientLayout({ current, children }) {
  return (
    <div className="screen active">
      <div className="client-shell">
        <ClientHeader current={current} />
        <main className="client-main">{children}</main>
      </div>
    </div>
  );
}

function NutricionistaPanel() {
  const { user, refreshUser } = useAuth();
  const [editando, setEditando] = useState(false);
  const [escolha, setEscolha] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState('');
  const atual = user?.nutricionista;
  const mostrarFormulario = !atual || editando;
  const { carregando, erro: erroLista, dados: lista } = useCarregar(
    () => (mostrarFormulario ? listarNutricionistas() : Promise.resolve([])),
    [mostrarFormulario],
  );

  async function salvar(event) {
    event.preventDefault();
    setErro('');
    setSalvando(true);
    try {
      await vincularNutricionista(escolha ? Number(escolha) : null);
      await refreshUser();
      setEditando(false);
      setEscolha('');
    } catch (requestError) {
      setErro(requestError.message);
    } finally {
      setSalvando(false);
    }
  }

  return (
    <section className="panel">
      <div className="panel-head"><h3>Seu nutricionista</h3></div>
      {!mostrarFormulario && (
        <div className="panel-head" style={{ marginBottom: 0 }}>
          <p>{atual.nome} <span style={{ color: 'var(--text-muted)' }}>· {atual.crn || 'Estudante de nutrição'}</span></p>
          <button className="link-action" type="button" onClick={() => setEditando(true)}>Trocar</button>
        </div>
      )}
      {mostrarFormulario && (
        <>
          {!atual && <p style={{ color: 'var(--text-muted)', fontSize: 13.5, marginBottom: 16 }}>Escolha o profissional que vai acompanhar você. Ele passa a ver seus dados de acompanhamento.</p>}
          <ErrorMessage>{erroLista || erro}</ErrorMessage>
          {carregando && !lista && <Loading />}
          {lista && lista.length === 0 && <p style={{ color: 'var(--text-muted)', fontSize: 13.5 }}>Ainda não há nutricionistas cadastrados na plataforma.</p>}
          {lista && lista.length > 0 && (
            <form className="inline-form" onSubmit={salvar}>
              <div className="field">
                <label htmlFor="escolha-nutri">Nutricionista</label>
                <select id="escolha-nutri" value={escolha} onChange={(event) => setEscolha(event.target.value)} required={!atual}>
                  <option value="">{atual ? 'Remover vínculo' : 'Selecione'}</option>
                  {lista.map((n) => <option key={n.id} value={n.id}>{n.nome} · {n.crn}</option>)}
                </select>
              </div>
              <button className="btn btn-primary btn-inline" type="submit" disabled={salvando}>{salvando ? 'Salvando…' : 'Salvar'}</button>
              {atual && <button className="btn btn-ghost" type="button" onClick={() => setEditando(false)}>Cancelar</button>}
            </form>
          )}
          {lista && lista.length > 0 && (
            <div style={{ marginTop: 16 }}>
              <BuscaCrn id="painel-crn-nutri" onEncontrar={(n) => setEscolha(String(n.id))} />
              {escolha && <p style={{ color: 'var(--text-muted)', fontSize: 13 }}>Clique em “Salvar” para confirmar.</p>}
            </div>
          )}
        </>
      )}
    </section>
  );
}

export function ClientDashboard({ current }) {
  return (
    <ClientLayout current={current}>
      <h1 style={{ fontSize: 26 }}>Seu acompanhamento</h1>
      <p className="date" style={{ marginTop: 6 }}>As informações do seu plano aparecerão aqui.</p>
      <NutricionistaPanel />
      <section className="panel">
        <EmptyState title="Ainda não há informações disponíveis">
          Quando seu profissional iniciar o acompanhamento, seu plano e suas orientações serão exibidos nesta área.
        </EmptyState>
      </section>
      <section className="panel" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 16, flexWrap: 'wrap' }}>
        <div><h3 style={{ marginBottom: 6 }}>Registrar uma refeição</h3><p style={{ color: 'var(--text-muted)', fontSize: 13.5 }}>Registre uma refeição para consultar depois.</p></div>
        <Link className="btn btn-primary btn-inline" to="/cliente/refeicoes">Registrar refeição</Link>
      </section>
    </ClientLayout>
  );
}

export function ClientPlan({ current }) {
  const { carregando, erro, dados: plano } = useCarregar(obterMeuPlano);
  return (
    <ClientLayout current={current}>
      <h1 style={{ fontSize: 26 }}>Meu plano alimentar</h1>
      <p className="date" style={{ marginTop: 6, marginBottom: 20 }}>Seu plano e orientações nutricionais, definidos pelo profissional que acompanha você</p>
      <ErrorMessage>{erro}</ErrorMessage>
      {carregando && !plano && <Loading />}
      {!carregando && !erro && !plano && (
        <section className="panel">
          <EmptyState title="Nenhum plano alimentar ativo">
            Seu plano aparecerá aqui quando o profissional responsável pelo seu acompanhamento ativá-lo.
          </EmptyState>
        </section>
      )}
      {plano && <PlanoVisualizacao plano={plano} />}
    </ClientLayout>
  );
}

export function ClientProgress({ current }) {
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

export function ClientMeals({ current }) {
  const [foco, setFoco] = useState(null);
  return (
    <ClientLayout current={current}>
      <h1 style={{ fontSize: 26 }}>Minhas refeições</h1>
      <p className="date" style={{ marginTop: 6 }}>
        Registre o que comeu, em gramas ou em medidas caseiras. Os valores vêm da tabela TACO e o seu profissional acompanha.
      </p>
      <NovaRefeicao onRegistrada={(data) => setFoco((atual) => ({ data, n: (atual?.n ?? 0) + 1 }))} />
      <p className="notice">O registro por foto, com estimativa feita por inteligência artificial, chega numa próxima etapa.</p>
      <DiarioView
        carregar={obterMeuDiario}
        onApagar={apagarRefeicao}
        foco={foco}
        vazio="Use o formulário acima para registrar o que você comeu."
      />
    </ClientLayout>
  );
}
