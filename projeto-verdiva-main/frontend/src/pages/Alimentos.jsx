import { useEffect, useRef, useState } from 'react';
import {
  buscarAlimentos,
  cadastrarAlimento,
  cadastrarMedidaCaseira,
  listarCategoriasAlimentos,
  listarNutrientesCadastro,
  obterAlimento,
} from '../api.js';
import { formatar } from '../alimentos.jsx';
import { EmptyState, ErrorMessage, Loading } from '../components.jsx';
import { useAtraso, useCarregar } from '../hooks.js';
import { ProfessionalLayout } from './Professional.jsx';

/** Leva a tela até o painel recém-aberto (ele aparece acima da lista, mas a página pode estar rolada). */
function useRolarAte() {
  const ref = useRef(null);
  useEffect(() => { ref.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }); }, []);
  return ref;
}

const ORDEM_CATEGORIAS = ['Energia', 'Macronutrientes', 'Minerais', 'Vitaminas', 'Ácidos graxos', 'Aminoácidos', 'Outros'];

function AlimentoDetalhe({ id, onFechar }) {
  const { carregando, erro, dados: alimento, recarregar } = useCarregar(() => obterAlimento(id), [id]);
  const painel = useRolarAte();
  const [porcao, setPorcao] = useState('100');
  const [medida, setMedida] = useState({ descricao: '', quantidade_g: '' });
  const [erroMedida, setErroMedida] = useState('');
  const [salvando, setSalvando] = useState(false);

  async function salvarMedida(event) {
    event.preventDefault();
    setErroMedida('');
    setSalvando(true);
    try {
      await cadastrarMedidaCaseira(id, medida);
      setMedida({ descricao: '', quantidade_g: '' });
      recarregar();
    } catch (requestError) {
      setErroMedida(requestError.message);
    } finally {
      setSalvando(false);
    }
  }

  if (carregando && !alimento) return <section className="panel" ref={painel}><Loading /></section>;
  if (erro) return <section className="panel" ref={painel}><ErrorMessage>{erro}</ErrorMessage></section>;

  const fator = Number(String(porcao).replace(',', '.')) / 100 || 0;
  const grupos = ORDEM_CATEGORIAS
    .map((categoria) => [categoria, alimento.nutrientes.filter((n) => (n.categoria || 'Outros') === categoria)])
    .filter(([, lista]) => lista.length);

  return (
    <section className="panel food-panel" ref={painel}>
      <div className="panel-head" style={{ alignItems: 'flex-start' }}>
        <div>
          <h3>{alimento.nome}{alimento.proprio && <span className="chip chip-pending" style={{ marginLeft: 8, verticalAlign: 'middle' }}>próprio</span>}</h3>
          <p className="date" style={{ marginTop: 4 }}>
            {alimento.categoria}{alimento.estado_preparo && ` · ${alimento.estado_preparo}`}
            {' · '}
            {alimento.fonte_detalhe
              ? <>Fonte: {alimento.fonte_detalhe.nome} {alimento.fonte_detalhe.versao}, nº {alimento.codigo_fonte}</>
              : <>Cadastro próprio{alimento.cadastrado_por && ` de ${alimento.cadastrado_por}`}{alimento.referencia && ` · Referência: ${alimento.referencia}`}</>}
          </p>
        </div>
        <button className="link-action" type="button" onClick={onFechar}>Fechar</button>
      </div>

      {alimento.modo_preparo && (
        <div className="food-preparo">
          <h4>Modo de preparo</h4>
          <p>{alimento.modo_preparo}</p>
        </div>
      )}

      <h4 style={{ margin: '4px 0 10px' }}>Tabela nutricional</h4>
      <div className="field" style={{ maxWidth: 220 }}>
        <label htmlFor="porcao">Valores para (g)</label>
        <input id="porcao" type="number" min="0" step="1" inputMode="decimal" value={porcao} onChange={(event) => setPorcao(event.target.value)} />
      </div>
      <div className="kv-grid" style={{ marginTop: 18 }}>
        {grupos.map(([categoria, lista]) => (
          <div key={categoria}>
            <h4 style={{ marginBottom: 8 }}>{categoria}</h4>
            <table className="nutri-table" style={{ width: '100%' }}>
              <tbody>
                {lista.map((n) => (
                  <tr key={n.nome}>
                    <td>{n.nome}</td>
                    <td style={{ textAlign: 'right', fontVariantNumeric: 'tabular-nums' }}>
                      {n.quantidade == null ? '—' : `${formatar(n.quantidade * fator, 2)} ${n.unidade}`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </div>
      <p className="notice">
        {alimento.proprio
          ? 'Valores por 100 g informados no cadastro deste alimento próprio. Nutrientes não informados não aparecem.'
          : '“—” = não analisado na fonte. Valores da TACO são por 100 g da parte comestível.'}
      </p>

      <h4 style={{ margin: '26px 0 10px' }}>Medidas caseiras</h4>
      {alimento.medidas.length === 0
        ? <p style={{ color: 'var(--text-muted)', fontSize: 13.5 }}>Nenhuma medida cadastrada. Cadastre abaixo para usar no plano alimentar e no registro de refeições.</p>
        : (
          <ul style={{ paddingLeft: 18, fontSize: 14, lineHeight: 1.8 }}>
            {alimento.medidas.map((m) => (
              <li key={m.id}>{m.descricao} = <strong>{formatar(m.quantidade_g)} g</strong> · {formatar((alimento.por_100g.calorias ?? 0) * m.quantidade_g / 100, 0)} kcal</li>
            ))}
          </ul>
        )}
      <form className="form-grid" onSubmit={salvarMedida} style={{ marginTop: 12 }}>
        <div className="field"><label htmlFor="medida-descricao">Medida</label><input id="medida-descricao" maxLength="100" placeholder="1 colher de sopa cheia" value={medida.descricao} onChange={(event) => setMedida({ ...medida, descricao: event.target.value })} required /></div>
        <div className="field"><label htmlFor="medida-gramas">Equivale a (g)</label><input id="medida-gramas" type="number" min="0" step="0.1" inputMode="decimal" value={medida.quantidade_g} onChange={(event) => setMedida({ ...medida, quantidade_g: event.target.value })} required /></div>
        <div className="field full">
          <ErrorMessage>{erroMedida}</ErrorMessage>
          <button className="btn btn-outline btn-inline" type="submit" disabled={salvando}>{salvando ? 'Salvando…' : 'Adicionar medida'}</button>
        </div>
      </form>
    </section>
  );
}

function NovoAlimento({ categorias, onSalvo, onCancelar }) {
  const { carregando, erro, dados: nutrientes } = useCarregar(listarNutrientesCadastro);
  const [valores, setValores] = useState({});
  const [erroSalvar, setErroSalvar] = useState('');
  const [salvando, setSalvando] = useState(false);
  const painel = useRolarAte();

  async function enviar(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setErroSalvar('');
    setSalvando(true);
    try {
      const alimento = await cadastrarAlimento({
        nome: form.get('nome'),
        categoria: form.get('categoria'),
        estado_preparo: form.get('estado_preparo') || null,
        referencia: form.get('referencia') || null,
        modo_preparo: form.get('modo_preparo') || null,
        nutrientes: Object.fromEntries(Object.entries(valores).filter(([, v]) => v !== '')),
      });
      onSalvo(alimento);
    } catch (requestError) {
      setErroSalvar(requestError.message);
      setSalvando(false);
    }
  }

  return (
    <section className="panel food-panel" ref={painel}>
      <div className="panel-head"><h3>Cadastrar alimento próprio</h3><button className="link-action" type="button" onClick={onCancelar}>Cancelar</button></div>
      <p style={{ fontSize: 13.5, color: 'var(--text-muted)', marginBottom: 16 }}>
        Para receitas, produtos industrializados ou alimentos de outra tabela. <strong>Só você</strong> vê e usa este alimento
        (seus clientes o veem no plano alimentar); outros nutricionistas não têm acesso. Informe os valores por <strong>100 g</strong>.
      </p>
      <form onSubmit={enviar}>
        <div className="form-grid">
          <div className="field full"><label htmlFor="novo-alimento-nome">Nome</label><input id="novo-alimento-nome" name="nome" maxLength="150" required /></div>
          <div className="field">
            <label htmlFor="novo-alimento-categoria">Categoria</label>
            <input id="novo-alimento-categoria" name="categoria" maxLength="50" list="categorias-alimentos" placeholder="Ex.: Receitas" required />
            <datalist id="categorias-alimentos">{categorias.map((c) => <option key={c} value={c} />)}</datalist>
          </div>
          <div className="field"><label htmlFor="novo-alimento-preparo">Preparo (opcional)</label><input id="novo-alimento-preparo" name="estado_preparo" maxLength="100" placeholder="cozido, assado…" /></div>
          <div className="field full"><label htmlFor="novo-alimento-ref">Referência (opcional)</label><input id="novo-alimento-ref" name="referencia" maxLength="255" placeholder="Ex.: rótulo do produto, receita própria, TBCA 7.3 código…" /></div>
          <div className="field full">
            <label htmlFor="novo-alimento-modo">Modo de preparo (opcional)</label>
            <textarea id="novo-alimento-modo" name="modo_preparo" rows={4} maxLength={5000} placeholder="Ex.: amasse as bananas, misture os ovos e a aveia e asse por 25 min a 180 °C." />
          </div>
        </div>
        <h4 style={{ margin: '22px 0 12px' }}>Composição por 100 g</h4>
        {carregando && <Loading />}
        <ErrorMessage>{erro}</ErrorMessage>
        {nutrientes && (
          <div className="form-grid">
            {nutrientes.map((n) => (
              <div className="field" key={n.nome}>
                <label htmlFor={`novo-n-${n.nome}`}>{n.nome} ({n.unidade}){n.nome === 'Energia' && ' *'}</label>
                <input id={`novo-n-${n.nome}`} type="number" min="0" step="0.01" inputMode="decimal" value={valores[n.nome] ?? ''} onChange={(event) => setValores({ ...valores, [n.nome]: event.target.value })} required={n.nome === 'Energia'} />
              </div>
            ))}
          </div>
        )}
        <ErrorMessage>{erroSalvar}</ErrorMessage>
        <div className="form-actions"><button className="btn btn-primary btn-inline" type="submit" disabled={salvando}>{salvando ? 'Salvando…' : 'Cadastrar alimento'}</button></div>
      </form>
    </section>
  );
}

export function ProfessionalFoods({ current }) {
  const [texto, setTexto] = useState('');
  const busca = useAtraso(texto.trim(), 300);
  const [categoria, setCategoria] = useState('');
  const [pagina, setPagina] = useState(1);
  const [selecionado, setSelecionado] = useState(null);
  const [cadastrando, setCadastrando] = useState(false);
  const { dados: categorias } = useCarregar(listarCategoriasAlimentos);
  const { carregando, erro, dados } = useCarregar(() => buscarAlimentos({ q: busca, categoria, pagina }), [busca, categoria, pagina]);

  useEffect(() => { setPagina(1); }, [busca, categoria]);

  const totalPaginas = dados ? Math.max(1, Math.ceil(dados.total / dados.por_pagina)) : 1;

  return (
    <ProfessionalLayout current={current}>
      <div className="page-head">
        <div>
          <h1>Alimentos</h1>
          <p className="date">TACO (NEPA/UNICAMP, 4ª ed., 2011) e seus alimentos próprios · valores por 100 g</p>
        </div>
        <button className="btn btn-primary btn-inline" type="button" onClick={() => { setCadastrando(true); setSelecionado(null); }}>+ Alimento próprio</button>
      </div>
      {cadastrando && (
        <NovoAlimento
          categorias={categorias || []}
          onCancelar={() => setCadastrando(false)}
          onSalvo={(alimento) => { setCadastrando(false); setSelecionado(alimento.id); setTexto(alimento.nome); }}
        />
      )}
      {selecionado && <AlimentoDetalhe key={selecionado} id={selecionado} onFechar={() => setSelecionado(null)} />}
      <section className="panel">
        <div className="panel-head" style={{ gap: 12, flexWrap: 'wrap' }}>
          <input className="search" type="search" placeholder="Buscar (ex.: feijão carioca cozido)" aria-label="Buscar alimento" value={texto} onChange={(event) => setTexto(event.target.value)} style={{ flex: '1 1 240px' }} />
          <select aria-label="Categoria" value={categoria} onChange={(event) => setCategoria(event.target.value)} style={{ width: 'auto' }}>
            <option value="">Todas as categorias</option>
            {(categorias || []).map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        <ErrorMessage>{erro}</ErrorMessage>
        {carregando && !dados && <Loading />}
        {dados && dados.alimentos.length === 0 && <EmptyState title="Nenhum alimento encontrado">Tente outra palavra ou limpe o filtro de categoria.</EmptyState>}
        {dados && dados.alimentos.length > 0 && (
          <>
            <div className="table-scroll">
              <table>
                <thead><tr><th>Alimento</th><th>Categoria</th><th>kcal</th><th>Proteína</th><th>Carboidrato</th><th>Lipídeos</th><th>Fonte</th></tr></thead>
                <tbody>
                  {dados.alimentos.map((a) => (
                    <tr key={a.id}>
                      <td><button className="name-link text-button" style={{ textDecoration: 'none', textAlign: 'left' }} type="button" onClick={() => { setSelecionado(a.id); setCadastrando(false); }}>{a.nome}</button></td>
                      <td>{a.categoria}</td>
                      <td>{formatar(a.por_100g.calorias, 0)}</td>
                      <td>{formatar(a.por_100g.proteinas_g)} g</td>
                      <td>{formatar(a.por_100g.carboidratos_g)} g</td>
                      <td>{formatar(a.por_100g.gorduras_g)} g</td>
                      <td>{a.proprio ? <span className="chip chip-pending">próprio</span> : `${a.fonte} ${a.codigo_fonte}`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="panel-head" style={{ marginTop: 14, marginBottom: 0 }}>
              <span className="date">{dados.total} alimento(s) · página {dados.pagina} de {totalPaginas}</span>
              <div style={{ display: 'flex', gap: 8 }}>
                <button className="btn btn-outline btn-inline" type="button" disabled={pagina <= 1} onClick={() => setPagina(pagina - 1)}>Anterior</button>
                <button className="btn btn-outline btn-inline" type="button" disabled={pagina >= totalPaginas} onClick={() => setPagina(pagina + 1)}>Próxima</button>
              </div>
            </div>
          </>
        )}
      </section>
    </ProfessionalLayout>
  );
}
