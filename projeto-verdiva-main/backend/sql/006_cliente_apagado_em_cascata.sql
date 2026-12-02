-- MIGRACAO INCREMENTAL 006: apagar um cliente apaga tudo o que e dele.
-- O TiDB nao tem TRIGGER. O equivalente e a chave estrangeira com ON DELETE CASCADE: ao rodar
--   DELETE FROM cliente WHERE id_cliente = X;
-- o proprio banco apaga avaliacoes (e medidas), anamneses, planos (itens e historico), refeicoes
-- (itens, resumos, analises de foto), metas de agua, objetivos, restricoes, consultas e acompanhamentos.
-- Tabelas que guardam (tipo_usuario, id_usuario) nao aceitam chave estrangeira; para elas rode o
-- bloco "LIMPEZA" do fim deste arquivo (ou o 005) depois de apagar contas na mao.
-- So altera regras de exclusao; nenhum dado e modificado. Pode ser executada de novo.

ALTER TABLE `acompanhamento_nutricional` DROP FOREIGN KEY `fk_acomp_cliente`;
ALTER TABLE `acompanhamento_nutricional` ADD CONSTRAINT `fk_acomp_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `anamnese_nutricional` DROP FOREIGN KEY `fk_anamnese_cliente`;
ALTER TABLE `anamnese_nutricional` ADD CONSTRAINT `fk_anamnese_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `avaliacao_nutricional` DROP FOREIGN KEY `fk_avaliacao_cliente`;
ALTER TABLE `avaliacao_nutricional` ADD CONSTRAINT `fk_avaliacao_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `consulta` DROP FOREIGN KEY `fk_consulta_cliente`;
ALTER TABLE `consulta` ADD CONSTRAINT `fk_consulta_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `historico_alimentar` DROP FOREIGN KEY `fk_historico_cliente`;
ALTER TABLE `historico_alimentar` ADD CONSTRAINT `fk_historico_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `meta_hidratacao` DROP FOREIGN KEY `fk_meta_hidratacao_cliente`;
ALTER TABLE `meta_hidratacao` ADD CONSTRAINT `fk_meta_hidratacao_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `objetivo_nutricional` DROP FOREIGN KEY `fk_objetivo_cliente`;
ALTER TABLE `objetivo_nutricional` ADD CONSTRAINT `fk_objetivo_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `plano_alimentar` DROP FOREIGN KEY `fk_plano_cliente`;
ALTER TABLE `plano_alimentar` ADD CONSTRAINT `fk_plano_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `refeicao` DROP FOREIGN KEY `fk_refeicao_cliente`;
ALTER TABLE `refeicao` ADD CONSTRAINT `fk_refeicao_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `restricao_alimentar` DROP FOREIGN KEY `fk_restricao_cliente`;
ALTER TABLE `restricao_alimentar` ADD CONSTRAINT `fk_restricao_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `medida_corporal` DROP FOREIGN KEY `fk_medida_avaliacao`;
ALTER TABLE `medida_corporal` ADD CONSTRAINT `fk_medida_avaliacao` FOREIGN KEY (`id_avaliacao`) REFERENCES `avaliacao_nutricional` (`id_avaliacao`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `item_plano_alimentar` DROP FOREIGN KEY `fk_item_plano`;
ALTER TABLE `item_plano_alimentar` ADD CONSTRAINT `fk_item_plano` FOREIGN KEY (`id_plano`) REFERENCES `plano_alimentar` (`id_plano`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `historico_plano_alimentar` DROP FOREIGN KEY `fk_historico_plano`;
ALTER TABLE `historico_plano_alimentar` ADD CONSTRAINT `fk_historico_plano` FOREIGN KEY (`id_plano`) REFERENCES `plano_alimentar` (`id_plano`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `item_refeicao` DROP FOREIGN KEY `fk_item_refeicao_refeicao`;
ALTER TABLE `item_refeicao` ADD CONSTRAINT `fk_item_refeicao_refeicao` FOREIGN KEY (`id_refeicao`) REFERENCES `refeicao` (`id_refeicao`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `resumo_nutricional_refeicao` DROP FOREIGN KEY `fk_resumo_refeicao`;
ALTER TABLE `resumo_nutricional_refeicao` ADD CONSTRAINT `fk_resumo_refeicao` FOREIGN KEY (`id_refeicao`) REFERENCES `refeicao` (`id_refeicao`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `analise_foto_refeicao` DROP FOREIGN KEY `fk_analise_refeicao`;
ALTER TABLE `analise_foto_refeicao` ADD CONSTRAINT `fk_analise_refeicao` FOREIGN KEY (`id_refeicao`) REFERENCES `refeicao` (`id_refeicao`) ON DELETE CASCADE ON UPDATE CASCADE;

ALTER TABLE `alimento_identificado` DROP FOREIGN KEY `fk_identificado_analise`;
ALTER TABLE `alimento_identificado` ADD CONSTRAINT `fk_identificado_analise` FOREIGN KEY (`id_analise`) REFERENCES `analise_foto_refeicao` (`id_analise`) ON DELETE CASCADE ON UPDATE CASCADE;


-- LIMPEZA: registros de contas que nao existem mais (CPF, consentimento LGPD, foto, codigos de senha).
DELETE FROM `cpf_registro` WHERE (`tipo_usuario` = 'cliente' AND `id_usuario` NOT IN (SELECT `id_cliente` FROM `cliente`))
   OR (`tipo_usuario` = 'nutricionista' AND `id_usuario` NOT IN (SELECT `id_nutricionista` FROM `nutricionista`));
DELETE FROM `consentimento_lgpd` WHERE (`tipo_usuario` = 'cliente' AND `id_usuario` NOT IN (SELECT `id_cliente` FROM `cliente`))
   OR (`tipo_usuario` = 'nutricionista' AND `id_usuario` NOT IN (SELECT `id_nutricionista` FROM `nutricionista`));
DELETE FROM `foto_perfil` WHERE (`tipo_usuario` = 'cliente' AND `id_usuario` NOT IN (SELECT `id_cliente` FROM `cliente`))
   OR (`tipo_usuario` = 'nutricionista' AND `id_usuario` NOT IN (SELECT `id_nutricionista` FROM `nutricionista`));
DELETE FROM `auth_password_reset_code` WHERE (`tipo_usuario` = 'cliente' AND `id_usuario` NOT IN (SELECT `id_cliente` FROM `cliente`))
   OR (`tipo_usuario` = 'nutricionista' AND `id_usuario` NOT IN (SELECT `id_nutricionista` FROM `nutricionista`));
