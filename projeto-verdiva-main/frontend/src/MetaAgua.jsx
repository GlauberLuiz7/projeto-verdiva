import { useCallback, useEffect, useState } from 'react';
import { listarAvaliacoes, obterMetaAguaCliente, obterMinhaMetaAgua, salvarMetaAguaCliente } from './api.js';
import { formatarData } from './components.jsx';

const ML_POR_KG = 35; // referência usual de hidratação para adultos
const COPO_ML = 250;
// Só usados até a API responder: os limites valem o que o backend enviar (META_AGUA_MINIMA/MAXIMA).
const LIMITES_PADRAO = { minimo: 0.5, maximo: 10 };

/** 2.5 -> "2,5"; 10 -> "10". Usado na tela, nas mensagens e para preencher o campo. */
export function formatarLitros(litros) {
  return Number(litros).toLocaleString('pt-BR', { minimumFractionDigits: 0, maximumFractionDigits: 2, useGrouping: false });
}

/** "2,5" ou "2.5" -> 2.5; texto vazio ou inválido -> null. */
function lerLitros(texto) {
  const limpo = String(texto).trim().replace(',', '.');
  const numero = Number(limpo);
  return limpo && Number.isFinite(numero) ? numero : null;
}

function mensagemFaixa(limites) {
  return `A meta deve ser um número entre ${formatarLitros(limites.minimo)} e ${formatarLitros(limites.maximo)} litros por dia.`;
}

function IconeGota() {
  return (
    <svg className="water-icon" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 2.5c-.3 0-.6.2-.8.4C9.6 5 5 11 5 15a7 7 0 0 0 14 0c0-4-4.6-10-6.2-12.1-.2-.2-.5-.4-.8-.4Z" fill="currentColor" />
      <path d="M9 15.5a3 3 0 0 0 3 3" fill="none" stroke="#fff" strokeWidth="1.6" strokeLinecap="round" opacity=".8" />
    </svg>
  );
}

/** Tela inicial do cliente: mostra a meta diária de água definida pelo profissional. */
export function MetaAguaCliente() {
  const [estado, setEstado] = useState({ carregando: true, meta: null, falhou: false });

  useEffect(() => {
    let ativo = true;
    obterMinhaMetaAgua()
      .then((meta) => { if (ativo) setEstado({ carregando: false, meta, falhou: false }); })
      .catch(() => { if (ativo) setEstado({ carregando: false, meta: null, falhou: true }); });
    return () => { ativo = false; };
  }, []);

  // Se a meta não pôde ser carregada, o quadro some em vez de mostrar erro na tela inicial.
  if (estado.carregando || estado.falhou) return null;

  const { meta } = estado;
  return (
    <section className="panel water-panel">
      <IconeGota />
      <div>
        <h3>Meta de água</h3>
        {meta ? (
          <>
            <p className="water-amount"><strong>{formatarLitros(meta.litros)} L</strong> por dia</p>
            <p className="water-detail">
              Cerca de {Math.round((meta.litros * 1000) / COPO_ML)} copos de {COPO_ML} ml · definida pelo seu nutricionista
              {meta.atualizado_em ? ` em ${formatarData(meta.atualizado_em)}` : ''}
            </p>
          </>
        ) : (
          <p className="water-detail">Seu nutricionista ainda não definiu sua meta diária de água.</p>
        )}
      </div>
    </section>
  );
}

/**
 * Perfil do cliente (área do profissional): define ou remove a meta diária de água.
 * situacao: 'carregando' | 'pronta' | 'erro'. Com 'erro' NÃO mostramos "nenhuma meta" nem
 * deixamos editar: a meta pode existir e só não foi carregada (salvar por cima a apagaria).
 */
