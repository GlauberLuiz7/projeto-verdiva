import { useEffect, useState } from 'react';
import {
  cadastrarClienteProfissional,
  confirmarVinculoCliente,
  listarAnamneses,
  listarAvaliacoes,
  listarClientes,
  obterCliente,
  obterDiarioDoCliente,
  obterFotoRefeicaoDoCliente,
  obterFotosClientes,
  obterResumo,
  salvarAnamnese,
  salvarAvaliacao,
  solicitarVinculoCliente,
} from '../api.js';
import * as calc from '../calculos.js';
import { Avatar, BotaoMenu, BotaoSair, CAMPO_TELEFONE, digitosTelefone, EmptyState, ErrorMessage, formatarCpf, formatarData, formatarDataHora, formatarTelefone, iniciais, Loading, Brand, mostrarTelefone } from '../components.jsx';
import { Link, useAuth, useNavigation } from '../context.jsx';
import { useAtraso, useCarregar } from '../hooks.js';
import { GraficoEvolucao } from '../GraficoEvolucao.jsx';
import { MetaAguaEditor } from '../MetaAgua.jsx';
import { DiarioView } from './Diario.jsx';
import { PlanoTab } from './Planos.jsx';

/** Data (AAAA-MM-DD) de quem completa `anos` hoje: limite do campo de nascimento. */
function dataHaAnos(anos) {
  const hoje = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return `${hoje.getFullYear() - anos}-${pad(hoje.getMonth() + 1)}-${pad(hoje.getDate())}`;
}

/** Fotos dos clientes listados ({ id: dataUrl }). Se a busca falhar, ficam as iniciais. */
function useFotosClientes(ids) {
  const chave = ids.join(',');
  const [fotos, setFotos] = useState({});
  useEffect(() => {
    let ativo = true;
    obterFotosClientes(chave ? chave.split(',') : [])
      .then((resultado) => { if (ativo) setFotos(resultado); })
      .catch(() => { if (ativo) setFotos({}); });
    return () => { ativo = false; };
  }, [chave]);
  return fotos;
}

function ClienteAvatar({ nome, foto }) {
  return (
    <span className={`mini-avatar${foto ? ' mini-avatar-foto' : ''}`} aria-hidden="true">
      {foto ? <img src={foto} alt="" /> : iniciais(nome)}
    </span>
  );
}

function ProfessionalSidebar({ current }) {
  const { user, foto } = useAuth();
  // Celular/tablet: o menu vira uma barra no topo com o botão ☰. Trocar de página remonta o
  // componente e fecha o menu; clicar num link da página atual também fecha.
  const [menuAberto, setMenuAberto] = useState(false);
  const links = [
    ['/profissional', 'Painel'],
    ['/profissional/clientes', 'Clientes'],
    ['/profissional/alimentos', 'Alimentos'],
    ['/profissional/calculadoras', 'Calculadoras'],
    ['/profissional/planos', 'Planos alimentares'],
  ];

  return (
    <aside className={`sidebar${menuAberto ? ' menu-aberto' : ''}`}>
      <div className="sidebar-top">
        <Brand />
        <BotaoMenu aberto={menuAberto} onClick={() => setMenuAberto((v) => !v)} controla="menu-profissional" />
      </div>
      <div className="sidebar-menu" id="menu-profissional">
      <ul className="sidebar-nav" onClick={() => setMenuAberto(false)}>
        {links.map(([to, label]) => (
          <li key={to}><Link className={current === to ? 'active' : ''} to={to}>{label}</Link></li>
        ))}
        <li><a href="https://www.tbca.net.br/" target="_blank" rel="noreferrer">Consultar TBCA (site externo)</a></li>
      </ul>
      <div className="sidebar-foot">
        <Link className={`account-link${current === '/profissional/conta' ? ' active' : ''}`} to="/profissional/conta" title="Meus dados">
          <Avatar foto={foto} />
          <div className="who">{user?.nome || 'Profissional'}<div className="role">{user?.tipo_profissional === 'estudante' ? 'Estudante de nutrição' : 'Nutricionista'}</div></div>
        </Link>
        <BotaoSair />
      </div>
      </div>
    </aside>
  );
}

export function ProfessionalLayout({ current, children }) {
  return (
    <div className="screen active">
      <div className="shell">
        <ProfessionalSidebar current={current} />
        <main className="main">{children}</main>
      </div>
    </div>
  );
}

function ClientTable({ clientes }) {
  const fotos = useFotosClientes(clientes.map((cliente) => cliente.id));
  return (
    <div className="table-scroll">
    <table className="client-table">
      <thead>
        <tr><th>Código</th><th>Nome</th><th>Idade</th><th>Última avaliação</th><th>Telefone</th><th>E-mail</th></tr>
      </thead>
      <tbody>
        {clientes.map((cliente) => (
          <tr key={cliente.id}>
            <td style={{ color: 'var(--text-muted)', fontVariantNumeric: 'tabular-nums' }}>{cliente.codigo}</td>
            <td>
              <div className="name-cell">
                <ClienteAvatar nome={cliente.nome} foto={fotos[cliente.id]} />
                <Link className="name-link" to={`/profissional/clientes/${cliente.id}`}>{cliente.nome}</Link>
              </div>
            </td>
            <td>{cliente.idade} anos</td>
            <td>{cliente.ultima_avaliacao ? formatarData(cliente.ultima_avaliacao) : <span style={{ color: 'var(--text-muted)' }}>Sem avaliação</span>}</td>
            <td>{mostrarTelefone(cliente.telefone)}</td>
            <td>{cliente.email}</td>
          </tr>
        ))}
      </tbody>
    </table>
    </div>
  );
}

