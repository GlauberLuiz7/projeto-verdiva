import { useState } from 'react';
import { apagarRefeicao, listarMinhasAvaliacoes, listarNutricionistas, obterMeuDiario, obterMeuPlano, vincularNutricionista } from '../api.js';
import { Avatar, BotaoMenu, BotaoSair, Brand, BuscaCrn, EmptyState, ErrorMessage, formatarData, Loading } from '../components.jsx';
import { Link, useAuth } from '../context.jsx';
import { useCarregar } from '../hooks.js';
import { GraficoEvolucao } from '../GraficoEvolucao.jsx';
import { MetaAguaCliente } from '../MetaAgua.jsx';
import { DiarioView, NovaRefeicao } from './Diario.jsx';
import { PlanoVisualizacao } from './Planos.jsx';
import { TabelaAvaliacoes } from './Professional.jsx';

function ClientHeader({ current }) {
  const { user, foto } = useAuth();
  // Celular/tablet: links atrás do botão ☰ (ver ProfessionalSidebar).
  const [menuAberto, setMenuAberto] = useState(false);
  const links = [
    ['/cliente', 'Painel'],
    ['/cliente/plano', 'Meu plano'],
    ['/cliente/refeicoes', 'Minhas refeições'],
    ['/cliente/evolucao', 'Minha evolução'],
  ];

  return (
    <header className={`client-topbar${menuAberto ? ' menu-aberto' : ''}`}>
      <Brand />
      <nav className="client-nav" id="menu-cliente" aria-label="Navegação do cliente" onClick={() => setMenuAberto(false)}>
        {links.map(([to, label]) => <Link key={to} className={current === to ? 'active' : ''} to={to}>{label}</Link>)}
      </nav>
      <div className="client-account">
        <Link className={`account-link${current === '/cliente/conta' ? ' active' : ''}`} to="/cliente/conta" title="Meus dados">
          <Avatar foto={foto} />
          <span className="client-account-name">{user?.nome || 'Cliente'}</span>
        </Link>
        <BotaoSair className="logout client-logout" />
      </div>
      <BotaoMenu aberto={menuAberto} onClick={() => setMenuAberto((v) => !v)} controla="menu-cliente" />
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
      <MetaAguaCliente />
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

// [campo, rótulo, unidade, casas decimais] dos cartões de evolução.
const INDICADORES = [
  ['peso', 'Peso', 'kg', 1],
  ['imc', 'IMC', '', 1],
  ['circunferencia_cintura', 'Cintura', 'cm', 1],
  ['percentual_gordura', 'Gordura corporal', '%', 1],
];

function numeroBr(valor, casas) {
  return valor.toLocaleString('pt-BR', { maximumFractionDigits: casas });
}

/** Valor da avaliação mais recente e a diferença em relação à primeira que tem esse dado. */
function CartaoEvolucao({ avaliacoes, campo, rotulo, unidade, casas }) {
  const comValor = avaliacoes.filter((a) => a[campo] != null);
  if (comValor.length === 0) return null;
  const atual = comValor[0];
  const primeira = comValor[comValor.length - 1];
  const diferenca = atual[campo] - primeira[campo];
  const sufixo = unidade ? ` ${unidade}` : '';
  return (
    <div className="stat-card">
      <div className="n">{numeroBr(atual[campo], casas)}{sufixo}</div>
      <div className="l">{rotulo}</div>
      {comValor.length > 1 && (
        <div className="l">
          {diferenca === 0 ? 'Sem variação' : `${diferenca > 0 ? '+' : '−'}${numeroBr(Math.abs(diferenca), casas)}${sufixo}`}
          {' '}desde {formatarData(primeira.data)}
        </div>
      )}
    </div>
  );
}

export function ClientProgress({ current }) {
  const { carregando, erro, dados: avaliacoes } = useCarregar(listarMinhasAvaliacoes);
  return (
    <ClientLayout current={current}>
      <h1 style={{ fontSize: 26 }}>Minha evolução</h1>
      <p className="date" style={{ marginTop: 6, marginBottom: 20 }}>Avaliações registradas no acompanhamento</p>
      <ErrorMessage>{erro}</ErrorMessage>
      {carregando && !avaliacoes && <Loading />}
      {avaliacoes && avaliacoes.length === 0 && (
        <section className="panel">
          <EmptyState title="Nenhuma avaliação registrada">
            Quando houver avaliações, seu histórico de evolução será exibido nesta página.
          </EmptyState>
        </section>
      )}
      {avaliacoes && avaliacoes.length > 0 && (
        <>
          <div className="cards-row" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', marginBottom: 0 }}>
            {INDICADORES.map(([campo, rotulo, unidade, casas]) => (
              <CartaoEvolucao key={campo} avaliacoes={avaliacoes} campo={campo} rotulo={rotulo} unidade={unidade} casas={casas} />
            ))}
          </div>
          <section className="panel" style={{ marginTop: 20 }}>
            <div className="panel-head"><h3>Evolução corporal</h3></div>
            <GraficoEvolucao avaliacoes={avaliacoes} />
          </section>
          <section className="panel" style={{ marginTop: 20 }}>
            <div className="panel-head">
              <h3>Histórico de avaliações</h3>
              <span className="date">{avaliacoes.length} {avaliacoes.length === 1 ? 'avaliação' : 'avaliações'}</span>
            </div>
            <TabelaAvaliacoes avaliacoes={avaliacoes} />
          </section>
        </>
      )}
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