export function MetaAguaEditor({ idCliente }) {
  const [situacao, setSituacao] = useState('carregando');
  const [erroCarga, setErroCarga] = useState('');
  const [meta, setMeta] = useState(null);
  const [limites, setLimites] = useState(LIMITES_PADRAO);
  const [editando, setEditando] = useState(false);
  const [valor, setValor] = useState('');
  const [peso, setPeso] = useState(null);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState('');

  const carregar = useCallback(() => {
    let ativo = true;
    setSituacao('carregando');
    setErroCarga('');
    obterMetaAguaCliente(idCliente)
      .then((resposta) => {
        if (!ativo) return;
        setMeta(resposta.meta);
        if (resposta.limites) setLimites(resposta.limites);
        setSituacao('pronta');
      })
      .catch((requestError) => {
        if (!ativo) return;
        setErroCarga(requestError.message);
        setEditando(false);
        setSituacao('erro');
      });
    return () => { ativo = false; };
  }, [idCliente]);

  useEffect(() => carregar(), [carregar]);

  // Peso da avaliação mais recente, para sugerir a meta (35 ml por kg). Se falhar, só não há sugestão.
  useEffect(() => {
    let ativo = true;
    listarAvaliacoes(idCliente)
      .then((avaliacoes) => { if (ativo) setPeso(avaliacoes.find((a) => a.peso)?.peso ?? null); })
      .catch(() => {});
    return () => { ativo = false; };
  }, [idCliente]);

  const sugestao = peso
    ? Math.min(limites.maximo, Math.max(limites.minimo, Math.round((peso * ML_POR_KG) / 100) / 10))
    : null;

  function abrirEdicao() {
    setErro('');
    const inicial = meta ? meta.litros : sugestao;
    setValor(inicial != null ? formatarLitros(inicial) : '');
    setEditando(true);
  }

  async function salvar(litros) {
    setErro('');
    setSalvando(true);
    try {
      const resposta = await salvarMetaAguaCliente(idCliente, litros);
      setMeta(resposta.meta);
      if (resposta.limites) setLimites(resposta.limites);
      setEditando(false);
    } catch (requestError) {
      setErro(requestError.message);
    } finally {
      setSalvando(false);
    }
  }

  function enviar(event) {
    event.preventDefault();
    const litros = lerLitros(valor);
    if (litros === null || litros < limites.minimo || litros > limites.maximo) {
      setErro(mensagemFaixa(limites));
      return;
    }
    salvar(litros);
  }

  if (situacao === 'carregando') return null;

  return (
    <section className="panel water-panel water-editor">
      <IconeGota />
      <div style={{ flex: 1, minWidth: 0 }}>
        <div className="water-editor-head">
          <h3>Meta diária de água</h3>
          {situacao === 'pronta' && !editando && (
            <button className="link-action" type="button" onClick={abrirEdicao}>{meta ? 'Alterar' : 'Definir meta'}</button>
          )}
        </div>

        {situacao === 'erro' && (
          <div className="form-message error water-load-error" role="alert">
            <span>Não foi possível carregar a meta de água. {erroCarga}</span>
            <button className="text-button" type="button" onClick={carregar}>Tentar novamente</button>
          </div>
        )}

        {situacao === 'pronta' && !editando && (
          <p className="water-detail">
            {meta
              ? <><strong className="water-inline">{formatarLitros(meta.litros)} L por dia</strong> · aparece na tela inicial do cliente</>
              : 'Nenhuma meta definida. O cliente verá a meta na tela inicial dele.'}
          </p>
        )}
        {situacao === 'pronta' && editando && (
          <form className="inline-form water-form" onSubmit={enviar}>
            <div className="field">
              <label htmlFor="meta-agua-litros">Litros por dia ({formatarLitros(limites.minimo)} a {formatarLitros(limites.maximo)})</label>
              <input id="meta-agua-litros" inputMode="decimal" placeholder="Ex.: 2,5" value={valor} onChange={(event) => setValor(event.target.value)} autoFocus required />
            </div>
            <button className="btn btn-primary btn-inline" type="submit" disabled={salvando}>{salvando ? 'Salvando…' : 'Salvar'}</button>
            {meta && <button className="btn btn-ghost item-remove" type="button" disabled={salvando} onClick={() => salvar(null)}>Remover meta</button>}
            <button className="btn btn-ghost" type="button" disabled={salvando} onClick={() => { setEditando(false); setErro(''); }}>Cancelar</button>
          </form>
        )}
        {situacao === 'pronta' && editando && sugestao != null && (
          <p className="water-detail" style={{ marginTop: 10 }}>
            Sugestão: {formatarLitros(sugestao)} L ({ML_POR_KG} ml × {formatarLitros(peso)} kg da última avaliação).{' '}
            <button className="text-button" type="button" onClick={() => setValor(formatarLitros(sugestao))}>Usar sugestão</button>
          </p>
        )}
        {erro && <p className="form-message error" role="alert" style={{ marginTop: 10, marginBottom: 0 }}>{erro}</p>}
      </div>
    </section>
  );
}