function SemClientes() {
  const { user } = useAuth();
  if (user?.tipo_profissional === 'estudante') {
    return <>Use “Cadastrar cliente” para um cliente novo ou “Vincular cliente existente” para quem já tem conta (com a autorização dele, por código no e-mail).</>;
  }
  return <>Use “Cadastrar cliente” ou “Vincular cliente existente”. Seus clientes também aparecem aqui quando escolhem você (pela lista ou pelo seu CRN) no cadastro ou no painel deles.</>;
}

export function ProfessionalDashboard({ current }) {
  const { carregando, erro, dados } = useCarregar(obterResumo);

  return (
    <ProfessionalLayout current={current}>
      <div className="page-head">
        <div><h1>Painel profissional</h1><p className="date">Resumo do acompanhamento</p></div>
      </div>
      <ErrorMessage>{erro}</ErrorMessage>
      {carregando && <Loading />}
      {dados && (
        <>
          <div className="cards-row">
            <div className="stat-card"><div className="n">{dados.total_clientes}</div><div className="l">Clientes vinculados</div></div>
            <div className="stat-card"><div className="n">{dados.total_anamneses}</div><div className="l">Anamneses registradas</div></div>
            <div className="stat-card"><div className="n">{dados.total_avaliacoes}</div><div className="l">Avaliações corporais</div></div>
          </div>
          <section className="panel">
            <div className="panel-head">
              <h3>Clientes recentes</h3>
              <Link className="link-action" to="/profissional/clientes">Ver todos</Link>
            </div>
            {dados.clientes_recentes.length === 0
              ? <EmptyState title="Nenhum cliente vinculado ainda"><SemClientes /></EmptyState>
              : <ClientTable clientes={dados.clientes_recentes} />}
          </section>
        </>
      )}
    </ProfessionalLayout>
  );
}

export function ProfessionalClients({ current }) {
  const [busca, setBusca] = useState('');
  const buscaAplicada = useAtraso(busca.trim());
  const { carregando, erro, dados } = useCarregar(() => listarClientes(buscaAplicada), [buscaAplicada]);
  const { user } = useAuth();

  return (
    <ProfessionalLayout current={current}>
      <div className="page-head">
        <div><h1>Clientes</h1><p className="date">Acompanhamentos vinculados a você</p></div>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <Link className="btn btn-outline btn-inline" to="/profissional/clientes/vincular">Vincular cliente existente</Link>
          <Link className="btn btn-primary btn-inline" to="/profissional/clientes/novo">+ Cadastrar cliente</Link>
        </div>
      </div>
      <section className="panel">
        <div className="panel-head">
          <h3>Lista de clientes</h3>
          <input
            className="search"
            type="search"
            placeholder="Buscar por nome ou código"
            aria-label="Buscar cliente por nome ou código"
            value={busca}
            onChange={(event) => setBusca(event.target.value)}
          />
        </div>
        <ErrorMessage>{erro}</ErrorMessage>
        {carregando && !dados && <Loading />}
        {dados && dados.length > 0 && <ClientTable clientes={dados} />}
        {dados && dados.length === 0 && (
          buscaAplicada
            ? <EmptyState title="Nenhum cliente encontrado">Nenhum cliente seu tem esse nome ou código. Confira a grafia ou limpe a busca.</EmptyState>
            : <EmptyState title="Sua lista de clientes está vazia"><SemClientes /></EmptyState>
        )}
      </section>
    </ProfessionalLayout>
  );
}

/* ---------- perfil do cliente ---------- */

const CAMPOS_ANAMNESE = [
  ['historico_saude', 'Histórico de saúde', true],
  ['medicamentos', 'Medicamentos em uso', true],
  ['historico_alimentar', 'Histórico alimentar', false],
  ['rotina_alimentar', 'Rotina alimentar', false],
  ['consumo_agua', 'Consumo de água', false],
  ['qualidade_sono', 'Qualidade do sono', false],
  ['funcionamento_intestinal', 'Funcionamento intestinal', false],
  ['observacoes', 'Observações', false],
];

const FORMULARIO_VAZIO = Object.fromEntries(CAMPOS_ANAMNESE.map(([campo]) => [campo, '']));

// [campo, rótulo, obrigatório]. Peso e altura vão na avaliação; o resto é medida corporal (opcional).
const CAMPOS_PESO_ALTURA = [
  ['peso', 'Peso atual (kg)', true],
  ['altura', 'Altura (cm)', true],
];
const CAMPOS_MEDIDAS = [
  ['circunferencia_cintura', 'Circunferência da cintura (cm)'],
  ['circunferencia_abdominal', 'Circunferência abdominal (cm)'],
  ['circunferencia_quadril', 'Circunferência do quadril (cm)'],
  ['circunferencia_braco', 'Circunferência do braço (cm)'],
  ['percentual_gordura', 'Percentual de gordura (%)'],
  ['massa_magra', 'Massa magra (kg)'],
];
const AVALIACAO_VAZIA = Object.fromEntries(
  [...CAMPOS_PESO_ALTURA, ...CAMPOS_MEDIDAS, ['observacoes']].map(([campo]) => [campo, '']),
);

function numero(valor, casas = 1) {
  return valor == null ? '—' : valor.toLocaleString('pt-BR', { maximumFractionDigits: casas });
}

