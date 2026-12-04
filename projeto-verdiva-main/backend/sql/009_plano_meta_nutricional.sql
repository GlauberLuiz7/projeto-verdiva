-- MIGRACAO INCREMENTAL 009: metas nutricionais do plano alimentar (kcal, proteinas, carboidratos,
-- gorduras e fibras por dia), definidas pela nutricionista antes de montar as refeicoes.
-- Cria a tabela plano_meta_nutricional (uma linha por plano, todas as metas opcionais).
-- Apagar o plano (ou o cliente) apaga as metas: ON DELETE CASCADE.
-- Nenhum dado existente e alterado. Pode ser executada de novo (IF NOT EXISTS).
-- RODE ANTES do push que publica as metas: sem esta tabela, a tela de planos responde 503.

CREATE TABLE IF NOT EXISTS `plano_meta_nutricional` (
  `id_plano` int NOT NULL,
  `calorias` decimal(7,1) DEFAULT NULL,
  `proteinas_g` decimal(6,1) DEFAULT NULL,
  `carboidratos_g` decimal(6,1) DEFAULT NULL,
  `gorduras_g` decimal(6,1) DEFAULT NULL,
  `fibras_g` decimal(6,1) DEFAULT NULL,
  `atualizado_em` datetime NOT NULL,
  PRIMARY KEY (`id_plano`),
  CONSTRAINT `fk_meta_nutricional_plano` FOREIGN KEY (`id_plano`) REFERENCES `plano_alimentar` (`id_plano`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
