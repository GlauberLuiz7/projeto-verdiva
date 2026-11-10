import { useEffect, useState } from 'react';
import { listarAvaliacoes, obterMetaAguaCliente, obterMinhaMetaAgua, salvarMetaAguaCliente } from './api.js';
import { formatarData } from './components.jsx';

const ML_POR_KG = 35; // referência usual de hidratação para adultos
const COPO_ML = 250;

export function formatarLitros(litros) {
  return Number(litros).toLocaleString('pt-BR', { minimumFractionDigits: 0, maximumFractionDigits: 2 });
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

/** Perfil do cliente (área do profissional): define ou remove a meta diária de água. */
export function MetaAguaEditor({ idCliente }) {
  const [meta, setMeta] = useState(null);
  const [carregado, setCarregado] = useState(false);
  const [editando, setEditando] = useState(false);
  const [valor, setValor] = useState('');
  const [sugestao, setSugestao] = useState(null);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState('');

  useEffect(() => {
    let ativo = true;
    setCarregado(false);
    obterMetaAguaCliente(idCliente)
      .then((atual) => { if (ativo) { setMeta(atual); setCarregado(true); } })
      .catch((requestError) => { if (ativo) { setErro(requestError.message); setCarregado(true); } });
    // Sugestão a partir do peso da avaliação mais recente (35 ml por kg).
    listarAvaliacoes(idCliente)
      .then((avaliacoes) => {
        const peso = avaliacoes.find((a) => a.peso)?.peso;
        if (ativo && peso) {
          const litros = Math.min(10, Math.max(0.5, Math.round((peso * ML_POR_KG) / 100) / 10));
          setSugestao({ litros, peso });
        }
      })
      .catch(() => {});
    return () => { ativo = false; };
  }, [idCliente]);

  function abrirEdicao() {
    setErro('');
    setValor(meta ? String(meta.litros).replace('.', ',') : sugestao ? String(sugestao.litros).replace('.', ',') : '');
    setEditando(true);
  }

  async function salvar(litros) {
    setErro('');
    setSalvando(true);
    try {
      const nova = await salvarMetaAguaCliente(idCliente, litros);
      setMeta(nova);
      setEditando(false);
    } catch (requestError) {
      setErro(requestError.message);
    } finally {
      setSalvando(false);
    }
  }

  function enviar(event) {
    event.preventDefault();
    const litros = Number(String(valor).replace(',', '.'));
    if (!Number.isFinite(litros) || litros < 0.5 || litros > 10) {
      setErro('A meta deve ser um número entre 0,5 e 10 litros por dia.');
      return;
    }
    salvar(litros);
  }

  if (!carregado) return null;

  return (
    <section className="panel water-panel water-editor">
      <IconeGota />
      <div style={{ flex: 1, minWidth: 0 }}>
        <div className="water-editor-head">
          <h3>Meta diária de água</h3>
          {!editando && (
            <button className="link-action" type="button" onClick={abrirEdicao}>{meta ? 'Alterar' : 'Definir meta'}</button>
          )}
        </div>
        {!editando && (
          <p className="water-detail">
            {meta
              ? <><strong className="water-inline">{formatarLitros(meta.litros)} L por dia</strong> · aparece na tela inicial do cliente</>
              : 'Nenhuma meta definida. O cliente verá a meta na tela inicial dele.'}
          </p>
        )}
        {editando && (
          <form className="inline-form water-form" onSubmit={enviar}>
            <div className="field">
              <label htmlFor="meta-agua-litros">Litros por dia</label>
              <input id="meta-agua-litros" inputMode="decimal" placeholder="Ex.: 2,5" value={valor} onChange={(event) => setValor(event.target.value)} autoFocus required />
            </div>
            <button className="btn btn-primary btn-inline" type="submit" disabled={salvando}>{salvando ? 'Salvando…' : 'Salvar'}</button>
            {meta && <button className="btn btn-ghost item-remove" type="button" disabled={salvando} onClick={() => salvar(null)}>Remover meta</button>}
            <button className="btn btn-ghost" type="button" disabled={salvando} onClick={() => { setEditando(false); setErro(''); }}>Cancelar</button>
          </form>
        )}
        {editando && sugestao && (
          <p className="water-detail" style={{ marginTop: 10 }}>
            Sugestão: {formatarLitros(sugestao.litros)} L ({ML_POR_KG} ml × {formatarLitros(sugestao.peso)} kg da última avaliação).{' '}
            <button className="text-button" type="button" onClick={() => setValor(String(sugestao.litros).replace('.', ','))}>Usar sugestão</button>
          </p>
        )}
        {erro && <p className="form-message error" role="alert" style={{ marginTop: 10, marginBottom: 0 }}>{erro}</p>}
      </div>
    </section>
  );
}