function imcDe(peso, altura) {
  const p = Number(String(peso).replace(',', '.'));
  const a = Number(String(altura).replace(',', '.')) / 100;
  return p > 0 && a > 0 ? p / (a * a) : null;
}

function CamposNumericos({ campos, valores, alterar, prefixo }) {
  return (
    <div className="form-grid">
      {campos.map(([campo, rotulo, obrigatorio]) => (
        <div key={campo} className="field">
          <label htmlFor={`${prefixo}-${campo}`}>{rotulo}</label>
          <input
            id={`${prefixo}-${campo}`}
            type="number"
            inputMode="decimal"
            step="0.01"
            min="0"
            value={valores[campo]}
            onChange={(event) => alterar(campo, event.target.value)}
            required={Boolean(obrigatorio)}
          />
        </div>
      ))}
    </div>
  );
}

function ImcPrevia({ peso, altura }) {
  const imc = imcDe(peso, altura);
  return imc ? <p className="notice">IMC calculado: <strong>{numero(imc)}</strong> kg/m²</p> : null;
}

/* ---------- cadastro de cliente pelo profissional ---------- */

export function ProfessionalNewClient({ current }) {
  const navigate = useNavigation();
  const [avaliacao, setAvaliacao] = useState(AVALIACAO_VAZIA);
  const [anamnese, setAnamnese] = useState(FORMULARIO_VAZIO);
  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);

  const alterarAvaliacao = (campo, valor) => setAvaliacao((atual) => ({ ...atual, [campo]: valor }));
  const voltar = <Link className="back-link" to="/profissional/clientes">← Voltar aos clientes</Link>;

  async function enviar(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setErro('');
    setSalvando(true);
    try {
      const cliente = await cadastrarClienteProfissional({
        nome: form.get('nome'),
        cpf: form.get('cpf').replace(/\D/g, ''),
        data_nascimento: form.get('data_nascimento'),
        telefone: digitosTelefone(form.get('telefone')),
        email: form.get('email'),
        sexo: form.get('sexo'),
        atividade: form.get('atividade'),
        aceite_termos: form.get('aceite_termos') === 'on',
        avaliacao,
        anamnese,
      });
      navigate(`/profissional/clientes/${cliente.id}?novo=1`);
    } catch (requestError) {
      setErro(requestError.message);
      setSalvando(false);
      window.scrollTo(0, 0);
    }
  }

  return (
    <ProfessionalLayout current={current}>
      {voltar}
      <div className="page-head"><div><h1>Cadastrar cliente</h1><p className="date">O cliente já fica vinculado a você, com a primeira avaliação registrada</p></div></div>
      <ErrorMessage>{erro}</ErrorMessage>
      <form onSubmit={enviar}>
        <section className="panel">
          <div className="panel-head"><h3>Dados pessoais</h3></div>
          <div className="form-grid">
            <div className="field full"><label htmlFor="novo-nome">Nome completo</label><input id="novo-nome" name="nome" maxLength="100" required /></div>
            <div className="field"><label htmlFor="novo-cpf">CPF (11 dígitos, só números)</label><input id="novo-cpf" name="cpf" inputMode="numeric" pattern="[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}" maxLength="14" required onInput={(e) => { e.target.value = formatarCpf(e.target.value); }} /></div>
            <div className="field"><label htmlFor="novo-nascimento">Data de nascimento</label><input id="novo-nascimento" name="data_nascimento" type="date" lang="pt-BR" max={dataHaAnos(12)} required /><small className="field-hint">O cliente precisa ter 12 anos ou mais.</small></div>
            <div className="field"><label htmlFor="novo-telefone">Telefone</label><input id="novo-telefone" name="telefone" {...CAMPO_TELEFONE} required onInput={(e) => { e.target.value = formatarTelefone(e.target.value); }} /></div>
            <div className="field"><label htmlFor="novo-email">E-mail</label><input id="novo-email" name="email" type="email" maxLength="255" required /></div>
            <div className="field">
              <label htmlFor="novo-sexo">Sexo</label>
              <select id="novo-sexo" name="sexo" defaultValue="" required>
                <option value="" disabled>Selecione</option>
                <option value="Feminino">Feminino</option>
                <option value="Masculino">Masculino</option>
                <option value="Outro">Outro</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="novo-atividade">Pratica atividade física?</label>
              <select id="novo-atividade" name="atividade" defaultValue="Sim" required><option value="Sim">Sim</option><option value="Não">Não</option></select>
            </div>
          </div>
          <p className="notice">O cliente não recebe senha neste cadastro: para entrar, ele usa <strong>“Esqueci minha senha”</strong> na tela de login com este e-mail e cria a própria senha.</p>
        </section>

        <section className="panel" style={{ marginTop: 20 }}>
          <div className="panel-head"><h3>Peso e altura</h3></div>
          <CamposNumericos campos={CAMPOS_PESO_ALTURA} valores={avaliacao} alterar={alterarAvaliacao} prefixo="novo" />
          <ImcPrevia peso={avaliacao.peso} altura={avaliacao.altura} />
        </section>

        <section className="panel" style={{ marginTop: 20 }}>
          <div className="panel-head"><h3>Medidas corporais</h3><span className="date">Opcional</span></div>
          <CamposNumericos campos={CAMPOS_MEDIDAS} valores={avaliacao} alterar={alterarAvaliacao} prefixo="novo" />
          <div className="field" style={{ marginTop: 18 }}>
            <label htmlFor="novo-obs-avaliacao">Observações da avaliação</label>
            <textarea id="novo-obs-avaliacao" rows={2} maxLength={2000} value={avaliacao.observacoes} onChange={(event) => alterarAvaliacao('observacoes', event.target.value)} />
          </div>
        </section>

        <section className="panel" style={{ marginTop: 20 }}>
          <div className="panel-head"><h3>Anamnese nutricional</h3><span className="date">Opcional: pode ser preenchida depois no perfil</span></div>
          <div className="form-grid">
            {CAMPOS_ANAMNESE.map(([campo, rotulo, larga]) => (
              <div key={campo} className={`field${larga ? ' full' : ''}`}>
                <label htmlFor={`novo-anamnese-${campo}`}>{rotulo}</label>
                <textarea id={`novo-anamnese-${campo}`} rows={3} maxLength={5000} value={anamnese[campo]} onChange={(event) => setAnamnese((atual) => ({ ...atual, [campo]: event.target.value }))} />
              </div>
            ))}
          </div>
        </section>

        <section className="panel" style={{ marginTop: 20 }}>
          <div className="checkbox-field">
            <input id="novo-consentimento" name="aceite_termos" type="checkbox" required />
            <label htmlFor="novo-consentimento">Confirmo que o cliente conhece os <a href="/termos" target="_blank" rel="noreferrer">Termos de Uso</a> e a <a href="/privacidade" target="_blank" rel="noreferrer">Política de Privacidade</a> da Verdiva e autorizou o tratamento dos dados pessoais e de saúde dele para o acompanhamento nutricional.</label>
          </div>
          <ErrorMessage>{erro}</ErrorMessage>
          <div className="form-actions">
            <button className="btn btn-primary btn-inline" type="submit" disabled={salvando}>{salvando ? 'Cadastrando…' : 'Cadastrar cliente'}</button>
            <Link className="btn btn-outline btn-inline" to="/profissional/clientes">Cancelar</Link>
          </div>
        </section>
      </form>
    </ProfessionalLayout>
  );
}

