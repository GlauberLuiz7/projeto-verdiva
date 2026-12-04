-- MIGRACAO INCREMENTAL 008: foto da refeicao registrada por IA, para o nutricionista avaliar.
-- Cria a tabela foto_refeicao (uma foto JPEG por refeicao). So e gravada quando o cliente deixa
-- marcada a caixa "Enviar esta foto ao meu nutricionista" (Politica de Privacidade 2026-12-v3).
-- Apagar a refeicao (ou o cliente, pela 006) apaga a foto: ON DELETE CASCADE.
-- Nenhum dado existente e alterado. Pode ser executada de novo (IF NOT EXISTS).
-- RODE ANTES do push que publica a foto para o nutricionista: sem esta tabela, o diario responde 503.

CREATE TABLE IF NOT EXISTS `foto_refeicao` (
  `id_refeicao` int NOT NULL,
  `imagem` mediumblob NOT NULL,
  `criado_em` datetime NOT NULL,
  PRIMARY KEY (`id_refeicao`),
  CONSTRAINT `fk_foto_refeicao_refeicao` FOREIGN KEY (`id_refeicao`) REFERENCES `refeicao` (`id_refeicao`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
