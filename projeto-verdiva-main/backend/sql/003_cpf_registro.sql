-- MIGRACAO INCREMENTAL 003: CPF unico entre cliente e profissional, garantido pelo banco.
-- Para bancos que JA EXISTEM (producao). Faz somente adicoes: cria a tabela cpf_registro e
-- copia para ela os CPFs que ja existem. Nao altera nem remove nenhuma conta.
-- Pode ser executada mais de uma vez: a tabela usa IF NOT EXISTS e as copias pulam o que ja existe.
--
-- IMPORTANTE: execute ANTES de publicar a versao da API que usa cpf_registro. Sem esta tabela,
-- os cadastros novos respondem 503.
-- NUNCA importe o verdiva.sql completo em producao: ele tem DROP TABLE e apaga os dados.
--
-- Como executar (MySQL Workbench): selecione o schema da Verdiva, abra este arquivo e execute tudo.
-- Pelo terminal:
--   mysql -h <host> -u <usuario> -p <banco> < backend/sql/003_cpf_registro.sql
-- Depois confira com: python scripts/verificar_banco.py

-- O CPF e a chave primaria: o banco recusa o mesmo CPF duas vezes, mesmo com dois cadastros
-- simultaneos. Cada conta (tipo + id) tem no maximo um CPF registrado.
CREATE TABLE IF NOT EXISTS `cpf_registro` (
  `cpf` varchar(11) NOT NULL,
  `tipo_usuario` enum('cliente','nutricionista') NOT NULL,
  `id_usuario` int NOT NULL,
  PRIMARY KEY (`cpf`),
  UNIQUE KEY `uq_cpf_registro_usuario` (`tipo_usuario`,`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Copia os CPFs ja cadastrados (profissionais primeiro, depois clientes).
-- Linhas ja presentes sao puladas, entao repetir a migracao nao duplica nada.
INSERT INTO `cpf_registro` (`cpf`, `tipo_usuario`, `id_usuario`)
SELECT n.`cpf`, 'nutricionista', n.`id_nutricionista`
FROM `nutricionista` n
WHERE NOT EXISTS (SELECT 1 FROM `cpf_registro` r WHERE r.`cpf` = n.`cpf`)
  AND NOT EXISTS (SELECT 1 FROM `cpf_registro` r WHERE r.`tipo_usuario` = 'nutricionista' AND r.`id_usuario` = n.`id_nutricionista`);

INSERT INTO `cpf_registro` (`cpf`, `tipo_usuario`, `id_usuario`)
SELECT c.`cpf`, 'cliente', c.`id_cliente`
FROM `cliente` c
WHERE NOT EXISTS (SELECT 1 FROM `cpf_registro` r WHERE r.`cpf` = c.`cpf`)
  AND NOT EXISTS (SELECT 1 FROM `cpf_registro` r WHERE r.`tipo_usuario` = 'cliente' AND r.`id_usuario` = c.`id_cliente`);

-- Conferencia: CPFs que ja estavam repetidos entre cliente e profissional ANTES desta regra.
-- Essas contas continuam funcionando; so a conta de cliente fica fora do registro.
-- Se a consulta abaixo devolver linhas, decida com os titulares qual CPF corrigir.
SELECT c.`cpf`, c.`id_cliente`, n.`id_nutricionista`
FROM `cliente` c
JOIN `nutricionista` n ON n.`cpf` = c.`cpf`;
