-- MIGRACAO 012: limite de tentativas de login erradas (5 por e-mail / 20 por IP em 15 min -> 15 min bloqueado).
-- Uma linha por e-mail ou IP com falhas recentes; a chave e um hash sha256 (nao guarda o e-mail nem o IP).
-- So acrescenta; pode rodar de novo. Sem esta tabela o login continua funcionando, mas sem limite.

CREATE TABLE IF NOT EXISTS `bloqueio_login` (
  `chave` varchar(80) NOT NULL,
  `falhas` int NOT NULL DEFAULT '0',
  `primeira_falha` datetime NOT NULL,
  `bloqueado_ate` datetime DEFAULT NULL,
  PRIMARY KEY (`chave`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
