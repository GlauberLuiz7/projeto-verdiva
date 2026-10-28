/**
 * Calculadoras nutricionais e corporais (RF06). Funções puras: recebem números e devolvem
 * números (ou null quando falta dado). Unidades: peso em kg, altura e circunferências em cm,
 * dobras cutâneas em mm, idade em anos. `sexo` é 'M' ou 'F' (base da fórmula).
 */

const positivo = (valor) => typeof valor === 'number' && Number.isFinite(valor) && valor > 0;

/** Converte texto de input ("72,5") em número; vazio ou inválido vira null. */
export function lerNumero(valor) {
  if (valor === null || valor === undefined || valor === '') return null;
  const numero = Number(String(valor).replace(',', '.'));
  return Number.isFinite(numero) ? numero : null;
}

/* ---------- IMC (OMS, adultos) ---------- */

export function imc(peso, alturaCm) {
  if (!positivo(peso) || !positivo(alturaCm)) return null;
  const metros = alturaCm / 100;
  return peso / (metros * metros);
}

const FAIXAS_IMC = [
  [18.5, 'Baixo peso'],
  [25, 'Eutrofia (peso adequado)'],
  [30, 'Sobrepeso'],
  [35, 'Obesidade grau I'],
  [40, 'Obesidade grau II'],
  [Infinity, 'Obesidade grau III'],
];

export function classificarImc(valor) {
  if (!positivo(valor)) return null;
  return FAIXAS_IMC.find(([limite]) => valor < limite)[1];
}

/** Faixa de peso com IMC entre 18,5 e 24,9 para a altura informada. */
export function faixaPesoSaudavel(alturaCm) {
  if (!positivo(alturaCm)) return null;
  const quadrado = (alturaCm / 100) ** 2;
  return { minimo: 18.5 * quadrado, maximo: 24.9 * quadrado };
}

/* ---------- gasto energético ---------- */

/** Mifflin-St Jeor (1990). */
export function tmbMifflin(peso, alturaCm, idade, sexo) {
  if (!positivo(peso) || !positivo(alturaCm) || !positivo(idade) || !sexo) return null;
  return 10 * peso + 6.25 * alturaCm - 5 * idade + (sexo === 'M' ? 5 : -161);
}

/** Harris-Benedict original (1919). */
export function tmbHarrisBenedict(peso, alturaCm, idade, sexo) {
  if (!positivo(peso) || !positivo(alturaCm) || !positivo(idade) || !sexo) return null;
  return sexo === 'M'
    ? 66.473 + 13.7516 * peso + 5.0033 * alturaCm - 6.755 * idade
    : 655.0955 + 9.5634 * peso + 1.8496 * alturaCm - 4.6756 * idade;
}

export const FATORES_ATIVIDADE = [
  [1.2, 'Sedentário (pouco ou nenhum exercício)'],
  [1.375, 'Levemente ativo (1 a 3 dias por semana)'],
  [1.55, 'Moderadamente ativo (3 a 5 dias por semana)'],
  [1.725, 'Muito ativo (6 a 7 dias por semana)'],
  [1.9, 'Extremamente ativo (treino intenso ou trabalho físico)'],
];

/** Gasto energético total = TMB × fator de atividade. */
export function get(tmb, fator) {
  return positivo(tmb) && positivo(fator) ? tmb * fator : null;
}

/* ---------- circunferências (OMS) ---------- */

export function rcq(cintura, quadril) {
  return positivo(cintura) && positivo(quadril) ? cintura / quadril : null;
}

/** Risco pela RCQ: acima de 0,90 (homens) ou 0,85 (mulheres) é elevado. */
export function riscoRcq(valor, sexo) {
  if (!positivo(valor) || !sexo) return null;
  return valor > (sexo === 'M' ? 0.9 : 0.85) ? 'Risco elevado' : 'Adequado';
}

/** Risco cardiovascular pela cintura: H ≥ 94 / ≥ 102 cm; M ≥ 80 / ≥ 88 cm. */
export function riscoCintura(cintura, sexo) {
  if (!positivo(cintura) || !sexo) return null;
  const [elevado, muitoElevado] = sexo === 'M' ? [94, 102] : [80, 88];
  if (cintura >= muitoElevado) return 'Risco muito elevado';
  if (cintura >= elevado) return 'Risco elevado';
  return 'Adequado';
}

/* ---------- composição corporal por dobras cutâneas ---------- */

export const DOBRAS = {
  peitoral: 'Peitoral',
  axilar_media: 'Axilar média',
  triceps: 'Tríceps',
  subescapular: 'Subescapular',
  abdominal: 'Abdominal',
  suprailiaca: 'Suprailíaca',
  coxa: 'Coxa',
};

/** Dobras usadas por protocolo e sexo (Jackson & Pollock). */
export function dobrasDoProtocolo(protocolo, sexo) {
  if (protocolo === 7) return ['peitoral', 'axilar_media', 'triceps', 'subescapular', 'abdominal', 'suprailiaca', 'coxa'];
  return sexo === 'M' ? ['peitoral', 'abdominal', 'coxa'] : ['triceps', 'suprailiaca', 'coxa'];
}

/**
 * Densidade corporal por Jackson & Pollock (1978, homens; 1980, mulheres).
 * `soma` é a soma das dobras do protocolo, em mm.
 */
export function densidadeCorporal(protocolo, soma, idade, sexo) {
  if (!positivo(soma) || !positivo(idade) || !sexo) return null;
  const s = soma;
  if (protocolo === 7) {
    return sexo === 'M'
      ? 1.112 - 0.00043499 * s + 0.00000055 * s * s - 0.00028826 * idade
      : 1.097 - 0.00046971 * s + 0.00000056 * s * s - 0.00012828 * idade;
  }
  return sexo === 'M'
    ? 1.10938 - 0.0008267 * s + 0.0000016 * s * s - 0.0002574 * idade
    : 1.0994921 - 0.0009929 * s + 0.0000023 * s * s - 0.0001392 * idade;
}

/** Equação de Siri (1961): % de gordura a partir da densidade corporal. */
export function percentualGorduraSiri(densidade) {
  return positivo(densidade) ? 495 / densidade - 450 : null;
}

export function composicaoCorporal(peso, percentualGordura) {
  if (!positivo(peso) || typeof percentualGordura !== 'number' || !Number.isFinite(percentualGordura)) return null;
  const massaGorda = (peso * percentualGordura) / 100;
  return { massaGorda, massaMagra: peso - massaGorda };
}
