-- MIGRACAO 011: remove 4 tabelas do modelo original que o site nunca usou (34 -> 30 tabelas).
--   consulta                    (agenda de consultas: o site nao tem agenda; "consulta" = avaliacao)
--   acompanhamento_nutricional  (o acompanhamento e feito por avaliacao, anamnese e diario)
--   objetivo_nutricional        (o objetivo fica no plano alimentar e na anamnese)
--   restricao_alimentar         (alergias e restricoes ficam na anamnese)
-- Nenhuma tabela aponta para elas e nenhum codigo le ou grava nelas. Se um dia forem necessarias,
-- entram de novo por uma migracao nova, com o desenho da funcionalidade.
-- E a unica migracao que APAGA: rode o PASSO 1 antes e so siga se todas as contagens forem 0.

-- PASSO 1: conferir que estao vazias (as 4 contagens devem ser 0).
-- Erro "Table ... doesn't exist" aqui = a migracao ja foi aplicada; nada a fazer.
SELECT 'consulta' AS tabela, COUNT(*) AS linhas FROM `consulta`
UNION ALL SELECT 'acompanhamento_nutricional', COUNT(*) FROM `acompanhamento_nutricional`
UNION ALL SELECT 'objetivo_nutricional', COUNT(*) FROM `objetivo_nutricional`
UNION ALL SELECT 'restricao_alimentar', COUNT(*) FROM `restricao_alimentar`;

-- PASSO 2: apagar (pode rodar de novo: IF EXISTS).
DROP TABLE IF EXISTS `consulta`;
DROP TABLE IF EXISTS `acompanhamento_nutricional`;
DROP TABLE IF EXISTS `objetivo_nutricional`;
DROP TABLE IF EXISTS `restricao_alimentar`;
