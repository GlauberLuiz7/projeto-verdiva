import { useEffect, useState } from 'react';
import { criarPlano, editarPlano, listarMeusPlanos, listarPlanosDoCliente, mudarStatusPlano, obterPlano } from '../api.js';
import {
  calcularItem,
  formatar,
  itemDeAlimento,
  itemDeRegistro,
  itemParaApi,
  LinhaItem,
  MacroResumo,
  SeletorAlimento,
  somar,
} from '../alimentos.jsx';
import { EmptyState, ErrorMessage, formatarData, formatarDataHora, Loading } from '../components.jsx';
import { Link } from '../context.jsx';
import { useCarregar } from '../hooks.js';
import { ProfessionalLayout } from './Professional.jsx';

const STATUS = {
  RASCUNHO: ['Rascunho', 'chip-pending'],
  ATIVO: ['Ativo', 'chip-active'],
  CONCLUIDO: ['Concluído', 'chip-inactive'],
  CANCELADO: ['Cancelado', 'chip-inactive'],
};
const ALTERACOES = { CRIACAO: 'Criado', EDICAO: 'Editado', ATIVACAO: 'Ativado', CONCLUSAO: 'Concluído', CANCELAMENTO: 'Cancelado' };
const REFEICOES_PADRAO = [['Café da manhã', '07:00'], ['Almoço', '12:00'], ['Lanche da tarde', '16:00'], ['Jantar', '19:30']];
// Metas do dia: [chave da API, rótulo, unidade, kcal por grama (para a % das calorias)].
const METAS = [
  ['calorias', 'Calorias', 'kcal', null],
  ['proteinas_g', 'Proteínas', 'g', 4],
  ['carboidratos_g', 'Carboidratos', 'g', 4],
  ['gorduras_g', 'Gorduras', 'g', 9],
  ['fibras_g', 'Fibras', 'g', null],
];
export const NOMES_REFEICOES = ['Café da manhã', 'Lanche da manhã', 'Almoço', 'Lanche da tarde', 'Jantar', 'Ceia'];

export function StatusPlano({ status }) {
  const [rotulo, classe] = STATUS[status] || [status, 'chip-inactive'];
  return <span className={`chip ${classe}`}>{rotulo}</span>;
}

function hoje() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function quantidadeTexto(item) {
  if (item.unidade_medida === 'medida' && item.medida) return `${formatar(item.quantidade, 2)} × ${item.medida}`;
  return `${formatar(item.quantidade)} g`;
}

function numeroMeta(texto) {
  if (texto === '' || texto == null) return null;
  const n = Number(String(texto).replace(',', '.'));
  return Number.isFinite(n) && n > 0 ? n : null;
}

/** Planejado × meta de cada nutriente com meta: barra, valores e quanto falta ou passou. */
function ComparativoMetas({ metas, total }) {
  const linhas = METAS.filter(([chave]) => metas?.[chave] != null);
  if (!linhas.length) return null;
  return (
    <div className="metas-comparativo">
      {linhas.map(([chave, rotulo, unidade]) => {
        const meta = Number(metas[chave]);
        const feito = total[chave] ?? 0;
        const proporcao = meta ? feito / meta : 0;
        const situacao = proporcao > 1.1 ? 'acima' : proporcao >= 0.9 ? 'ok' : 'abaixo';
        const diferenca = Math.abs(meta - feito);
        const casas = unidade === 'kcal' ? 0 : 1;
        return (
          <div className={`meta-linha meta-${situacao}`} key={chave}>
            <div className="meta-linha-topo">
              <span className="meta-rotulo">{rotulo}</span>
              <span className="meta-valores">{formatar(feito, casas)} / {formatar(meta, casas)} {unidade}</span>
            </div>
            <div className="meta-barra" aria-hidden="true"><span style={{ width: `${Math.min(100, proporcao * 100)}%` }} /></div>
            <span className="meta-situacao">
              {situacao === 'ok' ? 'Dentro da meta (±10%)' : situacao === 'acima' ? `${formatar(diferenca, casas)} ${unidade} acima` : `Faltam ${formatar(diferenca, casas)} ${unidade}`}
            </span>
          </div>
        );
      })}
    </div>
  );
}

