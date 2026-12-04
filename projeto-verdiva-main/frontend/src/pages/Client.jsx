import { useState } from 'react';
import { apagarRefeicao, listarMinhasAvaliacoes, obterFotoMinhaRefeicao, obterMeuDiario, obterMeuPlano, vincularNutricionista } from '../api.js';
import { Avatar, BotaoMenu, BotaoSair, Brand, BuscaCrn, EmptyState, ErrorMessage, formatarData, Loading } from '../components.jsx';
import { Link, useAuth } from '../context.jsx';
import { useCarregar } from '../hooks.js';
import { GraficoEvolucao } from '../GraficoEvolucao.jsx';
import { MetaAguaCliente } from '../MetaAgua.jsx';
import { DiarioView, NovaRefeicao } from './Diario.jsx';
import { PlanoVisualizacao } from './Planos.jsx';
import { ResumoAcompanhamento } from '../ResumoAcompanhamento.jsx';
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
  const [encontrado, setEncontrado] = useState(null); // achado pelo CRN, ainda não vinculado
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState('');
  const atual = user?.nutricionista;
  const mostrarFormulario = !atual || editando;

  async function vincular(crn) {
    // O backend encerra os planos do nutricionista anterior (ver trocar_nutricionista).
    if (crn === null && !window.confirm('Remover o vínculo com seu nutricionista? Ele deixa de ver seu acompanhamento e o plano alimentar dele é encerrado.')) return;
    if (crn !== null && atual && atual.crn !== crn
      && !window.confirm(`Trocar de nutricionista? O plano alimentar de ${atual.nome} será encerrado e ${atual.nome} deixa de ver seu acompanhamento.`)) return;
    setErro('');
    setSalvando(true);
    try {
      await vincularNutricionista(crn);
      await refreshUser();
      setEditando(false);
      setEncontrado(null);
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
          <button className="link-action" type="button" onClick={() => setEditando(true)}>Trocar nutricionista</button>
        </div>
      )}
      {mostrarFormulario && (
        <>
          <p style={{ color: 'var(--text-muted)', fontSize: 13.5, marginBottom: 16 }}>
            {atual
              ? `Hoje você é acompanhado(a) por ${atual.nome}. Busque o CRN do novo nutricionista e clique em "Vincular" para concluir a troca. Nada muda até você confirmar.`
              : 'Você ainda não tem um nutricionista vinculado. Peça o CRN ao seu profissional e informe aqui para que ele acompanhe você.'}
          </p>
          <ErrorMessage>{erro}</ErrorMessage>
          <BuscaCrn id="painel-crn-nutri" rotulo="CRN do nutricionista" onEncontrar={setEncontrado} />
          {(encontrado || atual) && (
            <div className="form-actions" style={{ marginTop: 0 }}>
              {encontrado && (
                <button className="btn btn-primary btn-inline" type="button" disabled={salvando} onClick={() => vincular(encontrado.crn)}>
                  {salvando ? 'Salvando…' : `Vincular a ${encontrado.nome}`}
                </button>
              )}
              {atual && <button className="btn btn-outline btn-inline" type="button" disabled={salvando} onClick={() => vincular(null)}>Remover vínculo</button>}
              {atual && <button className="btn btn-ghost" type="button" disabled={salvando} onClick={() => { setEditando(false); setEncontrado(null); setErro(''); }}>Cancelar</button>}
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
      <p className="date" style={{ marginTop: 6 }}>Suas consultas, cálculos e anamnese, com as datas em que foram feitos.</p>
      <NutricionistaPanel />
      <MetaAguaCliente />
      <ResumoAcompanhamento />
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
      <DiarioView
        carregar={obterMeuDiario}
        onApagar={apagarRefeicao}
        carregarFoto={obterFotoMinhaRefeicao}
        foco={foco}
        vazio="Use o formulário acima para registrar o que você comeu."
      />
    </ClientLayout>
  );
}
