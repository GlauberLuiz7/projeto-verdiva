-- MIGRACAO INCREMENTAL 004: modo de preparo dos alimentos proprios do nutricionista.
-- Para bancos que JA EXISTEM (producao). Faz somente adicoes: cria a tabela alimento_preparo.
-- Nao altera a tabela alimento nem nenhum registro. Pode ser executada mais de uma vez.
--
-- Por que uma tabela a parte (e nao uma coluna em alimento): toda busca de alimentos le a tabela
-- alimento; se a coluna faltasse no banco, a busca quebraria para todos. Assim, antes desta
-- migracao, so o modo de preparo fica indisponivel.
--
-- NUNCA importe o verdiva.sql completo em producao: ele tem DROP TABLE e apaga os dados.
--
-- Como executar (MySQL Workbench/Navicat): selecione o schema da Verdiva, abra este arquivo e execute.
-- Pelo terminal:
--   mysql -h <host> -u <usuario> -p <banco> < backend/sql/004_alimento_preparo.sql
-- Depois confira com: python scripts/verificar_banco.py

CREATE TABLE IF NOT EXISTS `alimento_preparo` (
  `id_alimento` int NOT NULL,
  `modo_preparo` text NOT NULL,
  PRIMARY KEY (`id_alimento`),
  CONSTRAINT `fk_alimento_preparo_alimento` FOREIGN KEY (`id_alimento`) REFERENCES `alimento` (`id_alimento`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
