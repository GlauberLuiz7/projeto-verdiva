/**
 * Diário alimentar: o cliente registra o que comeu (RF10) e o profissional acompanha (RF11).
 * Mostra o dia escolhido, o consumido × planejado (plano ativo) e os últimos 7 dias.
 */
import { useEffect, useRef, useState } from 'react';
import { obterMeuPlano, registrarRefeicao } from '../api.js';
import { BotaoFotoRefeicao, fotoParaGuardar, RevisaoFotoIA } from '../FotoRefeicao.jsx';
import { calcularItem, formatar, itemDeAlimento, itemDeRegistro, itemParaApi, LinhaItem, MacroResumo, SeletorAlimento, somar } from '../alimentos.jsx';
import { EmptyState, ErrorMessage, formatarData, Loading } from '../components.jsx';
import { useCarregar } from '../hooks.js';
import { NOMES_REFEICOES } from './Planos.jsx';

function dataLocal(d = new Date()) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function agoraLocal() {
  const d = new Date();
  return `${dataLocal(d)}T${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

function quantidadeTexto(item) {
  if (item.unidade_medida === 'medida' && item.medida) return `${formatar(item.quantidade, 2)} × ${item.medida} (${formatar(item.gramas)} g)`;
  return `${formatar(item.quantidade)} g`;
}

function Comparacao({ consumido, planejado, plano }) {
  const linhas = [['Energia', 'calorias', 'kcal', 0], ['Proteínas', 'proteinas_g', 'g', 1], ['Carboidratos', 'carboidratos_g', 'g', 1], ['Gorduras', 'gorduras_g', 'g', 1], ['Fibras', 'fibras_g', 'g', 1]];
  return (
    <div className="table-scroll">
      <table>
        <thead><tr><th /><th>Consumido</th><th>Planejado{plano && ` (${plano})`}</th><th>Diferença</th></tr></thead>
        <tbody>
          {linhas.map(([rotulo, chave, unidade, casas]) => {
            const diferenca = planejado ? consumido[chave] - planejado[chave] : null;
            return (
              <tr key={chave}>
                <td>{rotulo}</td>
                <td><strong>{formatar(consumido[chave], casas)} {unidade}</strong></td>
                <td>{planejado ? `${formatar(planejado[chave], casas)} ${unidade}` : '—'}</td>
                <td>{diferenca == null ? '—' : `${diferenca > 0 ? '+' : ''}${formatar(diferenca, casas)} ${unidade}`}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** "Ver foto": busca a foto da refeição só quando pedida (o diário traz apenas `tem_foto`). */
function FotoDaRefeicao({ idRefeicao, carregarFoto }) {
  const [aberta, setAberta] = useState(false);
  const [foto, setFoto] = useState(null);
  const [erro, setErro] = useState('');
  const [carregando, setCarregando] = useState(false);

  async function alternar() {
    if (aberta) { setAberta(false); return; }
    setAberta(true);
    if (foto) return;
    setErro('');
    setCarregando(true);
    try {
      setFoto(await carregarFoto(idRefeicao));
    } catch (requestError) {
      setErro(requestError.message);
    } finally {
      setCarregando(false);
    }
  }

  return (
    <div className="foto-refeicao">
      <button className="link-action" type="button" onClick={alternar} aria-expanded={aberta}>{aberta ? 'Ocultar foto' : 'Ver foto da refeição'}</button>
      {aberta && carregando && <Loading>Carregando a foto…</Loading>}
      {aberta && erro && <ErrorMessage>{erro}</ErrorMessage>}
      {aberta && foto && <img className="foto-refeicao-img" src={foto} alt="Foto da refeição enviada pelo cliente" />}
    </div>
  );
}

/**
 * `carregar(data)` busca o diário; `onApagar(id)` (só para o cliente) apaga uma refeição.
 * `carregarFoto(idRefeicao)` busca a foto que o cliente enviou junto com a refeição feita por IA.
 * `foco` ({ data, n }) muda a cada refeição registrada: o diário vai para aquele dia e recarrega.
 */
export function DiarioView({ carregar, onApagar, carregarFoto, foco, vazio }) {
  const [data, setData] = useState(dataLocal());
  const { carregando, erro, dados: diario, recarregar } = useCarregar(() => carregar(data), [data, foco?.n]);
  const [erroApagar, setErroApagar] = useState('');

  useEffect(() => {
    if (foco?.data) setData(foco.data);
  }, [foco]);

  async function apagar(id) {
    if (!window.confirm('Apagar esta refeição?')) return;
    setErroApagar('');
    try {
      await onApagar(id);
      recarregar();
    } catch (requestError) {
      setErroApagar(requestError.message);
    }
  }

  return (
    <>
      <section className="panel" style={{ marginTop: 20 }}>
        <div className="panel-head" style={{ flexWrap: 'wrap', gap: 12 }}>
          <h3>Diário de {formatarData(data)}</h3>
          <input aria-label="Dia" type="date" value={data} max={dataLocal()} onChange={(event) => event.target.value && setData(event.target.value)} style={{ width: 'auto' }} />
        </div>
        <ErrorMessage>{erro || erroApagar}</ErrorMessage>
        {carregando && !diario && <Loading />}
        {diario && <Comparacao consumido={diario.total_dia} planejado={diario.planejado} plano={diario.plano} />}
      </section>

      {diario && diario.refeicoes.length === 0 && (
        <section className="panel" style={{ marginTop: 16 }}><EmptyState title="Nenhuma refeição neste dia">{vazio}</EmptyState></section>
      )}
      {diario && diario.refeicoes.map((refeicao) => (
        <section className="panel" style={{ marginTop: 16 }} key={refeicao.id}>
          <div className="panel-head" style={{ flexWrap: 'wrap', gap: 10 }}>
            <h3>
              <span style={{ color: 'var(--text-muted)', marginRight: 8 }}>{refeicao.data_hora.slice(11, 16)}</span>{refeicao.nome_refeicao}
              {refeicao.origem === 'INTELIGENCIA_ARTIFICIAL' && <span className="chip chip-ia" title="Registrada a partir de foto: valores estimados por IA e revisados pelo cliente">Estimativa por IA (foto)</span>}
            </h3>
            <span className="date"><MacroResumo valores={refeicao.total} /></span>
          </div>
          <ul style={{ paddingLeft: 18, fontSize: 14, lineHeight: 1.8 }}>
            {refeicao.itens.map((item, indice) => (
              <li key={indice}>{item.alimento} · {quantidadeTexto(item)} · {formatar(item.nutrientes.calorias, 0)} kcal{item.observacoes && <span style={{ color: 'var(--text-muted)' }}> · {item.observacoes}</span>}</li>
            ))}
          </ul>
          {refeicao.observacoes && <p style={{ color: 'var(--text-muted)', fontSize: 13.5, marginTop: 6 }}>{refeicao.observacoes}</p>}
          {refeicao.tem_foto && carregarFoto && <FotoDaRefeicao key={refeicao.id} idRefeicao={refeicao.id} carregarFoto={carregarFoto} />}
          {onApagar && <button className="btn-ghost item-remove" type="button" onClick={() => apagar(refeicao.id)} style={{ marginTop: 8 }}>Apagar refeição</button>}
        </section>
      ))}

      {diario && (
        <section className="panel" style={{ marginTop: 16 }}>
          <div className="panel-head"><h3>Últimos 7 dias</h3></div>
          <div className="table-scroll">
            <table>
              <thead><tr><th>Dia</th><th>Refeições</th><th>Energia</th><th>Proteínas</th><th>Carboidratos</th><th>Gorduras</th></tr></thead>
              <tbody>
                {[...diario.ultimos_dias].reverse().map((dia) => (
                  <tr key={dia.data}>
                    <td><button className="name-link text-button" style={{ textDecoration: 'none' }} type="button" onClick={() => setData(dia.data)}>{formatarData(dia.data)}</button></td>
                    <td>{dia.refeicoes}</td>
                    <td>{formatar(dia.total.calorias, 0)} kcal</td>
                    <td>{formatar(dia.total.proteinas_g)} g</td>
                    <td>{formatar(dia.total.carboidratos_g)} g</td>
                    <td>{formatar(dia.total.gorduras_g)} g</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  );
}

const normalizarNome = (nome) => nome.trim().toLocaleLowerCase('pt-BR');
const OUTRA_REFEICAO = '__outra__';

/**
 * Formulário do cliente para registrar uma refeição feita. Ao escolher uma refeição do plano
 * ativo (ex.: "Almoço"), já traz os alimentos dela; o cliente só ajusta o que comeu de fato.
 */
export function NovaRefeicao({ onRegistrada }) {
  const [nome, setNome] = useState('');
  const [nomeLivre, setNomeLivre] = useState(false); // escolheu "Outra" e digita o nome
  const [momento, setMomento] = useState(agoraLocal());
  const [observacoes, setObservacoes] = useState('');
  const [itens, setItens] = useState([]);
  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [salvou, setSalvou] = useState(false);
  const [doPlano, setDoPlano] = useState(null); // nome da refeição do plano que preencheu os itens
  const [incluiuOutros, setIncluiuOutros] = useState(false); // cliente adicionou alimentos por conta própria
  const [carregandoPlano, setCarregandoPlano] = useState(false);
  const [analise, setAnalise] = useState(null); // resultado da IA (foto) em revisão: { itens, analise, aviso }
  const [previa, setPrevia] = useState(null);
  const [enviarFoto, setEnviarFoto] = useState(true); // "Enviar esta foto ao meu nutricionista" (vem marcada)
  const ultimaCarga = useRef(0);
  // Sem plano ativo (ou se a busca falhar) o formulário segue manual, como antes.
  const { dados: plano } = useCarregar(() => obterMeuPlano().catch(() => null));
  const refeicoesPlano = plano?.refeicoes?.filter((r) => r.itens.length > 0) ?? [];
  const outrasRefeicoes = NOMES_REFEICOES.filter((n) => !refeicoesPlano.some((r) => normalizarNome(r.nome) === normalizarNome(n)));

  function escolherRefeicao(valor) {
    setNomeLivre(valor === OUTRA_REFEICAO);
    alterarNome(valor === OUTRA_REFEICAO ? '' : valor);
  }

  async function alterarNome(novoNome) {
    setNome(novoNome);
    const carga = (ultimaCarga.current += 1); // descarta uma carga anterior ainda em andamento
    setCarregandoPlano(false);
    const refeicao = refeicoesPlano.find((r) => normalizarNome(r.nome) === normalizarNome(novoNome));
    // Só preenche se a lista estiver vazia ou tiver vindo só do plano: não apaga o que o cliente montou.
    if (!refeicao || refeicao.nome === doPlano || (itens.length > 0 && (!doPlano || incluiuOutros))) return;
    setCarregandoPlano(true);
    const novosItens = await Promise.all(refeicao.itens.map((item) => itemDeRegistro(item, { orientacao: '' })));
    if (carga !== ultimaCarga.current) return; // o cliente mudou de refeição no meio do caminho
    setItens(novosItens);
    setDoPlano(refeicao.nome);
    setIncluiuOutros(false);
    setSalvou(false);
    setCarregandoPlano(false);
  }

  // Refeição escolhida antes de o plano terminar de carregar: preenche assim que ele chegar.
  useEffect(() => {
    if (plano && nome) alterarNome(nome);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [plano]);

  /** Resultado da IA: os alimentos encontrados entram na lista para o cliente revisar. */
  async function receberAnalise(resultado, foto) {
    if (itens.length > 0 && !window.confirm('Substituir os alimentos da lista pelos que a IA encontrou na foto?')) return;
    const comAlimento = resultado.itens.map((item, indice) => ({ ...item, indice })).filter((i) => i.id_alimento);
    const novos = await Promise.all(comAlimento.map((i) => itemDeRegistro(
      { id_alimento: i.id_alimento, quantidade: i.quantidade_g, unidade_medida: 'g', id_medida_caseira: null },
      { orientacao: '', indiceIA: i.indice },
    )));
    setItens(novos);
    setAnalise(resultado);
    setPrevia(foto);
    setEnviarFoto(true);
    setDoPlano(null);
    setIncluiuOutros(false);
    setSalvou(false);
  }

  /** Troca o alimento sugerido pela IA por outra opção da tabela, mantendo a quantidade. */
  async function trocarSugestao(indiceIA, idAlimento) {
    const atual = itens.find((i) => i.indiceIA === indiceIA);
    const novo = await itemDeRegistro(
      { id_alimento: idAlimento, quantidade: atual ? atual.quantidade : analise.itens[indiceIA].quantidade_g, unidade_medida: 'g', id_medida_caseira: null },
      { orientacao: atual?.orientacao || '', indiceIA },
    );
    setAnalise((a) => ({ ...a, itens: a.itens.map((item, i) => (i === indiceIA ? { ...item, id_alimento: idAlimento } : item)) }));
    setItens((lista) => (atual ? lista.map((i) => (i.chave === atual.chave ? novo : i)) : [...lista, novo]));
  }

  function descartarAnalise() {
    setItens((lista) => lista.filter((i) => i.indiceIA == null));
    setAnalise(null);
    setPrevia(null);
  }

  async function adicionar(alimento) {
    setSalvou(false);
    const item = await itemDeAlimento(alimento, { observacoes: '' });
    setItens((lista) => [...lista, item]);
    setIncluiuOutros(true);
  }

  async function enviar(event) {
    event.preventDefault();
    setErro('');
    if (!itens.length) return setErro('Adicione ao menos um alimento.');
    if (itens.some((i) => calcularItem(i).gramas == null)) return setErro('Informe a quantidade de todos os alimentos.');
    setSalvando(true);
    try {
      // Só com a caixa marcada a foto vai junto (versão menor) e fica para o nutricionista.
      const foto = analise && previa && enviarFoto ? await fotoParaGuardar(previa) : null;
      await registrarRefeicao({
        nome_refeicao: nome,
        data_hora: momento,
        observacoes: observacoes || null,
        itens: itens.map((i) => itemParaApi(i, { observacoes: i.orientacao || null })),
        ...(analise ? { analise_ia: analise.analise } : {}),
        ...(foto ? { foto } : {}),
      });
      setItens([]);
      setAnalise(null);
      setPrevia(null);
      setObservacoes('');
      setNome('');
      setNomeLivre(false);
      setDoPlano(null);
      setIncluiuOutros(false);
      setMomento(agoraLocal());
      setSalvou(true);
      onRegistrada(momento.slice(0, 10));
    } catch (requestError) {
      setErro(requestError.message);
    } finally {
      setSalvando(false);
    }
    return undefined;
  }

  const total = somar(itens.map((i) => calcularItem(i).nutrientes));
  return (
    <form className="panel" style={{ marginTop: 20 }} onSubmit={enviar}>
      <div className="panel-head"><h3>Nova refeição</h3>{itens.length > 0 && <span className="date"><MacroResumo valores={total} /></span>}</div>
      <BotaoFotoRefeicao onAnalisada={receberAnalise} desativado={salvando} />
      {analise && <RevisaoFotoIA analise={analise} previa={previa} onTrocar={trocarSugestao} onDescartar={descartarAnalise} enviarFoto={enviarFoto} onEnviarFoto={setEnviarFoto} />}
      <div className="form-grid">
        <div className="field">
          <label htmlFor="refeicao-nome">Refeição</label>
          <select id="refeicao-nome" value={nomeLivre ? OUTRA_REFEICAO : nome} onChange={(event) => escolherRefeicao(event.target.value)} required>
            <option value="" disabled>Selecione a refeição</option>
            {refeicoesPlano.length > 0 && (
              <optgroup label="Do seu plano alimentar">
                {refeicoesPlano.map((r) => <option key={r.nome} value={r.nome}>{r.nome}{r.horario && ` · ${r.horario}`}</option>)}
              </optgroup>
            )}
            <optgroup label={refeicoesPlano.length > 0 ? 'Outras refeições' : 'Refeições'}>
              {outrasRefeicoes.map((n) => <option key={n} value={n}>{n}</option>)}
              <option value={OUTRA_REFEICAO}>Outra (digitar o nome)</option>
            </optgroup>
          </select>
          {nomeLivre && (
            <input id="refeicao-nome-livre" aria-label="Nome da refeição" style={{ marginTop: 8 }} maxLength="50" placeholder="Ex.: Pré-treino" value={nome} onChange={(event) => alterarNome(event.target.value)} required autoFocus />
          )}
        </div>
        <div className="field"><label htmlFor="refeicao-quando">Quando</label><input id="refeicao-quando" type="datetime-local" max={agoraLocal()} value={momento} onChange={(event) => setMomento(event.target.value)} required /></div>
      </div>
      {carregandoPlano && <Loading>Carregando os alimentos do seu plano…</Loading>}
      {!carregandoPlano && doPlano && itens.length > 0 && (
        <p className="notice" role="status">
          Estes são os alimentos do seu plano para <strong>{doPlano}</strong>. Ajuste as quantidades ao que você comeu de fato, remova o que não comeu e adicione o que mais entrou na refeição.
        </p>
      )}
      <div style={{ marginTop: 6 }}>
        {itens.map((item) => (
          <LinhaItem
            key={item.chave}
            item={item}
            comOrientacao
            rotuloOrientacao="Observação"
            onChange={(novo) => setItens((lista) => lista.map((i) => (i.chave === novo.chave ? novo : i)))}
            onRemover={() => setItens((lista) => lista.filter((i) => i.chave !== item.chave))}
          />
        ))}
      </div>
      <div style={{ marginTop: 12 }}><SeletorAlimento id="busca-refeicao" rotulo="O que você comeu?" onEscolher={adicionar} /></div>
      <div className="field" style={{ marginTop: 12 }}><label htmlFor="refeicao-obs">Observações (opcional)</label><textarea id="refeicao-obs" rows={2} maxLength="2000" placeholder="Ex.: comi fora de casa" value={observacoes} onChange={(event) => setObservacoes(event.target.value)} /></div>
      <ErrorMessage>{erro}</ErrorMessage>
      {salvou && <p className="form-message success" role="status">Refeição registrada.</p>}
      <div className="form-actions"><button className="btn btn-primary btn-inline" type="submit" disabled={salvando}>{salvando ? 'Salvando…' : 'Registrar refeição'}</button></div>
    </form>
  );
}
