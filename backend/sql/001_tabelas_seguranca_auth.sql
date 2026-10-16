-- RASCUNHO PARA REVISAO: NAO FOI EXECUTADO.
-- Necessario para logout com revogacao JWT e recuperacao segura de senha.
-- Faz somente adicoes. Nao altera nem remove tabelas existentes.

CREATE TABLE auth_token_blocklist (
    jti CHAR(36) NOT NULL,
    expires_at DATETIME NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (jti),
    INDEX ix_auth_token_blocklist_expires_at (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE auth_password_reset_code (
    id_reset BIGINT NOT NULL AUTO_INCREMENT,
    tipo_usuario ENUM('cliente', 'nutricionista') NOT NULL,
    id_usuario INT NOT NULL,
    codigo_hash VARCHAR(255) NOT NULL,
    tentativas SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expira_em DATETIME NOT NULL,
    usado_em DATETIME NULL,
    PRIMARY KEY (id_reset),
    INDEX ix_auth_reset_usuario_data (tipo_usuario, id_usuario, criado_em),
    INDEX ix_auth_reset_expiracao (expira_em)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE auth_user_token_revocation (
    tipo_usuario ENUM('cliente', 'nutricionista') NOT NULL,
    id_usuario INT NOT NULL,
    revogar_antes_de DATETIME NOT NULL,
    PRIMARY KEY (tipo_usuario, id_usuario)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
