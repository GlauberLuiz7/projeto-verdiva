import { useEffect, useMemo, useRef, useState } from 'react';
import { formatarData } from './components.jsx';

/*
 * Gráfico de evolução corporal (cliente em "Minha evolução" e profissional na aba "Avaliação corporal").
 * Uma medida por vez (um eixo só: peso e cintura têm escalas diferentes), escolhida nos botões.
 * SVG puro, sem biblioteca. A tabela de histórico logo abaixo é a visão em texto dos mesmos dados.
 */

// [campo, rótulo, unidade, casas decimais]
export const MEDIDAS_EVOLUCAO = [
  ['peso', 'Peso', 'kg', 1],
  ['imc', 'IMC', '', 1],
  ['percentual_gordura', '% de gordura', '%', 1],
  ['massa_magra', 'Massa magra', 'kg', 1],
  ['circunferencia_cintura', 'Cintura', 'cm', 1],
  ['circunferencia_abdominal', 'Abdômen', 'cm', 1],
  ['circunferencia_quadril', 'Quadril', 'cm', 1],
  ['circunferencia_braco', 'Braço', 'cm', 1],
];

const COR_LINHA = '#2E7D4F'; // verde da marca com croma suficiente para dado (validado: claridade, croma, contraste)
const MARGEM = { topo: 16, direita: 18, base: 34, esquerda: 48 };

function numeroBr(valor, casas = 1) {
  return Number(valor).toLocaleString('pt-BR', { minimumFractionDigits: 0, maximumFractionDigits: casas });
}

function comUnidade(valor, unidade, casas) {
  return `${numeroBr(valor, casas)}${unidade === '%' ? '%' : unidade ? ` ${unidade}` : ''}`;
}

/** Passo "redondo" (1, 2, 5 × 10^n) para ~4 linhas de grade. */
function escalaY(minimo, maximo) {
  if (minimo === maximo) { minimo -= 1; maximo += 1; }
  const folga = (maximo - minimo) * 0.15;
  const bruto = (maximo - minimo + 2 * folga) / 4;
  const potencia = 10 ** Math.floor(Math.log10(bruto));
  const passo = [1, 2, 5, 10].map((m) => m * potencia).find((p) => p >= bruto);
  const inicio = Math.floor((minimo - folga) / passo) * passo;
  const fim = Math.ceil((maximo + folga) / passo) * passo;
  const marcas = [];
  for (let v = inicio; v <= fim + passo / 2; v += passo) marcas.push(Number(v.toFixed(6)));
  return { inicio, fim, marcas };
}

function momento(iso) {
  // "AAAA-MM-DD" vira meio-dia local (evita cair no dia anterior por fuso).
  return /^\d{4}-\d{2}-\d{2}$/.test(iso) ? new Date(`${iso}T12:00:00`).getTime() : new Date(iso).getTime();
}

