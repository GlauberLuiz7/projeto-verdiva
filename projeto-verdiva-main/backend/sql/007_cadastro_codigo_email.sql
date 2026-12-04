-- MIGRACAO INCREMENTAL 007: confirmacao do cadastro por codigo (PIN) enviado ao e-mail.
-- Cria a tabela cadastro_codigo_email. Guarda so o HASH do codigo de 6 digitos, preso ao e-mail e
-- ao tipo de conta (a conta ainda nao existe quando o codigo e enviado).
-- Nenhum dado existente e alterado. Pode ser executada de novo (IF NOT EXISTS).
-- RODE ANTES do push que publica o cadastro com codigo: sem esta tabela, ninguem consegue se cadastrar.
-- O comentario /*T![auto_id_cache] ... */ so vale no TiDB (IDs sequenciais); o MySQL o ignora.

CREATE TABLE IF NOT EXISTS `cadastro_codigo_email` (
  `id_codigo` bigint NOT NULL AUTO_INCREMENT,
  `email` varchar(255) NOT NULL,
  `tipo_usuario` enum('cliente','nutricionista') NOT NULL,
  `codigo_hash` varchar(255) NOT NULL,
  `tentativas` smallint unsigned NOT NULL DEFAULT '0',
  `criado_em` datetime NOT NULL,
  `expira_em` datetime NOT NULL,
  `usado_em` datetime DEFAULT NULL,
  PRIMARY KEY (`id_codigo`),
  KEY `ix_cadastro_codigo_email_data` (`email`,`tipo_usuario`,`criado_em`),
  KEY `ix_cadastro_codigo_expiracao` (`expira_em`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci /*T![auto_id_cache] AUTO_ID_CACHE=1 */;