/* ---------- vincular cliente que já tem conta ---------- */

export function ProfessionalLinkClient({ current }) {
  const navigate = useNavigation();
  const [etapa, setEtapa] = useState('email'); // 'email' | 'codigo'
  const [email, setEmail] = useState('');
  const [codigo, setCodigo] = useState('');
  const [info, setInfo] = useState('');
  const [erro, setErro] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const [espera, setEspera] = useState(0);

  useEffect(() => {
    if (espera <= 0) return undefined;
    const id = setTimeout(() => setEspera((s) => s - 1), 1000);
    return () => clearTimeout(id);
  }, [espera]);

  async function executar(acao) {
    setErro('');
    setOcupado(true);
    try {
      await acao();
    } catch (requestError) {
      setErro(requestError.message);
    } finally {
      setOcupado(false);
    }
  }

  function solicitar(event) {
    event?.preventDefault();
    executar(async () => {
      setInfo((await solicitarVinculoCliente(email)).mensagem);
      setCodigo('');
      setEspera(60);
      setEtapa('codigo');
    });
  }

  function confirmar(event) {
    event.preventDefault();
    executar(async () => {
      const cliente = await confirmarVinculoCliente(email, codigo);
      navigate(`/profissional/clientes/${cliente.id}?vinculado=1`);
    });
  }

  return (
    <ProfessionalLayout current={current}>
      <Link className="back-link" to="/profissional/clientes">← Voltar aos clientes</Link>
      <div className="page-head">
        <div><h1>Vincular cliente existente</h1><p className="date">Para clientes que já têm conta na Verdiva</p></div>
      </div>
      <section className="panel" style={{ maxWidth: 640 }}>
        {etapa === 'email' && (
          <form onSubmit={solicitar}>
            <p style={{ fontSize: 14, lineHeight: 1.6, marginBottom: 18 }}>
              Informe o e-mail da conta do cliente. Ele recebe um e-mail dizendo que você pediu para acompanhá-lo, com um
              código de 6 dígitos. <strong>Com a autorização do cliente</strong> (o código), ele entra na sua base, com
              anamnese e avaliações.
            </p>
            <div className="field">
              <label htmlFor="vinculo-email">E-mail do cliente</label>
              <input id="vinculo-email" type="email" maxLength="255" value={email} onChange={(event) => setEmail(event.target.value)} required />
            </div>
            <ErrorMessage>{erro}</ErrorMessage>
            <div className="form-actions">
              <button className="btn btn-primary btn-inline" type="submit" disabled={ocupado}>{ocupado ? 'Enviando…' : 'Enviar código ao cliente'}</button>
            </div>
          </form>
        )}
        {etapa === 'codigo' && (
          <form onSubmit={confirmar}>
            {info && <p className="form-message success" role="status">{info}</p>}
            <div className="field">
              <label htmlFor="vinculo-codigo">Código que o cliente recebeu em {email}</label>
              <input
                id="vinculo-codigo"
                inputMode="numeric"
                pattern="[0-9]{6}"
                maxLength="6"
                value={codigo}
                onChange={(event) => setCodigo(event.target.value.replace(/\D/g, ''))}
                required
              />
            </div>
            <ErrorMessage>{erro}</ErrorMessage>
            <div className="form-actions" style={{ alignItems: 'center' }}>
              <button className="btn btn-primary btn-inline" type="submit" disabled={ocupado || codigo.length !== 6}>{ocupado ? 'Conferindo…' : 'Vincular cliente'}</button>
              {espera > 0
                ? <span className="date">Reenviar em {espera}s</span>
                : <button className="text-button" type="button" onClick={() => solicitar()} disabled={ocupado}>Reenviar código</button>}
              <button className="text-button" type="button" onClick={() => { setEtapa('email'); setErro(''); setInfo(''); }}>Trocar e-mail</button>
            </div>
          </form>
        )}
      </section>
    </ProfessionalLayout>
  );
}

