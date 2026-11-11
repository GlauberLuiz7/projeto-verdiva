-- MIGRACAO INCREMENTAL 002: foto do avatar e meta diaria de agua.
-- Para bancos que JA EXISTEM (producao). Faz somente adicoes: nao altera nem remove
-- tabelas ou registros. Pode ser executada mais de uma vez (CREATE TABLE IF NOT EXISTS).
--
-- NUNCA importe o verdiva.sql completo em producao: ele tem DROP TABLE e apaga os dados.
--
-- Como executar (MySQL Workbench): abra uma conexao com o banco de producao, selecione o
-- schema da Verdiva, abra este arquivo e execute tudo (raio). Pelo terminal:
--   mysql -h <host> -u <usuario> -p <banco> < backend/sql/002_foto_perfil_e_meta_hidratacao.sql
-- Depois confira com: python scripts/verificar_banco.py

-- Foto do avatar (cliente ou nutricionista). Referencia polimorfica: sem FK de proposito.
CREATE TABLE IF NOT EXISTS `foto_perfil` (
  `tipo_usuario` enum('cliente','nutricionista') NOT NULL,
  `id_usuario` int NOT NULL,
  `imagem` mediumblob NOT NULL,
  `atualizado_em` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`tipo_usuario`,`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Meta diaria de agua do cliente, definida pelo profissional (uma por cliente).
-- atualizado_em e gravado pela API em UTC.
CREATE TABLE IF NOT EXISTS `meta_hidratacao` (
  `id_cliente` int NOT NULL,
  `litros` decimal(4,2) NOT NULL,
  `id_nutricionista` int NOT NULL,
  `atualizado_em` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_cliente`),
  CONSTRAINT `fk_meta_hidratacao_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