export function GraficoEvolucao({ avaliacoes }) {
  const disponiveis = useMemo(
    () => MEDIDAS_EVOLUCAO.filter(([campo]) => avaliacoes.some((a) => a[campo] != null)),
    [avaliacoes],
  );
  const [campo, setCampo] = useState(() => disponiveis[0]?.[0]);
  const [ativo, setAtivo] = useState(null); // índice do ponto destacado (hover/toque/teclado)
  const caixa = useRef(null);
  const [largura, setLargura] = useState(640);

  // Desenha na largura real do quadro: o texto continua legível no celular (sem encolher como um viewBox).
  useEffect(() => {
    const elemento = caixa.current;
    if (!elemento) return undefined;
    const medir = () => setLargura(Math.max(260, Math.round(elemento.clientWidth)));
    medir();
    const observador = new ResizeObserver(medir);
    observador.observe(elemento);
    return () => observador.disconnect();
  }, []);

  const medida = disponiveis.find(([c]) => c === campo) || disponiveis[0];
  if (!medida) return null;
  const [chave, rotulo, unidade, casas] = medida;

  // Da mais antiga para a mais recente (a API manda a mais recente primeiro).
  const pontos = avaliacoes
    .filter((a) => a[chave] != null && a.data)
    .map((a) => ({ t: momento(a.data), data: a.data, valor: a[chave] }))
    .sort((a, b) => a.t - b.t);

  const altura = largura < 480 ? 220 : 260;
  const areaX = largura - MARGEM.esquerda - MARGEM.direita;
  const areaY = altura - MARGEM.topo - MARGEM.base;
  const { inicio, fim, marcas } = escalaY(Math.min(...pontos.map((p) => p.valor)), Math.max(...pontos.map((p) => p.valor)));
  const t0 = pontos[0].t;
  const t1 = pontos[pontos.length - 1].t;
  const mesmoMomento = t1 === t0;
  const x = (p, i) => MARGEM.esquerda + (pontos.length === 1 ? areaX / 2 : (mesmoMomento ? i / (pontos.length - 1) : (p.t - t0) / (t1 - t0)) * areaX);
  const y = (v) => MARGEM.topo + (1 - (v - inicio) / (fim - inicio)) * areaY;
  const coords = pontos.map((p, i) => ({ ...p, cx: x(p, i), cy: y(p.valor) }));
  const caminho = coords.map((c, i) => `${i ? 'L' : 'M'}${c.cx.toFixed(1)},${c.cy.toFixed(1)}`).join(' ');

  // Datas no eixo X sem colidir: no máximo uma a cada ~80px, sempre a primeira e a última.
  const maxRotulos = Math.max(2, Math.floor(areaX / 80));
  const passoRotulo = Math.ceil(coords.length / maxRotulos);
  const comRotulo = new Set(coords.map((_, i) => i).filter((i) => i % passoRotulo === 0 || i === coords.length - 1));
  if (coords.length > 1 && passoRotulo > 1) {
    const ultimo = coords.length - 1;
    const anteriorRotulado = [...comRotulo].filter((i) => i < ultimo).pop();
    if (anteriorRotulado != null && coords[ultimo].cx - coords[anteriorRotulado].cx < 70) comRotulo.delete(anteriorRotulado);
  }

  const primeiro = pontos[0];
  const ultimo = pontos[pontos.length - 1];
  const diferenca = ultimo.valor - primeiro.valor;
  const destaque = ativo != null ? coords[Math.min(ativo, coords.length - 1)] : null;
  const resumo = pontos.length > 1
    ? `${rotulo}: de ${comUnidade(primeiro.valor, unidade, casas)} em ${formatarData(primeiro.data)} para ${comUnidade(ultimo.valor, unidade, casas)} em ${formatarData(ultimo.data)}.`
    : `${rotulo}: ${comUnidade(ultimo.valor, unidade, casas)} em ${formatarData(ultimo.data)}.`;

  function pontoMaisProximo(evento) {
    const limites = evento.currentTarget.getBoundingClientRect();
    const px = evento.clientX - limites.left;
    let melhor = 0;
    coords.forEach((c, i) => { if (Math.abs(c.cx - px) < Math.abs(coords[melhor].cx - px)) melhor = i; });
    setAtivo(melhor);
  }

  function teclado(evento) {
    if (evento.key === 'ArrowRight' || evento.key === 'ArrowLeft') {
      evento.preventDefault();
      const atual = ativo ?? (evento.key === 'ArrowRight' ? -1 : coords.length);
      setAtivo(Math.max(0, Math.min(coords.length - 1, atual + (evento.key === 'ArrowRight' ? 1 : -1))));
    } else if (evento.key === 'Escape') {
      setAtivo(null);
    }
  }

  return (
    <div className="chart">
      <div className="chart-filtros" role="group" aria-label="Medida exibida no gráfico">
        {disponiveis.map(([c, r]) => (
          <button key={c} type="button" className={`chart-chip${c === chave ? ' ativo' : ''}`} aria-pressed={c === chave}
            onClick={() => { setCampo(c); setAtivo(null); }}>{r}</button>
        ))}
      </div>

      <div className="chart-resumo">
        <span className="chart-valor">{comUnidade(ultimo.valor, unidade, casas)}</span>
        <span className="chart-legenda">
          {rotulo} na última avaliação
          {pontos.length > 1 && (
            <> · {diferenca === 0 ? 'sem variação' : `${diferenca > 0 ? '+' : '−'}${comUnidade(Math.abs(diferenca), unidade, casas)}`} desde {formatarData(primeiro.data)}</>
          )}
        </span>
      </div>

      <div className="chart-area" ref={caixa}>
        <svg width={largura} height={altura} role="img" aria-label={`Gráfico de evolução. ${resumo}`} tabIndex={0}
          onPointerMove={pontoMaisProximo} onPointerDown={pontoMaisProximo} onPointerLeave={(e) => { if (e.pointerType === 'mouse') setAtivo(null); }}
          onKeyDown={teclado} onBlur={() => setAtivo(null)}>
          {/* grade e eixo Y (recessivos) */}
          {marcas.map((v) => (
            <g key={v}>
              <line className="chart-grade" x1={MARGEM.esquerda} x2={largura - MARGEM.direita} y1={y(v)} y2={y(v)} />
              <text className="chart-eixo" x={MARGEM.esquerda - 8} y={y(v)} dy="0.32em" textAnchor="end">{numeroBr(v, casas)}</text>
            </g>
          ))}
          {/* datas */}
          {coords.map((c, i) => comRotulo.has(i) && (
            <text key={`d${i}`} className="chart-eixo" x={c.cx} y={altura - 10}
              textAnchor={coords.length === 1 ? 'middle' : i === 0 ? 'start' : i === coords.length - 1 ? 'end' : 'middle'}>
              {formatarData(c.data).slice(0, 5)}
            </text>
          ))}
          {destaque && <line className="chart-mira" x1={destaque.cx} x2={destaque.cx} y1={MARGEM.topo} y2={altura - MARGEM.base} />}
          {coords.length > 1 && <path d={caminho} fill="none" stroke={COR_LINHA} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />}
          {coords.map((c, i) => (
            <circle key={`p${i}`} cx={c.cx} cy={c.cy} r={destaque === c ? 6 : 4.5} fill={COR_LINHA} stroke="#fff" strokeWidth="2" />
          ))}
        </svg>
        {destaque && (
          <div className="chart-tooltip" role="status"
            style={{ left: Math.min(Math.max(destaque.cx, 70), largura - 70), top: Math.max(destaque.cy - 12, 0) }}>
            <strong>{comUnidade(destaque.valor, unidade, casas)}</strong>
            <span>{formatarData(destaque.data)}</span>
          </div>
        )}
      </div>
      {pontos.length === 1 && <p className="chart-nota">Com a próxima avaliação, a linha de evolução aparece aqui.</p>}
    </div>
  );
}