/* ---------- calculadoras (RF06) ---------- */

const SEXO_FORMULA = { Masculino: 'M', Feminino: 'F' };

function ResultCard({ titulo, valor, unidade, detalhe }) {
  return (
    <div className="stat-card">
      <div className="l" style={{ marginTop: 0, marginBottom: 6 }}>{titulo}</div>
      <div className="n" style={{ fontSize: 26 }}>
        {valor ?? '—'}{valor != null && unidade && <span style={{ fontSize: 14, marginLeft: 4 }}>{unidade}</span>}
      </div>
      {detalhe && <div className="l">{detalhe}</div>}
    </div>
  );
}

function CampoCalculo({ id, rotulo, valor, alterar, passo = '0.01' }) {
  return (
    <div className="field">
      <label htmlFor={id}>{rotulo}</label>
      <input id={id} type="number" inputMode="decimal" step={passo} min="0" value={valor} onChange={(event) => alterar(event.target.value)} />
    </div>
  );
}

/**
 * Calculadoras nutricionais e corporais. `inicial` preenche os campos (ex.: última avaliação do cliente);
 * nada aqui é salvo: o profissional pode alterar os valores para simular.
 */
export function Calculadoras({ inicial = {}, origem }) {
  const [dados, setDados] = useState(() => ({
    peso: '', altura: '', idade: '', sexo: '', fator: '1.2', cintura: '', quadril: '',
    ...Object.fromEntries(Object.entries(inicial).filter(([, v]) => v != null).map(([k, v]) => [k, String(v)])),
  }));
  const [protocolo, setProtocolo] = useState(3);
  const [dobras, setDobras] = useState({});

  const alterar = (campo) => (valor) => setDados((atual) => ({ ...atual, [campo]: valor }));
  const n = (campo) => calc.lerNumero(dados[campo]);
  const peso = n('peso');
  const altura = n('altura');
  const idade = n('idade');
  const { sexo } = dados;
  const fator = n('fator');

  const imc = calc.imc(peso, altura);
  const faixa = calc.faixaPesoSaudavel(altura);
  const mifflin = calc.tmbMifflin(peso, altura, idade, sexo);
  const harris = calc.tmbHarrisBenedict(peso, altura, idade, sexo);
  const rcq = calc.rcq(n('cintura'), n('quadril'));

  const camposDobras = sexo ? calc.dobrasDoProtocolo(protocolo, sexo) : [];
  const valoresDobras = camposDobras.map((campo) => calc.lerNumero(dobras[campo]));
  const somaDobras = valoresDobras.every((v) => v > 0) && valoresDobras.length ? valoresDobras.reduce((a, b) => a + b, 0) : null;
  const densidade = calc.densidadeCorporal(protocolo, somaDobras, idade, sexo);
  const gordura = calc.percentualGorduraSiri(densidade);
  const composicao = calc.composicaoCorporal(peso, gordura);

  const kcal = (valor) => (valor == null ? null : numero(Math.round(valor), 0));
  const faltaSexo = !sexo && <span>Escolha o sexo da fórmula</span>;

  return (
    <>
      <section className="panel">
        <div className="panel-head"><h3>Dados para os cálculos</h3>{origem && <span className="date">{origem}</span>}</div>
        <div className="form-grid">
          <CampoCalculo id="calc-peso" rotulo="Peso (kg)" valor={dados.peso} alterar={alterar('peso')} />
          <CampoCalculo id="calc-altura" rotulo="Altura (cm)" valor={dados.altura} alterar={alterar('altura')} />
          <CampoCalculo id="calc-idade" rotulo="Idade (anos)" valor={dados.idade} alterar={alterar('idade')} passo="1" />
          <div className="field">
            <label htmlFor="calc-sexo">Sexo (base das fórmulas)</label>
            <select id="calc-sexo" value={sexo} onChange={(event) => alterar('sexo')(event.target.value)}>
              <option value="">Selecione</option>
              <option value="F">Feminino</option>
              <option value="M">Masculino</option>
            </select>
          </div>
          <div className="field full">
            <label htmlFor="calc-fator">Nível de atividade física (fator do GET)</label>
            <select id="calc-fator" value={dados.fator} onChange={(event) => alterar('fator')(event.target.value)}>
              {calc.FATORES_ATIVIDADE.map(([valor, rotulo]) => (
                <option key={valor} value={String(valor)}>{numero(valor, 3)} · {rotulo}</option>
              ))}
            </select>
          </div>
          <CampoCalculo id="calc-cintura" rotulo="Circunferência da cintura (cm)" valor={dados.cintura} alterar={alterar('cintura')} />
          <CampoCalculo id="calc-quadril" rotulo="Circunferência do quadril (cm)" valor={dados.quadril} alterar={alterar('quadril')} />
        </div>
        <p className="notice">Os valores podem ser alterados para simular: nada nesta tela é salvo.</p>
      </section>

      <section className="panel" style={{ marginTop: 20 }}>
        <div className="panel-head"><h3>Resultados</h3></div>
        <div className="cards-row" style={{ marginBottom: 0 }}>
          <ResultCard titulo="IMC" valor={imc && numero(imc)} unidade="kg/m²" detalhe={calc.classificarImc(imc)} />
          <ResultCard
            titulo="Peso para IMC adequado"
            valor={faixa && `${numero(faixa.minimo)} a ${numero(faixa.maximo)}`}
            unidade="kg"
            detalhe={faixa && 'IMC entre 18,5 e 24,9'}
          />
          <ResultCard titulo="RCQ (cintura/quadril)" valor={rcq && numero(rcq, 2)} detalhe={calc.riscoRcq(rcq, sexo) || (rcq && faltaSexo)} />
          <ResultCard titulo="TMB · Mifflin-St Jeor" valor={kcal(mifflin)} unidade="kcal/dia" detalhe={faltaSexo} />
          <ResultCard titulo="TMB · Harris-Benedict" valor={kcal(harris)} unidade="kcal/dia" detalhe={faltaSexo} />
          <ResultCard titulo="Risco pela cintura (OMS)" valor={n('cintura') ? numero(n('cintura')) : null} unidade="cm" detalhe={calc.riscoCintura(n('cintura'), sexo) || (n('cintura') && faltaSexo)} />
          <ResultCard titulo="GET · Mifflin × fator" valor={kcal(calc.get(mifflin, fator))} unidade="kcal/dia" />
          <ResultCard titulo="GET · Harris-Benedict × fator" valor={kcal(calc.get(harris, fator))} unidade="kcal/dia" />
        </div>
      </section>

      <section className="panel" style={{ marginTop: 20 }}>
        <div className="panel-head">
          <h3>% de gordura por dobras cutâneas</h3>
          <select aria-label="Protocolo" value={protocolo} onChange={(event) => setProtocolo(Number(event.target.value))} style={{ width: 'auto' }}>
            <option value={3}>Jackson & Pollock · 3 dobras</option>
            <option value={7}>Jackson & Pollock · 7 dobras</option>
          </select>
        </div>
        {!sexo ? (
          <p className="notice" style={{ marginTop: 0 }}>Escolha o sexo da fórmula acima: as dobras do protocolo de 3 dobras mudam entre homens e mulheres.</p>
        ) : (
          <>
            <div className="form-grid">
              {camposDobras.map((campo) => (
                <CampoCalculo
                  key={`${protocolo}-${sexo}-${campo}`}
                  id={`calc-dobra-${campo}`}
                  rotulo={`${calc.DOBRAS[campo]} (mm)`}
                  valor={dobras[campo] ?? ''}
                  alterar={(valor) => setDobras((atual) => ({ ...atual, [campo]: valor }))}
                  passo="0.1"
                />
              ))}
            </div>
            <div className="cards-row" style={{ marginTop: 20, marginBottom: 0 }}>
              <ResultCard titulo="Soma das dobras" valor={somaDobras && numero(somaDobras)} unidade="mm" detalhe={densidade && `Densidade corporal: ${numero(densidade, 4)} g/cm³`} />
              <ResultCard titulo="% de gordura (Siri)" valor={gordura && numero(gordura)} unidade="%" detalhe={somaDobras && !idade ? 'Informe a idade' : null} />
              <ResultCard
                titulo="Massa magra"
                valor={composicao && numero(composicao.massaMagra)}
                unidade="kg"
                detalhe={composicao && `Massa gorda: ${numero(composicao.massaGorda)} kg`}
              />
            </div>
          </>
        )}
      </section>
    </>
  );
}