/** Plano somente leitura (profissional e cliente). */
export function PlanoVisualizacao({ plano }) {
  return (
    <>
      <section className="panel">
        <div className="panel-head" style={{ alignItems: 'flex-start' }}>
          <div>
            <h3>{plano.nome_plano} <StatusPlano status={plano.status} /></h3>
            <p className="date" style={{ marginTop: 4 }}>
              Desde {formatarData(plano.data_inicio)}{plano.data_fim && ` até ${formatarData(plano.data_fim)}`}
              {plano.profissional && ` · por ${plano.profissional}`}
            </p>
          </div>
        </div>
        <div className="cards-row" style={{ marginBottom: 0 }}>
          <div className="stat-card"><div className="n">{formatar(plano.total_dia.calorias, 0)}</div><div className="l">kcal no dia</div></div>
          <div className="stat-card"><div className="n">{formatar(plano.total_dia.proteinas_g, 0)} g</div><div className="l">Proteínas</div></div>
          <div className="stat-card"><div className="n">{formatar(plano.total_dia.carboidratos_g, 0)} g · {formatar(plano.total_dia.gorduras_g, 0)} g</div><div className="l">Carboidratos · Gorduras</div></div>
        </div>
        {plano.metas && (
          <div style={{ marginTop: 20 }}>
            <h4 className="metas-titulo">Metas do dia × planejado</h4>
            <ComparativoMetas metas={plano.metas} total={plano.total_dia} />
          </div>
        )}
        {(plano.objetivo || plano.orientacoes) && (
          <div className="kv-grid" style={{ marginTop: 20 }}>
            {plano.objetivo && <div className="kv"><div className="k">Objetivo</div><div className="v" style={{ whiteSpace: 'pre-line' }}>{plano.objetivo}</div></div>}
            {plano.orientacoes && <div className="kv"><div className="k">Orientações nutricionais</div><div className="v" style={{ whiteSpace: 'pre-line' }}>{plano.orientacoes}</div></div>}
          </div>
        )}
      </section>
      {plano.refeicoes.map((refeicao) => (
        <section className="panel" style={{ marginTop: 16 }} key={refeicao.nome}>
          <div className="panel-head">
            <h3>{refeicao.horario && <span style={{ color: 'var(--text-muted)', marginRight: 8 }}>{refeicao.horario}</span>}{refeicao.nome}</h3>
            <span className="date"><MacroResumo valores={refeicao.total} /></span>
          </div>
          <div className="table-scroll">
            <table>
              <thead><tr><th>Alimento</th><th>Quantidade</th><th>Peso</th><th>Nutrientes</th></tr></thead>
              <tbody>
                {refeicao.itens.map((item, indice) => (
                  <tr key={`${item.id_alimento}-${indice}`}>
                    <td>
                      {item.alimento}
                      {item.orientacao && <div style={{ color: 'var(--text-muted)', fontSize: 12.5, marginTop: 3 }}>{item.orientacao}</div>}
                    </td>
                    <td>{quantidadeTexto(item)}</td>
                    <td>{item.gramas != null ? `${formatar(item.gramas)} g` : '—'}</td>
                    <td><MacroResumo valores={item.nutrientes} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ))}
    </>
  );
}

/* ---------- editor (criar e editar) ---------- */

let contador = 0;
const novaRefeicao = (nome = '', horario = '') => ({ chave: `r${(contador += 1)}`, nome, horario, itens: [] });

async function refeicoesDoPlano(plano) {
  return Promise.all(plano.refeicoes.map(async (r) => ({
    ...novaRefeicao(r.nome, r.horario || ''),
    itens: await Promise.all(r.itens.map((item) => itemDeRegistro(item, { orientacao: item.orientacao ?? '' }))),
  })));
}

function PlanoEditor({ idCliente, plano, onSalvo, onCancelar }) {
  const [cabecalho, setCabecalho] = useState({
    nome_plano: plano?.nome_plano ?? '',
    data_inicio: plano?.data_inicio ?? hoje(),
    data_fim: plano?.data_fim ?? '',
    objetivo: plano?.objetivo ?? '',
    orientacoes: plano?.orientacoes ?? '',
  });
  const [metas, setMetas] = useState(() => Object.fromEntries(METAS.map(([chave]) => [chave, plano?.metas?.[chave] != null ? String(plano.metas[chave]).replace('.', ',') : ''])));
  const [refeicoes, setRefeicoes] = useState(plano ? null : REFEICOES_PADRAO.map(([n, h]) => novaRefeicao(n, h)));
  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    if (!plano) return undefined;
    let ativo = true;
    refeicoesDoPlano(plano).then((lista) => { if (ativo) setRefeicoes(lista); });
    return () => { ativo = false; };
  }, [plano]);

  const alterarRefeicao = (chave, campos) => setRefeicoes((lista) => lista.map((r) => (r.chave === chave ? { ...r, ...campos } : r)));
  const alterarItem = (chaveRefeicao, item) => setRefeicoes((lista) => lista.map((r) => (
    r.chave === chaveRefeicao ? { ...r, itens: r.itens.map((i) => (i.chave === item.chave ? item : i)) } : r)));
  const removerItem = (chaveRefeicao, chaveItem) => setRefeicoes((lista) => lista.map((r) => (
    r.chave === chaveRefeicao ? { ...r, itens: r.itens.filter((i) => i.chave !== chaveItem) } : r)));
  async function adicionarItem(chaveRefeicao, alimento) {
    const item = await itemDeAlimento(alimento, { orientacao: '' });
    setRefeicoes((lista) => lista.map((r) => (r.chave === chaveRefeicao ? { ...r, itens: [...r.itens, item] } : r)));
  }

  async function salvar(ativar) {
    setErro('');
    const preenchidas = refeicoes.filter((r) => r.itens.length);
    if (!cabecalho.nome_plano.trim()) return setErro('Dê um nome ao plano.');
    if (!preenchidas.length) return setErro('Adicione ao menos um alimento em alguma refeição.');
    if (preenchidas.some((r) => !r.nome.trim())) return setErro('Toda refeição com alimentos precisa de um nome.');
    if (preenchidas.some((r) => r.itens.some((i) => calcularItem(i).gramas == null))) return setErro('Informe a quantidade de todos os alimentos.');
    const invalida = METAS.find(([chave]) => metas[chave].trim() && numeroMeta(metas[chave]) == null);
    if (invalida) return setErro(`Meta inválida: ${invalida[1]}. Use um número maior que 0 ou deixe em branco.`);
    const metasApi = Object.fromEntries(METAS.map(([chave]) => [chave, numeroMeta(metas[chave])]));
    const dados = {
      ...cabecalho,
      metas: Object.values(metasApi).some((v) => v != null) ? metasApi : null,
      data_fim: cabecalho.data_fim || null,
      itens: preenchidas.flatMap((r) => r.itens.map((i) => itemParaApi(i, {
        nome_refeicao: r.nome.trim(), horario: r.horario || null, orientacao: i.orientacao || null,
      }))),
    };
    setSalvando(true);
    try {
      let salvo;
      if (plano) {
        salvo = await editarPlano(plano.id, dados);
        if (ativar && salvo.status !== 'ATIVO') salvo = await mudarStatusPlano(plano.id, 'ATIVO');
      } else {
        salvo = await criarPlano(idCliente, { ...dados, ativar });
      }
      onSalvo(salvo);
    } catch (requestError) {
      setErro(requestError.message);
      setSalvando(false);
    }
    return undefined;
  }

  if (!refeicoes) return <section className="panel"><Loading>Carregando o plano…</Loading></section>;
  const totalDia = somar(refeicoes.flatMap((r) => r.itens.map((i) => calcularItem(i).nutrientes)));
  const metasNumero = Object.fromEntries(METAS.map(([chave]) => [chave, numeroMeta(metas[chave])]));

  return (
    <form onSubmit={(event) => { event.preventDefault(); salvar(false); }}>
      <section className="panel">
        <div className="panel-head"><h3>{plano ? 'Editar plano alimentar' : 'Novo plano alimentar'}</h3><button className="link-action" type="button" onClick={onCancelar}>Cancelar</button></div>
        <div className="form-grid">
          <div className="field full"><label htmlFor="plano-nome">Nome do plano</label><input id="plano-nome" maxLength="100" placeholder="Ex.: Reeducação alimentar – fase 1" value={cabecalho.nome_plano} onChange={(event) => setCabecalho({ ...cabecalho, nome_plano: event.target.value })} required /></div>
          <div className="field"><label htmlFor="plano-inicio">Início</label><input id="plano-inicio" type="date" value={cabecalho.data_inicio} onChange={(event) => setCabecalho({ ...cabecalho, data_inicio: event.target.value })} required /></div>
          <div className="field"><label htmlFor="plano-fim">Fim (opcional)</label><input id="plano-fim" type="date" value={cabecalho.data_fim} onChange={(event) => setCabecalho({ ...cabecalho, data_fim: event.target.value })} /></div>
          <div className="field"><label htmlFor="plano-objetivo">Objetivo (opcional)</label><textarea id="plano-objetivo" rows={3} maxLength="5000" value={cabecalho.objetivo} onChange={(event) => setCabecalho({ ...cabecalho, objetivo: event.target.value })} /></div>
          <div className="field"><label htmlFor="plano-orientacoes">Orientações nutricionais (opcional)</label><textarea id="plano-orientacoes" rows={3} maxLength="5000" placeholder="Ex.: beber 2 L de água por dia" value={cabecalho.orientacoes} onChange={(event) => setCabecalho({ ...cabecalho, orientacoes: event.target.value })} /></div>
        </div>
      </section>

      <section className="panel" style={{ marginTop: 16 }}>
        <div className="panel-head"><h3>Metas do dia <span className="date">(opcional)</span></h3></div>
        <p className="notice" style={{ marginTop: 0 }}>Defina as metas antes de montar as refeições: o total do plano é comparado com elas enquanto você adiciona os alimentos.</p>
        <div className="metas-campos">
          {METAS.map(([chave, rotulo, unidade, kcalPorGrama]) => {
            const valor = metasNumero[chave];
            const percentual = kcalPorGrama && valor && metasNumero.calorias ? Math.round((valor * kcalPorGrama * 100) / metasNumero.calorias) : null;
            return (
              <div className="field" key={chave}>
                <label htmlFor={`meta-${chave}`}>{rotulo} ({unidade})</label>
                <input id={`meta-${chave}`} inputMode="decimal" maxLength="7" placeholder={chave === 'calorias' ? 'Ex.: 1800' : ''} value={metas[chave]}
                  onChange={(event) => setMetas({ ...metas, [chave]: event.target.value.replace(/[^\d.,]/g, '') })} />
                {percentual != null && <span className="meta-percentual">{percentual}% das calorias</span>}
              </div>
            );
          })}
        </div>
      </section>

      <section className="panel" style={{ marginTop: 16 }}>
        <div className="panel-head"><h3>Refeições</h3><span className="date">Total do dia: <MacroResumo valores={totalDia} fibras /></span></div>
        <datalist id="nomes-refeicoes">{NOMES_REFEICOES.map((n) => <option key={n} value={n} />)}</datalist>
        {refeicoes.map((refeicao) => {
          const total = somar(refeicao.itens.map((i) => calcularItem(i).nutrientes));
          return (
            <div className="meal-block" key={refeicao.chave}>
              <div className="meal-block-head">
                <div className="field" style={{ flex: '1 1 220px' }}><label htmlFor={`ref-nome-${refeicao.chave}`}>Refeição</label><input id={`ref-nome-${refeicao.chave}`} list="nomes-refeicoes" maxLength="50" value={refeicao.nome} onChange={(event) => alterarRefeicao(refeicao.chave, { nome: event.target.value })} /></div>
                <div className="field" style={{ width: 130 }}><label htmlFor={`ref-hora-${refeicao.chave}`}>Horário</label><input id={`ref-hora-${refeicao.chave}`} type="time" value={refeicao.horario} onChange={(event) => alterarRefeicao(refeicao.chave, { horario: event.target.value })} /></div>
                <button className="btn-ghost item-remove" type="button" onClick={() => setRefeicoes((lista) => lista.filter((r) => r.chave !== refeicao.chave))}>Remover refeição</button>
              </div>
              {refeicao.itens.map((item) => (
                <LinhaItem key={item.chave} item={item} comOrientacao onChange={(novo) => alterarItem(refeicao.chave, novo)} onRemover={() => removerItem(refeicao.chave, item.chave)} />
              ))}
              <div style={{ marginTop: 12 }}><SeletorAlimento id={`busca-${refeicao.chave}`} onEscolher={(alimento) => adicionarItem(refeicao.chave, alimento)} /></div>
              {refeicao.itens.length > 0 && <div className="meal-total"><span>Total da refeição</span><MacroResumo valores={total} /></div>}
            </div>
          );
        })}
        <button className="btn btn-outline btn-inline" type="button" onClick={() => setRefeicoes((lista) => [...lista, novaRefeicao()])}>+ Adicionar refeição</button>
        {Object.values(metasNumero).some((v) => v != null) && (
          <div style={{ marginTop: 20 }}>
            <h4 className="metas-titulo">Planejado × metas do dia</h4>
            <ComparativoMetas metas={metasNumero} total={totalDia} />
          </div>
        )}
        <p className="notice">Sem a medida caseira que você precisa? Cadastre em <Link to="/profissional/alimentos">Alimentos</Link> (ex.: “1 concha média = 140 g”) e ela aparece aqui.</p>
        <ErrorMessage>{erro}</ErrorMessage>
        <div className="form-actions">
          <button className="btn btn-primary btn-inline" type="button" disabled={salvando} onClick={() => salvar(true)}>{salvando ? 'Salvando…' : 'Salvar e ativar'}</button>
          <button className="btn btn-outline btn-inline" type="submit" disabled={salvando}>{plano ? 'Salvar alterações' : 'Salvar como rascunho'}</button>
        </div>
      </section>
    </form>
  );
}

/* ---------- aba "Plano alimentar" no perfil do cliente ---------- */

function PlanoDetalhe({ id, onEditar, onVoltar }) {
  const { carregando, erro, dados: plano, recarregar } = useCarregar(() => obterPlano(id), [id]);
  const [erroAcao, setErroAcao] = useState('');
  const [ocupado, setOcupado] = useState(false);

  async function status(novo, confirmar) {
    if (confirmar && !window.confirm(confirmar)) return;
    setErroAcao('');
    setOcupado(true);
    try {
      await mudarStatusPlano(id, novo);
      recarregar();
    } catch (requestError) {
      setErroAcao(requestError.message);
    } finally {
      setOcupado(false);
    }
  }

  if (carregando && !plano) return <Loading />;
  if (erro) return <ErrorMessage>{erro}</ErrorMessage>;
  const aberto = plano.status === 'RASCUNHO' || plano.status === 'ATIVO';

  return (
    <>
      <div className="form-actions" style={{ marginTop: 0, marginBottom: 16, flexWrap: 'wrap' }}>
        <button className="btn btn-ghost" type="button" onClick={onVoltar}>← Todos os planos</button>
        {aberto && <button className="btn btn-outline btn-inline" type="button" onClick={() => onEditar(plano)}>Editar</button>}
        {plano.status === 'RASCUNHO' && <button className="btn btn-primary btn-inline" type="button" disabled={ocupado} onClick={() => status('ATIVO', 'Ativar este plano? Se houver outro plano ativo, ele será concluído.')}>Ativar</button>}
        {plano.status === 'ATIVO' && <button className="btn btn-outline btn-inline" type="button" disabled={ocupado} onClick={() => status('CONCLUIDO', 'Concluir este plano? Ele deixa de aparecer para o cliente.')}>Concluir</button>}
        {aberto && <button className="btn btn-ghost item-remove" type="button" disabled={ocupado} onClick={() => status('CANCELADO', 'Cancelar este plano? Não será possível editá-lo depois.')}>Cancelar plano</button>}
      </div>
      <ErrorMessage>{erroAcao}</ErrorMessage>
      <PlanoVisualizacao plano={plano} />
      <section className="panel" style={{ marginTop: 16 }}>
        <div className="panel-head"><h3>Histórico de alterações</h3></div>
        {plano.historico.map((h, indice) => (
          <div className="history-item" key={indice} style={{ fontSize: 14 }}>
            <strong>{ALTERACOES[h.tipo] || h.tipo}</strong> · {formatarDataHora(h.data)}{h.por && ` · ${h.por}`}
            {h.descricao && <div style={{ color: 'var(--text-muted)', fontSize: 13, marginTop: 3 }}>{h.descricao}</div>}
          </div>
        ))}
      </section>
    </>
  );
}

export function PlanoTab({ cliente }) {
  const [modo, setModo] = useState({ tipo: 'lista' });
  const { carregando, erro, dados: planos, recarregar } = useCarregar(() => listarPlanosDoCliente(cliente.id), [cliente.id]);

  if (modo.tipo === 'novo' || modo.tipo === 'editar') {
    return (
      <PlanoEditor
        idCliente={cliente.id}
        plano={modo.plano}
        onCancelar={() => setModo(modo.plano ? { tipo: 'ver', id: modo.plano.id } : { tipo: 'lista' })}
        onSalvo={(salvo) => { recarregar(); setModo({ tipo: 'ver', id: salvo.id }); }}
      />
    );
  }
  if (modo.tipo === 'ver') {
    return <PlanoDetalhe id={modo.id} onVoltar={() => { recarregar(); setModo({ tipo: 'lista' }); }} onEditar={(plano) => setModo({ tipo: 'editar', plano })} />;
  }

  return (
    <section className="panel">
      <div className="panel-head">
        <h3>Planos alimentares</h3>
        <button className="btn btn-primary btn-inline" type="button" onClick={() => setModo({ tipo: 'novo' })}>+ Novo plano</button>
      </div>
      <ErrorMessage>{erro}</ErrorMessage>
      {carregando && !planos && <Loading />}
      {planos && planos.length === 0 && <EmptyState title="Nenhum plano ainda">Crie o primeiro plano: refeições, horários, alimentos da TACO, quantidades e orientações.</EmptyState>}
      {planos && planos.length > 0 && (
        <div className="table-scroll">
          <table>
            <thead><tr><th>Plano</th><th>Situação</th><th>Início</th><th>Energia</th><th>Alimentos</th></tr></thead>
            <tbody>
              {planos.map((p) => (
                <tr key={p.id}>
                  <td><button className="name-link text-button" style={{ textDecoration: 'none' }} type="button" onClick={() => setModo({ tipo: 'ver', id: p.id })}>{p.nome_plano}</button></td>
                  <td><StatusPlano status={p.status} /></td>
                  <td>{formatarData(p.data_inicio)}</td>
                  <td>{formatar(p.total_dia.calorias, 0)} kcal</td>
                  <td>{p.total_itens}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

/* ---------- página "Planos alimentares" (todos os clientes) ---------- */

export function ProfessionalPlans({ current }) {
  const { carregando, erro, dados: planos } = useCarregar(listarMeusPlanos);
  return (
    <ProfessionalLayout current={current}>
      <div className="page-head"><div><h1>Planos alimentares</h1><p className="date">Planos de todos os seus clientes. Para criar ou editar, abra o perfil do cliente.</p></div></div>
      <section className="panel">
        <ErrorMessage>{erro}</ErrorMessage>
        {carregando && !planos && <Loading />}
        {planos && planos.length === 0 && (
          <EmptyState title="Nenhum plano criado" action={<Link className="btn btn-primary btn-inline" to="/profissional/clientes">Ir para clientes</Link>}>
            Abra o perfil de um cliente e use a aba “Plano alimentar”.
          </EmptyState>
        )}
        {planos && planos.length > 0 && (
          <div className="table-scroll">
            <table>
              <thead><tr><th>Cliente</th><th>Plano</th><th>Situação</th><th>Início</th><th>Energia</th></tr></thead>
              <tbody>
                {planos.map((p) => (
                  <tr key={p.id}>
                    <td><Link className="name-link" to={`/profissional/clientes/${p.id_cliente}?aba=plano`}>{p.cliente}</Link></td>
                    <td>{p.nome_plano}</td>
                    <td><StatusPlano status={p.status} /></td>
                    <td>{formatarData(p.data_inicio)}</td>
                    <td>{formatar(p.total_dia.calorias, 0)} kcal</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </ProfessionalLayout>
  );
}
