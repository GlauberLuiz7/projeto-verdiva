-- MIGRACAO 013: telefone de outros paises ("+" + codigo do pais + numero, ate 15 digitos = 16 caracteres).
-- So aumenta a coluna de 14 para 16 caracteres; nenhum dado muda. Pode rodar de novo.
-- Os telefones do Brasil continuam guardados como antes (so DDD + numero).

ALTER TABLE `cliente` MODIFY `telefone` varchar(16) NOT NULL;
ALTER TABLE `nutricionista` MODIFY `telefone` varchar(16) NOT NULL;
