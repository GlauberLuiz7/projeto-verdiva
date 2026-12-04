/**
 * Componentes de alimentos usados no plano alimentar e no registro de refeições:
 * busca na base (TACO + alimentos próprios), linha de item com quantidade em gramas ou
 * medida caseira e o resumo de macronutrientes calculado na hora.
 */
import { useEffect, useState } from 'react';
import { buscarAlimentos, obterAlimento } from './api.js';
import { useAtraso } from './hooks.js';

const CHAVES = ['calorias', 'proteinas_g', 'carboidratos_g', 'gorduras_g', 'fibras_g'];

export function formatar(valor, casas = 1) {
  return valor == null ? '—' : Number(valor).toLocaleString('pt-BR', { maximumFractionDigits: casas });
}

/** "320 kcal · P 12 g · C 45 g · G 8 g" */
export function MacroResumo({ valores, fibras = false }) {
  if (!valores) return <span style={{ color: 'var(--text-muted)' }}>—</span>;
  return (
    <span style={{ fontVariantNumeric: 'tabular-nums' }}>
      <strong>{formatar(valores.calorias, 0)} kcal</strong>
      {' · '}P {formatar(valores.proteinas_g)} g · C {formatar(valores.carboidratos_g)} g · G {formatar(valores.gorduras_g)} g
      {fibras && <> · Fibras {formatar(valores.fibras_g)} g</>}
    </span>
  );
}

/** Peso em gramas e nutrientes de um item do formulário (antes de salvar). */
export function calcularItem(item) {
  const quantidade = Number(String(item.quantidade).replace(',', '.'));
  if (!(quantidade > 0)) return { gramas: null, nutrientes: null };
  let gramas = quantidade;
  if (item.unidade_medida === 'medida') {
    const medida = item.medidas?.find((m) => m.id === item.id_medida_caseira);
    if (!medida) return { gramas: null, nutrientes: null };
    gramas = quantidade * medida.quantidade_g;
  }
  const por100 = item.alimento.por_100g || {};
  const nutrientes = Object.fromEntries(CHAVES.map((c) => [c, por100[c] == null ? null : (por100[c] * gramas) / 100]));
  return { gramas, nutrientes };
}

export function somar(listaDeNutrientes) {
  const total = Object.fromEntries(CHAVES.map((c) => [c, 0]));
  for (const nutrientes of listaDeNutrientes) {
    if (!nutrientes) continue;
    for (const c of CHAVES) total[c] += nutrientes[c] ?? 0;
  }
  return total;
}

/** Item novo do formulário, a partir de um alimento da busca. Carrega as medidas caseiras dele. */
export async function itemDeAlimento(alimento, extras = {}) {
  let medidas = [];
  try {
    medidas = (await obterAlimento(alimento.id)).medidas;
  } catch {
    // sem as medidas, o item ainda funciona em gramas
  }
  return { chave: `${alimento.id}-${Date.now()}-${Math.random()}`, alimento, medidas, quantidade: '', unidade_medida: 'g', id_medida_caseira: null, ...extras };
}

/** Inclui na lista a medida que o item salvo usa, se ela não vier mais no alimento (medida de outro profissional
 * usada antes de 04/12/2026, ou de conta excluída): assim o item continua aparecendo em medida, não em gramas. */
function comMedidaDoRegistro(medidas, registro) {
  const id = registro.id_medida_caseira;
  if (registro.unidade_medida !== 'medida' || !id || medidas.some((m) => m.id === id)) return medidas;
  if (!registro.medida || !registro.gramas || !Number(registro.quantidade)) return medidas;
  return [...medidas, { id, descricao: registro.medida, quantidade_g: registro.gramas / Number(registro.quantidade) }];
}

/** Converte um item salvo (vindo da API) de volta para o formulário de edição. */
export async function itemDeRegistro(registro, extras = {}) {
  let detalhe = null;
  try {
    detalhe = await obterAlimento(registro.id_alimento);
  } catch {
    // alimento indisponível: mantém o nome salvo
  }
  return {
    chave: `${registro.id_alimento}-${Date.now()}-${Math.random()}`,
    alimento: detalhe ? { id: detalhe.id, nome: detalhe.nome, por_100g: detalhe.por_100g } : { id: registro.id_alimento, nome: registro.alimento, por_100g: {} },
    medidas: comMedidaDoRegistro(detalhe?.medidas ?? [], registro),
    quantidade: String(registro.quantidade),
    unidade_medida: registro.unidade_medida,
    id_medida_caseira: registro.id_medida_caseira,
    ...extras,
  };
}

export function itemParaApi(item, extras = {}) {
  return {
    id_alimento: item.alimento.id,
    quantidade: String(item.quantidade).replace(',', '.'),
    unidade_medida: item.unidade_medida,
    id_medida_caseira: item.unidade_medida === 'medida' ? item.id_medida_caseira : null,
    ...extras,
  };
}

