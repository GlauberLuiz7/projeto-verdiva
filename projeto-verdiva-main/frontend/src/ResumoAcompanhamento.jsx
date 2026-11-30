import { useEffect, useState } from 'react';
import { listarMinhasAvaliacoes, obterMeuPlano, obterMinhaAnamnese, obterMinhaConta } from './api.js';
import * as calc from './calculos.js';
import { EmptyState, formatarData, Loading } from './components.jsx';

/*
 * Tela inicial do cliente: resumo do acompanhamento com DATAS.
 * - Consultas e registros: cada avaliação (consulta) feita, a anamnese e o plano ativo, do mais recente ao mais antigo.
 * - Última avaliação e cálculos feitos a partir dela (as mesmas fórmulas das calculadoras do profissional).
 * - Anamnese mais recente (sem as observações internas do profissional).
 */

const CAMPOS_ANAMNESE = [
  ['historico_saude', 'Histórico de saúde'],
  ['medicamentos', 'Medicamentos em uso'],
  ['historico_alimentar', 'Histórico alimentar'],
  ['rotina_alimentar', 'Rotina alimentar'],
  ['consumo_agua', 'Consumo de água'],
  ['qualidade_sono', 'Qualidade do sono'],
  ['funcionamento_intestinal', 'Funcionamento intestinal'],
];

const MEDIDAS = [
  ['peso', 'Peso', 'kg'],
  ['altura', 'Altura', 'cm'],
  ['imc', 'IMC', ''],
  ['percentual_gordura', '% de gordura', '%'],
  ['massa_magra', 'Massa magra', 'kg'],
  ['circunferencia_cintura', 'Cintura', 'cm'],
  ['circunferencia_abdominal', 'Abdômen', 'cm'],
  ['circunferencia_quadril', 'Quadril', 'cm'],
  ['circunferencia_braco', 'Braço', 'cm'],
];

function numero(valor, casas = 1) {
  return Number(valor).toLocaleString('pt-BR', { minimumFractionDigits: 0, maximumFractionDigits: casas });
}

function idadeEm(nascimentoIso, referenciaIso) {
  if (!nascimentoIso) return null;
  const nasc = new Date(`${nascimentoIso.slice(0, 10)}T12:00:00`);
  const ref = referenciaIso ? new Date(`${referenciaIso.slice(0, 10)}T12:00:00`) : new Date();
  let idade = ref.getFullYear() - nasc.getFullYear();
  if (ref.getMonth() < nasc.getMonth() || (ref.getMonth() === nasc.getMonth() && ref.getDate() < nasc.getDate())) idade -= 1;
  return idade;
}

/** Cálculos a partir de uma avaliação. Só entra o que tiver dado suficiente. */
function calculosDa(avaliacao, conta) {
  const sexo = conta?.sexo === 'Masculino' ? 'M' : conta?.sexo === 'Feminino' ? 'F' : null;
  const idade = idadeEm(conta?.data_nascimento, avaliacao.data);
  const linhas = [];
  const imc = calc.imc(avaliacao.peso, avaliacao.altura);
  if (imc) linhas.push(['IMC', `${numero(imc)} kg/m²`, calc.classificarImc(imc)]);
  const faixa = calc.faixaPesoSaudavel(avaliacao.altura);
  if (faixa) linhas.push(['Peso saudável para a sua altura', `${numero(faixa.minimo)} a ${numero(faixa.maximo)} kg`, 'IMC entre 18,5 e 24,9']);
  const tmb = calc.tmbMifflin(avaliacao.peso, avaliacao.altura, idade, sexo);
  if (tmb) linhas.push(['Taxa metabólica basal', `${numero(tmb, 0)} kcal/dia`, 'Gasto do corpo em repouso (Mifflin-St Jeor)']);
  const risco = calc.riscoCintura(avaliacao.circunferencia_cintura, sexo);
  if (risco) linhas.push(['Circunferência da cintura', `${numero(avaliacao.circunferencia_cintura)} cm`, risco]);
  const relacao = calc.rcq(avaliacao.circunferencia_cintura, avaliacao.circunferencia_quadril);
  if (relacao) linhas.push(['Relação cintura-quadril', numero(relacao, 2), calc.riscoRcq(relacao, sexo)]);
  return linhas;
}

