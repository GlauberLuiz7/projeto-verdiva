-- RASCUNHO PARA REVISAO: NAO FOI EXECUTADO.
-- Necessario para logout com revogacao JWT.
-- (A tabela de recuperacao de senha ja entrou no verdiva.sql.)
-- Faz somente adicoes. Nao altera nem remove tabelas existentes.

CREATE TABLE auth_token_blocklist (
    jti CHAR(36) NOT NULL,
    expires_at DATETIME NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (jti),
    INDEX ix_auth_token_blocklist_expires_at (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE auth_user_token_revocation (
    tipo_usuario ENUM('cliente', 'nutricionista') NOT NULL,
    id_usuario INT NOT NULL,
    revogar_antes_de DATETIME NOT NULL,
    PRIMARY KEY (tipo_usuario, id_usuario)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
