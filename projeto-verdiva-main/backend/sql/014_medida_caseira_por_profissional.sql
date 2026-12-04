-- MIGRACAO 014: medida caseira com nome unico por alimento E por profissional.
-- Antes: (id_alimento, descricao) unico para todos, entao se a nutricionista A criava "1 concha" no feijao,
-- o B recebia "ja existe" de uma medida que nem aparece para ele (cada um ve so as suas desde 04/12/2026).
-- Nenhum dado muda. A ordem importa: o indice novo (que comeca por id_alimento) entra antes de o antigo sair,
-- porque a chave estrangeira de id_alimento precisa de um indice.
-- Rodar de novo da erro "Duplicate key name" no 1o comando = ja aplicada; nada a fazer.

ALTER TABLE `medida_caseira` ADD UNIQUE KEY `uq_medida_alimento_descricao_autor` (`id_alimento`,`descricao`,`id_nutricionista`);
ALTER TABLE `medida_caseira` DROP INDEX `uq_medida_alimento_descricao`;