export function ResumoAcompanhamento() {
  const [dados, setDados] = useState(null);
  const [falhou, setFalhou] = useState(false);

  useEffect(() => {
    let ativo = true;
    // Cada parte é independente: se uma falhar, as outras ainda aparecem.
    Promise.all([
      listarMinhasAvaliacoes().catch(() => null),
      obterMinhaAnamnese().catch(() => null),
      obterMeuPlano().catch(() => null),
      obterMinhaConta().catch(() => null),
    ]).then(([avaliacoes, anamnese, plano, conta]) => {
      if (!ativo) return;
      if (avaliacoes === null && anamnese === null) setFalhou(true);
      setDados({ avaliacoes: avaliacoes || [], anamnese: anamnese?.anamnese || null, totalAnamneses: anamnese?.total || 0, plano, conta });
    });
    return () => { ativo = false; };
  }, []);

  if (!dados && !falhou) return <section className="panel"><Loading>Carregando seu acompanhamento…</Loading></section>;
  if (falhou) return <section className="panel"><p className="form-message error">Não foi possível carregar seu acompanhamento agora. Recarregue a página.</p></section>;

  const { avaliacoes, anamnese, totalAnamneses, plano, conta } = dados;
  if (avaliacoes.length === 0 && !anamnese && !plano) {
    return (
      <section className="panel">
        <EmptyState title="Ainda não há informações disponíveis">
          Quando seu profissional fizer a primeira consulta (avaliação ou anamnese), as informações e as datas aparecerão aqui.
        </EmptyState>
      </section>
    );
  }

  const ultima = avaliacoes[0];
  const registros = [
    ...avaliacoes.map((a, i) => ({
      data: a.data,
      titulo: i === avaliacoes.length - 1 ? 'Primeira consulta · avaliação corporal' : 'Consulta · avaliação corporal',
      detalhe: [a.peso && `${numero(a.peso)} kg`, a.imc && `IMC ${numero(a.imc)}`, a.percentual_gordura && `${numero(a.percentual_gordura)}% de gordura`].filter(Boolean).join(' · '),
    })),
    ...(anamnese ? [{ data: anamnese.data, titulo: 'Anamnese nutricional', detalhe: totalAnamneses > 1 ? `Atualizada (${totalAnamneses} registros)` : 'Histórico de saúde e hábitos' }] : []),
    ...(plano ? [{ data: plano.data_inicio, titulo: 'Início do plano alimentar', detalhe: plano.nome_plano }] : []),
  ].filter((r) => r.data).sort((a, b) => (a.data < b.data ? 1 : -1));

  const calculos = ultima ? calculosDa(ultima, conta) : [];
  const preenchidos = anamnese ? CAMPOS_ANAMNESE.filter(([campo]) => anamnese[campo]) : [];

  return (
    <>
      <section className="panel resumo-panel">
        <div className="panel-head">
          <h3>Suas consultas e registros</h3>
          {ultima && <span className="date">Última consulta: {formatarData(ultima.data)}</span>}
        </div>
        <ol className="linha-tempo">
          {registros.map((r, i) => (
            <li key={`${r.titulo}-${r.data}-${i}`}>
              <span className="linha-tempo-data">{formatarData(r.data)}</span>
              <div>
                <strong>{r.titulo}</strong>
                {r.detalhe && <span className="linha-tempo-detalhe">{r.detalhe}</span>}
              </div>
            </li>
          ))}
        </ol>
      </section>

      {ultima && (
        <div className="resumo-grade">
          <section className="panel resumo-panel">
            <div className="panel-head"><h3>Última avaliação</h3><span className="date">{formatarData(ultima.data)}</span></div>
            <dl className="resumo-medidas">
              {MEDIDAS.filter(([campo]) => ultima[campo] != null).map(([campo, rotulo, unidade]) => (
                <div key={campo}><dt>{rotulo}</dt><dd>{numero(ultima[campo])}{unidade && ` ${unidade}`}</dd></div>
              ))}
            </dl>
          </section>
          <section className="panel resumo-panel">
            <div className="panel-head"><h3>Seus cálculos</h3><span className="date">Base: {formatarData(ultima.data)}</span></div>
            {calculos.length === 0
              ? <p className="resumo-vazio">Ainda não há dados suficientes para os cálculos.</p>
              : (
                <ul className="resumo-calculos">
                  {calculos.map(([rotulo, valor, nota]) => (
                    <li key={rotulo}><span>{rotulo}</span><strong>{valor}</strong>{nota && <em>{nota}</em>}</li>
                  ))}
                </ul>
              )}
            <p className="resumo-nota">Estimativas a partir das suas medidas. Quem interpreta e orienta é o seu nutricionista.</p>
          </section>
        </div>
      )}

      {anamnese && (
        <section className="panel resumo-panel">
          <div className="panel-head"><h3>Sua anamnese</h3><span className="date">{formatarData(anamnese.data)}</span></div>
          {preenchidos.length === 0
            ? <p className="resumo-vazio">A anamnese foi registrada sem detalhes visíveis para você.</p>
            : (
              <dl className="resumo-anamnese">
                {preenchidos.map(([campo, rotulo]) => <div key={campo}><dt>{rotulo}</dt><dd>{anamnese[campo]}</dd></div>)}
              </dl>
            )}
        </section>
      )}
    </>
  );
}