function CalculadorasTab({ cliente }) {
  const { carregando, erro, dados: avaliacoes } = useCarregar(() => listarAvaliacoes(cliente.id), [cliente.id]);
  if (carregando && !avaliacoes) return <Loading />;
  if (erro) return <ErrorMessage>{erro}</ErrorMessage>;
  const ultima = avaliacoes[0];
  const inicial = {
    idade: cliente.idade,
    sexo: SEXO_FORMULA[cliente.sexo],
    fator: cliente.atividade === 'Sim' ? '1.55' : '1.2',
    peso: ultima?.peso,
    altura: ultima?.altura,
    cintura: ultima?.circunferencia_cintura,
    quadril: ultima?.circunferencia_quadril,
  };
  const origem = ultima ? `Preenchido com a avaliação de ${formatarData(ultima.data)}` : 'Cliente sem avaliação: preencha peso e altura';
  return <Calculadoras key={ultima?.id ?? 'sem-avaliacao'} inicial={inicial} origem={origem} />;
}

export function ProfessionalCalculators({ current }) {
  return (
    <ProfessionalLayout current={current}>
      <div className="page-head">
        <div><h1>Calculadoras</h1><p className="date">Para calcular com os dados de um cliente já preenchidos, use a aba “Calculadoras” no perfil dele</p></div>
      </div>
      <Calculadoras />
    </ProfessionalLayout>
  );
}

/* ---------- aba de avaliação corporal ---------- */

