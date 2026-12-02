-- MIGRACAO INCREMENTAL 005: libera CPFs de contas apagadas direto no banco.
-- Quando um cliente ou nutricionista e apagado na mao (DELETE FROM cliente ...), a linha dele em
-- cpf_registro continua la e o site responde "CPF ja cadastrado". Este script remove so essas
-- linhas orfas; contas existentes nao sao tocadas. Pode ser executado quantas vezes quiser.
-- (A API tambem libera um CPF orfao sozinha no proximo cadastro com ele.)

-- 1) Conferir antes: CPFs registrados cuja conta nao existe mais.
SELECT r.`cpf`, r.`tipo_usuario`, r.`id_usuario`
FROM `cpf_registro` r
LEFT JOIN `cliente` c ON r.`tipo_usuario` = 'cliente' AND c.`id_cliente` = r.`id_usuario`
LEFT JOIN `nutricionista` n ON r.`tipo_usuario` = 'nutricionista' AND n.`id_nutricionista` = r.`id_usuario`
WHERE c.`id_cliente` IS NULL AND n.`id_nutricionista` IS NULL;

-- 2) Apagar as linhas orfas.
DELETE r FROM `cpf_registro` r
LEFT JOIN `cliente` c ON r.`tipo_usuario` = 'cliente' AND c.`id_cliente` = r.`id_usuario`
LEFT JOIN `nutricionista` n ON r.`tipo_usuario` = 'nutricionista' AND n.`id_nutricionista` = r.`id_usuario`
WHERE c.`id_cliente` IS NULL AND n.`id_nutricionista` IS NULL;
