-- MIGRACAO INCREMENTAL 010: contador de IDs por tabela (sequencia_id).
-- A aplicacao numera os registros novos em sequencia (o AUTO_INCREMENT do TiDB Starter pula de 4000 em
-- 4000). Esta tabela guarda o ultimo numero entregue em cada tabela e SO CRESCE: apagar o registro de
-- maior ID nao devolve o numero. Cada tabela ganha sua linha na primeira gravacao (comeca do maior ID).
-- Nenhum dado existente e alterado. Pode ser executada de novo (IF NOT EXISTS).
-- RODE ANTES do push que publica o contador: sem esta tabela, nenhum cadastro novo e gravado (503).

CREATE TABLE IF NOT EXISTS `sequencia_id` (
  `tabela` varchar(64) NOT NULL,
  `ultimo_id` bigint NOT NULL DEFAULT '0',
  PRIMARY KEY (`tabela`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