/** Campo de busca com sugestões. Chama onEscolher(alimento) e limpa o campo. */
export function SeletorAlimento({ onEscolher, id = 'busca-alimento', rotulo = 'Adicionar alimento' }) {
  const [texto, setTexto] = useState('');
  const busca = useAtraso(texto.trim(), 300);
  const [estado, setEstado] = useState({ carregando: false, erro: '', resultados: [] });

  useEffect(() => {
    if (busca.length < 2) {
      setEstado({ carregando: false, erro: '', resultados: [] });
      return undefined;
    }
    let ativo = true;
    setEstado((atual) => ({ ...atual, carregando: true, erro: '' }));
    buscarAlimentos({ q: busca })
      .then((dados) => { if (ativo) setEstado({ carregando: false, erro: '', resultados: dados.alimentos.slice(0, 8) }); })
      .catch((erro) => { if (ativo) setEstado({ carregando: false, erro: erro.message, resultados: [] }); });
    return () => { ativo = false; };
  }, [busca]);

  function escolher(alimento) {
    setTexto('');
    setEstado({ carregando: false, erro: '', resultados: [] });
    onEscolher(alimento);
  }

  return (
    <div className="field food-search">
      <label htmlFor={id}>{rotulo}</label>
      <input
        id={id}
        type="search"
        autoComplete="off"
        placeholder="Digite o nome (ex.: arroz cozido, banana prata)"
        value={texto}
        onChange={(event) => setTexto(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter') {
            event.preventDefault(); // não envia o formulário em volta
            if (estado.resultados[0]) escolher(estado.resultados[0]);
          }
        }}
      />
      {(estado.carregando || estado.erro || estado.resultados.length > 0 || busca.length >= 2) && texto && (
        <ul className="food-results" role="listbox">
          {estado.carregando && <li className="food-empty">Buscando…</li>}
          {estado.erro && <li className="food-empty">{estado.erro}</li>}
          {!estado.carregando && !estado.erro && estado.resultados.length === 0 && <li className="food-empty">Nenhum alimento encontrado.</li>}
          {estado.resultados.map((alimento) => (
            <li key={alimento.id}>
              <button type="button" onClick={() => escolher(alimento)}>
                <span>{alimento.nome}{alimento.proprio && <span className="chip chip-pending" style={{ marginLeft: 8 }}>próprio</span>}</span>
                <span className="food-kcal">{formatar(alimento.por_100g.calorias, 0)} kcal/100 g</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** Linha editável de um item: quantidade, unidade (g ou medida caseira) e cálculo. */
export function LinhaItem({ item, onChange, onRemover, comOrientacao = false, rotuloOrientacao = 'Orientação' }) {
  const { gramas, nutrientes } = calcularItem(item);
  const alterar = (campos) => onChange({ ...item, ...campos });
  return (
    <div className="item-row">
      <div className="item-name">{item.alimento.nome}</div>
      <input
        aria-label={`Quantidade de ${item.alimento.nome}`}
        type="number"
        inputMode="decimal"
        min="0"
        step="0.1"
        value={item.quantidade}
        onChange={(event) => alterar({ quantidade: event.target.value })}
        required
      />
      <select
        aria-label={`Unidade de ${item.alimento.nome}`}
        value={item.unidade_medida === 'medida' ? String(item.id_medida_caseira) : 'g'}
        onChange={(event) => (event.target.value === 'g'
          ? alterar({ unidade_medida: 'g', id_medida_caseira: null })
          : alterar({ unidade_medida: 'medida', id_medida_caseira: Number(event.target.value) }))}
      >
        <option value="g">gramas (g)</option>
        {(item.medidas || []).map((m) => <option key={m.id} value={String(m.id)}>{m.descricao} ({formatar(m.quantidade_g)} g)</option>)}
      </select>
      <div className="item-calc">
        {gramas != null ? <>{formatar(gramas)} g · <MacroResumo valores={nutrientes} /></> : <span style={{ color: 'var(--text-muted)' }}>informe a quantidade</span>}
      </div>
      <button className="btn-ghost item-remove" type="button" onClick={onRemover} aria-label={`Remover ${item.alimento.nome}`}>Remover</button>
      {comOrientacao && (
        <input
          className="item-note"
          aria-label={`${rotuloOrientacao} para ${item.alimento.nome}`}
          placeholder={`${rotuloOrientacao} (opcional): ex. pode trocar por…`}
          maxLength="1000"
          value={item.orientacao ?? ''}
          onChange={(event) => alterar({ orientacao: event.target.value })}
        />
      )}
    </div>
  );
}
