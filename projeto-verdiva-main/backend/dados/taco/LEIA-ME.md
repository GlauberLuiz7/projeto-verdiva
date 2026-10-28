# Dados da TACO usados pela Verdiva

**Fonte:** NÚCLEO DE ESTUDOS E PESQUISAS EM ALIMENTAÇÃO (NEPA/UNICAMP).
*Tabela Brasileira de Composição de Alimentos – TACO*. 4. ed. rev. e ampl. Campinas: NEPA/UNICAMP, 2011.
Disponível em: http://www.nepa.unicamp.br/taco/tabela.php

A publicação permite a reprodução total ou parcial, desde que citada a fonte.

Os CSVs desta pasta são a planilha oficial (`Taco_4a_edicao_2011.xls`) já separada em tabelas pelo projeto
[raulfdm/taco-api](https://github.com/raulfdm/taco-api) (licença MIT), pasta `references/csv`:

| Arquivo | Conteúdo |
|---|---|
| `categories.csv` | as 15 categorias (grupos de alimentos) |
| `food.csv` | os 597 alimentos (número TACO, categoria e nome) |
| `nutrients.csv` | composição centesimal, minerais e vitaminas por 100 g |
| `fatty-acids.csv` | ácidos graxos por 100 g |
| `amino-acids.csv` | aminoácidos por 100 g (só os alimentos analisados) |

Tratamento feito na origem: `Tr` (traço) virou `0`; `NA` e `*` (não aplicável / em reavaliação) ficaram vazios.
Na importação (`scripts/importar_taco.py`), vazio vira "não analisado" (sem valor), e não zero.