/** Histórico de avaliações (mais recente primeiro). Usada também na tela "Minha evolução" do cliente. */
export function TabelaAvaliacoes({ avaliacoes }) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Data</th><th>Peso (kg)</th><th>Altura (cm)</th><th>IMC</th>
            <th>Cintura</th><th>Abdômen</th><th>Quadril</th><th>Braço</th><th>% gordura</th><th>Massa magra</th>
          </tr>
        </thead>
        <tbody>
          {avaliacoes.map((a) => (
            <tr key={a.id} title={a.observacoes || undefined}>
              <td>{formatarDataHora(a.data)}</td>
              <td>{numero(a.peso, 2)}</td>
              <td>{numero(a.altura, 2)}</td>
              <td><strong>{numero(a.imc)}</strong></td>
              <td>{numero(a.circunferencia_cintura)}</td>
              <td>{numero(a.circunferencia_abdominal)}</td>
              <td>{numero(a.circunferencia_quadril)}</td>
              <td>{numero(a.circunferencia_braco)}</td>
              <td>{numero(a.percentual_gordura)}</td>
              <td>{numero(a.massa_magra)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function AvaliacaoTab({ idCliente }) {
  const { carregando, erro, dados: historico, recarregar } = useCarregar(() => listarAvaliacoes(idCliente), [idCliente]);
  const [form, setForm] = useState(AVALIACAO_VAZIA);
  const [salvando, setSalvando] = useState(false);
  const [erroSalvar, setErroSalvar] = useState('');
  const [salvou, setSalvou] = useState(false);

  function alterar(campo, valor) {
    setSalvou(false);
    setForm((atual) => ({ ...atual, [campo]: valor }));
  }

  async function enviar(event) {
    event.preventDefault();
    setErroSalvar('');
    setSalvando(true);
    try {
      await salvarAvaliacao(idCliente, form);
      setForm(AVALIACAO_VAZIA);
      setSalvou(true);
      recarregar();
    } catch (requestError) {
      setErroSalvar(requestError.message);
    } finally {
      setSalvando(false);
    }
  }

  if (carregando && !historico) return <Loading />;
  if (erro) return <ErrorMessage>{erro}</ErrorMessage>;

  return (
    <>
      {historico.length > 0 && (
        <section className="panel" style={{ marginBottom: 20 }}>
          <div className="panel-head"><h3>Evolução corporal</h3><span className="date">{historico.length} {historico.length === 1 ? 'avaliação' : 'avaliações'}</span></div>
          <GraficoEvolucao avaliacoes={historico} />
        </section>
      )}
      <section className="panel">
        <div className="panel-head">
          <h3>Histórico de avaliações</h3>
          {historico.length > 0 && <span className="date">Última: {formatarDataHora(historico[0].data)}</span>}
        </div>
        {historico.length === 0
          ? <EmptyState title="Nenhuma avaliação registrada">Registre a primeira avaliação no formulário abaixo.</EmptyState>
          : <TabelaAvaliacoes avaliacoes={historico} />}
      </section>
      <section className="panel" style={{ marginTop: 20 }}>
        <div className="panel-head"><h3>Nova avaliação</h3></div>
        <form onSubmit={enviar}>
          <CamposNumericos campos={CAMPOS_PESO_ALTURA} valores={form} alterar={alterar} prefixo="avaliacao" />
          <ImcPrevia peso={form.peso} altura={form.altura} />
          <h4 style={{ margin: '24px 0 14px' }}>Medidas corporais (opcional)</h4>
          <CamposNumericos campos={CAMPOS_MEDIDAS} valores={form} alterar={alterar} prefixo="avaliacao" />
          <div className="field" style={{ marginTop: 18 }}>
            <label htmlFor="avaliacao-observacoes">Observações</label>
            <textarea id="avaliacao-observacoes" rows={2} maxLength={2000} value={form.observacoes} onChange={(event) => alterar('observacoes', event.target.value)} />
          </div>
          <ErrorMessage>{erroSalvar}</ErrorMessage>
          {salvou && <p className="form-message success" role="status">Avaliação salva.</p>}
          <div className="form-actions">
            <button className="btn btn-primary btn-inline" type="submit" disabled={salvando}>{salvando ? 'Salvando…' : 'Salvar avaliação'}</button>
          </div>
        </form>
      </section>
    </>
  );
}

function AnamneseTab({ idCliente }) {
  const { carregando, erro, dados: historico, recarregar } = useCarregar(() => listarAnamneses(idCliente), [idCliente]);
  const [form, setForm] = useState(FORMULARIO_VAZIO);
  const [salvando, setSalvando] = useState(false);
  const [erroSalvar, setErroSalvar] = useState('');
  const [salvou, setSalvou] = useState(false);

  // Pré-preenche com a anamnese mais recente; cada salvamento cria um novo registro (histórico).
  useEffect(() => {
    if (!historico) return;
    const ultima = historico[0];
    setForm(ultima ? Object.fromEntries(CAMPOS_ANAMNESE.map(([campo]) => [campo, ultima[campo] ?? ''])) : FORMULARIO_VAZIO);
  }, [historico]);

  function alterar(campo, valor) {
    setSalvou(false);
    setForm((atual) => ({ ...atual, [campo]: valor }));
  }

  async function enviar(event) {
    event.preventDefault();
    setErroSalvar('');
    setSalvou(false);
    setSalvando(true);
    try {
      await salvarAnamnese(idCliente, form);
      setSalvou(true);
      recarregar();
    } catch (requestError) {
      setErroSalvar(requestError.message);
    } finally {
      setSalvando(false);
    }
  }

  if (carregando && !historico) return <Loading />;
  if (erro) return <ErrorMessage>{erro}</ErrorMessage>;

  return (
    <>
      <section className="panel">
        <div className="panel-head">
          <h3>{historico.length ? 'Atualizar anamnese' : 'Primeira anamnese'}</h3>
          {historico.length > 0 && <span className="date">Última: {formatarDataHora(historico[0].data)}</span>}
        </div>
        <form onSubmit={enviar}>
          <div className="form-grid">
            {CAMPOS_ANAMNESE.map(([campo, rotulo, larga]) => (
              <div key={campo} className={`field${larga ? ' full' : ''}`}>
                <label htmlFor={`anamnese-${campo}`}>{rotulo}</label>
                <textarea id={`anamnese-${campo}`} rows={3} maxLength={5000} value={form[campo]} onChange={(event) => alterar(campo, event.target.value)} />
              </div>
            ))}
          </div>
          <ErrorMessage>{erroSalvar}</ErrorMessage>
          {salvou && <p className="form-message success" role="status">Anamnese salva.</p>}
          <div className="form-actions">
            <button className="btn btn-primary btn-inline" type="submit" disabled={salvando}>
              {salvando ? 'Salvando…' : historico.length ? 'Salvar nova versão' : 'Salvar anamnese'}
            </button>
          </div>
        </form>
      </section>
      {historico.length > 1 && (
        <section className="panel" style={{ marginTop: 20 }}>
          <div className="panel-head"><h3>Versões anteriores</h3></div>
          {historico.slice(1).map((registro) => (
            <details className="history-item" key={registro.id}>
              <summary>{formatarDataHora(registro.data)}</summary>
              <div className="kv-grid" style={{ marginTop: 14 }}>
                {CAMPOS_ANAMNESE.filter(([campo]) => registro[campo]).map(([campo, rotulo]) => (
                  <div className="kv" key={campo}><div className="k">{rotulo}</div><div className="v">{registro[campo]}</div></div>
                ))}
              </div>
            </details>
          ))}
        </section>
      )}
    </>
  );
}

const ABAS = ['Anamnese', 'Avaliação corporal', 'Calculadoras', 'Plano alimentar', 'Refeições'];
// ?aba= no endereço abre direto uma aba (ex.: vindo da página de planos).
const ABA_POR_ENDERECO = { plano: 'Plano alimentar', refeicoes: 'Refeições', avaliacao: 'Avaliação corporal' };

export function ProfessionalClientProfile({ id, current }) {
  const { carregando, erro, status, dados: cliente } = useCarregar(() => obterCliente(id), [id]);
  const fotos = useFotosClientes(cliente ? [cliente.id] : []);
  const [aba, setAba] = useState(() => ABA_POR_ENDERECO[new URLSearchParams(window.location.search).get('aba')] || 'Anamnese');
  const [recemCadastrado] = useState(() => new URLSearchParams(window.location.search).has('novo'));
  const [recemVinculado] = useState(() => new URLSearchParams(window.location.search).has('vinculado'));

  const voltar = <Link className="back-link" to="/profissional/clientes">← Voltar aos clientes</Link>;

  if (carregando && !cliente) {
    return <ProfessionalLayout current={current}>{voltar}<Loading /></ProfessionalLayout>;
  }
  if (status === 404) {
    return (
      <ProfessionalLayout current={current}>
        {voltar}
        <section className="panel">
          <EmptyState title="Cliente não encontrado">Este cliente não existe ou não está vinculado a você.</EmptyState>
        </section>
      </ProfessionalLayout>
    );
  }
  if (erro) return <ProfessionalLayout current={current}>{voltar}<ErrorMessage>{erro}</ErrorMessage></ProfessionalLayout>;

  return (
    <ProfessionalLayout current={current}>
      {voltar}
      <div className="profile-head">
        <ClienteAvatar nome={cliente.nome} foto={fotos[cliente.id]} />
        <div>
          <h1>{cliente.nome}</h1>
          <p className="profile-meta">
            Código {cliente.codigo} · {cliente.idade} anos · {cliente.sexo} · Atividade física: {cliente.atividade} · {mostrarTelefone(cliente.telefone)}
            {' · '}{cliente.ultima_avaliacao ? `Última avaliação: ${formatarData(cliente.ultima_avaliacao)}` : 'Sem avaliação'}
          </p>
        </div>
      </div>
      {recemCadastrado && (
        <p className="form-message success" role="status">
          Cliente cadastrado. Para acessar a conta, ele usa “Esqueci minha senha” na tela de login com o e-mail {cliente.email}.
        </p>
      )}
      {recemVinculado && <p className="form-message success" role="status">Cliente vinculado à sua base com a autorização dele.</p>}
      <MetaAguaEditor idCliente={cliente.id} />
      <div className="tabs" role="tablist" aria-label="Informações do cliente">
        {ABAS.map((nome) => (
          <button key={nome} className={`tab${aba === nome ? ' active' : ''}`} type="button" role="tab" aria-selected={aba === nome} onClick={() => setAba(nome)}>{nome}</button>
        ))}
      </div>
      {aba === 'Anamnese' && <AnamneseTab idCliente={cliente.id} />}
      {aba === 'Avaliação corporal' && <AvaliacaoTab idCliente={cliente.id} />}
      {aba === 'Calculadoras' && <CalculadorasTab cliente={cliente} />}
      {aba === 'Plano alimentar' && <PlanoTab cliente={cliente} />}
      {aba === 'Refeições' && (
        <DiarioView
          carregar={(data) => obterDiarioDoCliente(cliente.id, data)}
          carregarFoto={(idRefeicao) => obterFotoRefeicaoDoCliente(cliente.id, idRefeicao)}
          vazio="As refeições que o cliente registrar na conta dele aparecem aqui, com o planejado no plano ativo."
        />
      )}
    </ProfessionalLayout>
  );
}
