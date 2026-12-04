-- MySQL dump 10.13  Distrib 8.0.46, for Win64 (x86_64)
--
-- Host: localhost    Database: verdiva
-- ------------------------------------------------------
-- Server version	8.0.46
--
-- ALTERACOES FEITAS DIRETO NESTE ARQUIVO APOS O DUMP DE 2026-10-12:
--   * cliente.senha e nutricionista.senha (hash de senha usado pelo backend)
--   * nutricionista.tipo_profissional ('estudante' | 'nutricionista') e crn opcional
--     (estudante nao tem CRN); crn UNICO (varios NULL sao permitidos)
--   * 4 FKs para alimento(id_alimento): alimento_nutriente, item_plano_alimentar,
--     item_refeicao e alimento_identificado
--   * tabela consentimento_lgpd (registro do aceite no cadastro)
--   * tabela auth_password_reset_code (codigos de recuperacao de senha, so o hash)
--   * tabela vinculo_cliente_codigo (cliente autoriza um profissional por codigo no e-mail)
--   * tabela medida_caseira (ex.: 1 colher de sopa = 25 g) e id_medida_caseira nos itens de plano e refeicao
--   * alimento.id_nutricionista e alimento.referencia (alimento cadastrado por profissional);
--     alimento unico por (id_fonte, codigo_fonte). Dados da TACO: scripts/importar_taco.py
--   * tabela foto_perfil (foto do avatar de cliente e nutricionista, JPEG pequeno)
--   * tabela meta_hidratacao (meta diaria de agua do cliente, definida pelo profissional)
--   * tabela cpf_registro (um CPF por pessoa: cliente OU profissional; ver sql/003_cpf_registro.sql)
--   * tabela alimento_preparo (modo de preparo do alimento proprio; ver sql/004_alimento_preparo.sql)
--   * tabela cadastro_codigo_email (codigo/PIN do e-mail que confirma o cadastro; ver sql/007_cadastro_codigo_email.sql)
--   * tabela foto_refeicao (foto da refeicao por IA que o cliente enviou ao nutricionista; ver sql/008_foto_refeicao.sql)
--   * tabela plano_meta_nutricional (metas de kcal e macronutrientes do plano; ver sql/009_plano_meta_nutricional.sql)
--   * tabela sequencia_id (contador de IDs por tabela, so cresce; ver sql/010_sequencia_id.sql)
--   PARA BANCO JA EXISTENTE use as migracoes incrementais sql/002_*.sql, 003, 004, 006, 007, 008, 009 e 010.
-- ATENCAO: este arquivo tem DROP TABLE: importar APAGA os dados das tabelas.

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `acompanhamento_nutricional`
--

DROP TABLE IF EXISTS `acompanhamento_nutricional`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `acompanhamento_nutricional` (
  `id_acompanhamento` int NOT NULL AUTO_INCREMENT,
  `id_cliente` int NOT NULL,
  `id_nutricionista` int NOT NULL,
  `data_acompanhamento` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `evolucao` text,
  `dificuldades` text,
  `observacoes` text,
  PRIMARY KEY (`id_acompanhamento`),
  KEY `fk_acomp_cliente` (`id_cliente`),
  KEY `fk_acomp_nutricionista` (`id_nutricionista`),
  CONSTRAINT `fk_acomp_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_acomp_nutricionista` FOREIGN KEY (`id_nutricionista`) REFERENCES `nutricionista` (`id_nutricionista`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `acompanhamento_nutricional`
--

LOCK TABLES `acompanhamento_nutricional` WRITE;
/*!40000 ALTER TABLE `acompanhamento_nutricional` DISABLE KEYS */;
/*!40000 ALTER TABLE `acompanhamento_nutricional` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `alimento`
--

DROP TABLE IF EXISTS `alimento`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `alimento` (
  `id_alimento` int NOT NULL AUTO_INCREMENT,
  `tipo_alimento` varchar(50) NOT NULL,
  `nome_alimento` varchar(150) NOT NULL,
  `id_fonte` int DEFAULT NULL,
  `codigo_fonte` varchar(50) DEFAULT NULL,
  `estado_preparo` varchar(100) DEFAULT NULL,
  `id_nutricionista` int DEFAULT NULL,
  `referencia` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`id_alimento`),
  UNIQUE KEY `uq_alimento_fonte_codigo` (`id_fonte`,`codigo_fonte`),
  KEY `fk_alimento_fonte` (`id_fonte`),
  KEY `fk_alimento_nutricionista` (`id_nutricionista`),
  CONSTRAINT `fk_alimento_fonte` FOREIGN KEY (`id_fonte`) REFERENCES `fonte_alimento` (`id_fonte`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_alimento_nutricionista` FOREIGN KEY (`id_nutricionista`) REFERENCES `nutricionista` (`id_nutricionista`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `alimento`
--

LOCK TABLES `alimento` WRITE;
/*!40000 ALTER TABLE `alimento` DISABLE KEYS */;
/*!40000 ALTER TABLE `alimento` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `alimento_identificado`
--

DROP TABLE IF EXISTS `alimento_identificado`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `alimento_identificado` (
  `id_identificacao` int NOT NULL AUTO_INCREMENT,
  `id_analise` int NOT NULL,
  `id_alimento` int NOT NULL,
  `quantidade_estimada` decimal(10,2) DEFAULT NULL,
  `unidade_medida` varchar(20) NOT NULL DEFAULT 'g',
  `confianca_identificacao` decimal(5,2) DEFAULT NULL,
  `status_confirmacao` enum('PENDENTE','CONFIRMADO','REJEITADO') NOT NULL DEFAULT 'PENDENTE',
  `data_identificacao` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_identificacao`),
  KEY `fk_identificado_analise` (`id_analise`),
  KEY `fk_identificado_alimento` (`id_alimento`),
  CONSTRAINT `fk_identificado_alimento` FOREIGN KEY (`id_alimento`) REFERENCES `alimento` (`id_alimento`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_identificado_analise` FOREIGN KEY (`id_analise`) REFERENCES `analise_foto_refeicao` (`id_analise`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_confianca_identificacao` CHECK (((`confianca_identificacao` is null) or (`confianca_identificacao` between 0 and 100))),
  CONSTRAINT `chk_quantidade_estimada` CHECK (((`quantidade_estimada` is null) or (`quantidade_estimada` > 0)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `alimento_identificado`
--

LOCK TABLES `alimento_identificado` WRITE;
/*!40000 ALTER TABLE `alimento_identificado` DISABLE KEYS */;
/*!40000 ALTER TABLE `alimento_identificado` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `alimento_nutriente`
--

DROP TABLE IF EXISTS `alimento_nutriente`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `alimento_nutriente` (
  `id_alimento` int NOT NULL,
  `id_nutriente` int NOT NULL,
  `quantidade` decimal(12,5) DEFAULT NULL,
  `base_quantidade_g` decimal(10,2) NOT NULL DEFAULT '100.00',
  PRIMARY KEY (`id_alimento`,`id_nutriente`),
  KEY `fk_an_nutriente` (`id_nutriente`),
  CONSTRAINT `fk_an_alimento` FOREIGN KEY (`id_alimento`) REFERENCES `alimento` (`id_alimento`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_an_nutriente` FOREIGN KEY (`id_nutriente`) REFERENCES `nutriente` (`id_nutriente`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `alimento_nutriente`
--

LOCK TABLES `alimento_nutriente` WRITE;
/*!40000 ALTER TABLE `alimento_nutriente` DISABLE KEYS */;
/*!40000 ALTER TABLE `alimento_nutriente` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `alimento_preparo`
--

DROP TABLE IF EXISTS `alimento_preparo`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `alimento_preparo` (
  `id_alimento` int NOT NULL,
  `modo_preparo` text NOT NULL,
  PRIMARY KEY (`id_alimento`),
  CONSTRAINT `fk_alimento_preparo_alimento` FOREIGN KEY (`id_alimento`) REFERENCES `alimento` (`id_alimento`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `alimento_preparo`
--

LOCK TABLES `alimento_preparo` WRITE;
/*!40000 ALTER TABLE `alimento_preparo` DISABLE KEYS */;
/*!40000 ALTER TABLE `alimento_preparo` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `analise_foto_refeicao`
--

DROP TABLE IF EXISTS `analise_foto_refeicao`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `analise_foto_refeicao` (
  `id_analise` int NOT NULL AUTO_INCREMENT,
  `id_refeicao` int NOT NULL,
  `caminho_imagem` varchar(500) NOT NULL,
  `status_analise` enum('PENDENTE','PROCESSANDO','CONCLUIDA','ERRO') NOT NULL DEFAULT 'PENDENTE',
  `resultado_analise` json DEFAULT NULL,
  `confianca_analise` decimal(5,2) DEFAULT NULL,
  `data_envio` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `data_conclusao` datetime DEFAULT NULL,
  PRIMARY KEY (`id_analise`),
  KEY `fk_analise_refeicao` (`id_refeicao`),
  CONSTRAINT `fk_analise_refeicao` FOREIGN KEY (`id_refeicao`) REFERENCES `refeicao` (`id_refeicao`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_confianca_analise` CHECK (((`confianca_analise` is null) or (`confianca_analise` between 0 and 100)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `analise_foto_refeicao`
--

LOCK TABLES `analise_foto_refeicao` WRITE;
/*!40000 ALTER TABLE `analise_foto_refeicao` DISABLE KEYS */;
/*!40000 ALTER TABLE `analise_foto_refeicao` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `anamnese_nutricional`
--

DROP TABLE IF EXISTS `anamnese_nutricional`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `anamnese_nutricional` (
  `id_anamnese` int NOT NULL AUTO_INCREMENT,
  `id_cliente` int NOT NULL,
  `id_nutricionista` int NOT NULL,
  `data_anamnese` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `historico_saude` text,
  `medicamentos` text,
  `historico_alimentar` text,
  `rotina_alimentar` text,
  `consumo_agua` text,
  `qualidade_sono` text,
  `funcionamento_intestinal` text,
  `observacoes` text,
  PRIMARY KEY (`id_anamnese`),
  KEY `fk_anamnese_cliente` (`id_cliente`),
  KEY `fk_anamnese_nutricionista` (`id_nutricionista`),
  CONSTRAINT `fk_anamnese_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_anamnese_nutricionista` FOREIGN KEY (`id_nutricionista`) REFERENCES `nutricionista` (`id_nutricionista`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `anamnese_nutricional`
--

LOCK TABLES `anamnese_nutricional` WRITE;
/*!40000 ALTER TABLE `anamnese_nutricional` DISABLE KEYS */;
/*!40000 ALTER TABLE `anamnese_nutricional` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `auth_password_reset_code`
--

DROP TABLE IF EXISTS `auth_password_reset_code`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `auth_password_reset_code` (
  `id_reset` bigint NOT NULL AUTO_INCREMENT,
  `tipo_usuario` enum('cliente','nutricionista') NOT NULL,
  `id_usuario` int NOT NULL,
  `codigo_hash` varchar(255) NOT NULL,
  `tentativas` smallint unsigned NOT NULL DEFAULT '0',
  `criado_em` datetime NOT NULL,
  `expira_em` datetime NOT NULL,
  `usado_em` datetime DEFAULT NULL,
  PRIMARY KEY (`id_reset`),
  KEY `ix_auth_reset_usuario_data` (`tipo_usuario`,`id_usuario`,`criado_em`),
  KEY `ix_auth_reset_expiracao` (`expira_em`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `auth_password_reset_code`
--

LOCK TABLES `auth_password_reset_code` WRITE;
/*!40000 ALTER TABLE `auth_password_reset_code` DISABLE KEYS */;
/*!40000 ALTER TABLE `auth_password_reset_code` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `avaliacao_nutricional`
--

DROP TABLE IF EXISTS `avaliacao_nutricional`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `avaliacao_nutricional` (
  `id_avaliacao` int NOT NULL AUTO_INCREMENT,
  `id_cliente` int NOT NULL,
  `id_nutricionista` int NOT NULL,
  `data_avaliacao` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `peso` decimal(6,2) DEFAULT NULL,
  `altura` decimal(5,2) DEFAULT NULL,
  `observacoes` text,
  PRIMARY KEY (`id_avaliacao`),
  KEY `fk_avaliacao_cliente` (`id_cliente`),
  KEY `fk_avaliacao_nutricionista` (`id_nutricionista`),
  CONSTRAINT `fk_avaliacao_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_avaliacao_nutricionista` FOREIGN KEY (`id_nutricionista`) REFERENCES `nutricionista` (`id_nutricionista`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `avaliacao_nutricional`
--

LOCK TABLES `avaliacao_nutricional` WRITE;
/*!40000 ALTER TABLE `avaliacao_nutricional` DISABLE KEYS */;
/*!40000 ALTER TABLE `avaliacao_nutricional` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `cadastro_codigo_email`
--

DROP TABLE IF EXISTS `cadastro_codigo_email`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `cadastro_codigo_email` (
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `cadastro_codigo_email`
--

LOCK TABLES `cadastro_codigo_email` WRITE;
/*!40000 ALTER TABLE `cadastro_codigo_email` DISABLE KEYS */;
/*!40000 ALTER TABLE `cadastro_codigo_email` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `cliente`
--

DROP TABLE IF EXISTS `cliente`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `cliente` (
  `id_cliente` int NOT NULL AUTO_INCREMENT,
  `nome` varchar(100) NOT NULL,
  `cpf` varchar(11) NOT NULL,
  `data_nascimento` date NOT NULL,
  `telefone` varchar(14) NOT NULL,
  `email` varchar(255) NOT NULL,
  `id_nutricionista` int DEFAULT NULL,
  `sexo` varchar(10) NOT NULL,
  `atividade` varchar(3) NOT NULL,
  `senha` varchar(255) NOT NULL,
  PRIMARY KEY (`id_cliente`),
  UNIQUE KEY `cpf` (`cpf`),
  UNIQUE KEY `email` (`email`),
  KEY `id_nutricionista` (`id_nutricionista`),
  CONSTRAINT `cliente_ibfk_1` FOREIGN KEY (`id_nutricionista`) REFERENCES `nutricionista` (`id_nutricionista`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `cliente`
--

LOCK TABLES `cliente` WRITE;
/*!40000 ALTER TABLE `cliente` DISABLE KEYS */;
/*!40000 ALTER TABLE `cliente` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `consentimento_lgpd`
--

DROP TABLE IF EXISTS `consentimento_lgpd`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `consentimento_lgpd` (
  `id_consentimento` int NOT NULL AUTO_INCREMENT,
  `tipo_usuario` enum('cliente','nutricionista') NOT NULL,
  `id_usuario` int NOT NULL,
  `versao_termos` varchar(20) NOT NULL,
  `aceito_em` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_consentimento`),
  KEY `ix_consentimento_usuario` (`tipo_usuario`,`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `consentimento_lgpd`
--

LOCK TABLES `consentimento_lgpd` WRITE;
/*!40000 ALTER TABLE `consentimento_lgpd` DISABLE KEYS */;
/*!40000 ALTER TABLE `consentimento_lgpd` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `consulta`
--

DROP TABLE IF EXISTS `consulta`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `consulta` (
  `id_consulta` int NOT NULL AUTO_INCREMENT,
  `id_cliente` int NOT NULL,
  `id_nutricionista` int NOT NULL,
  `data_hora` datetime NOT NULL,
  `duracao_minutos` int DEFAULT '60',
  `status_consulta` enum('AGENDADA','REALIZADA','CANCELADA','FALTOU') NOT NULL DEFAULT 'AGENDADA',
  `motivo` text,
  `observacoes` text,
  `data_criacao` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_consulta`),
  KEY `fk_consulta_cliente` (`id_cliente`),
  KEY `fk_consulta_nutricionista` (`id_nutricionista`),
  CONSTRAINT `fk_consulta_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_consulta_nutricionista` FOREIGN KEY (`id_nutricionista`) REFERENCES `nutricionista` (`id_nutricionista`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_duracao_consulta` CHECK ((`duracao_minutos` > 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `consulta`
--

LOCK TABLES `consulta` WRITE;
/*!40000 ALTER TABLE `consulta` DISABLE KEYS */;
/*!40000 ALTER TABLE `consulta` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `cpf_registro`
--

DROP TABLE IF EXISTS `cpf_registro`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `cpf_registro` (
  `cpf` varchar(11) NOT NULL,
  `tipo_usuario` enum('cliente','nutricionista') NOT NULL,
  `id_usuario` int NOT NULL,
  PRIMARY KEY (`cpf`),
  UNIQUE KEY `uq_cpf_registro_usuario` (`tipo_usuario`,`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `cpf_registro`
--

LOCK TABLES `cpf_registro` WRITE;
/*!40000 ALTER TABLE `cpf_registro` DISABLE KEYS */;
/*!40000 ALTER TABLE `cpf_registro` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `fonte_alimento`
--

DROP TABLE IF EXISTS `fonte_alimento`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `fonte_alimento` (
  `id_fonte` int NOT NULL AUTO_INCREMENT,
  `nome_fonte` varchar(50) NOT NULL,
  `versao` varchar(50) DEFAULT NULL,
  `url_origem` varchar(500) DEFAULT NULL,
  `data_importacao` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_fonte`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `fonte_alimento`
--

LOCK TABLES `fonte_alimento` WRITE;
/*!40000 ALTER TABLE `fonte_alimento` DISABLE KEYS */;
/*!40000 ALTER TABLE `fonte_alimento` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `foto_perfil`
--

DROP TABLE IF EXISTS `foto_perfil`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `foto_perfil` (
  `tipo_usuario` enum('cliente','nutricionista') NOT NULL,
  `id_usuario` int NOT NULL,
  `imagem` mediumblob NOT NULL,
  `atualizado_em` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`tipo_usuario`,`id_usuario`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `foto_perfil`
--

LOCK TABLES `foto_perfil` WRITE;
/*!40000 ALTER TABLE `foto_perfil` DISABLE KEYS */;
/*!40000 ALTER TABLE `foto_perfil` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `foto_refeicao`
--

DROP TABLE IF EXISTS `foto_refeicao`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `foto_refeicao` (
  `id_refeicao` int NOT NULL,
  `imagem` mediumblob NOT NULL,
  `criado_em` datetime NOT NULL,
  PRIMARY KEY (`id_refeicao`),
  CONSTRAINT `fk_foto_refeicao_refeicao` FOREIGN KEY (`id_refeicao`) REFERENCES `refeicao` (`id_refeicao`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `foto_refeicao`
--

LOCK TABLES `foto_refeicao` WRITE;
/*!40000 ALTER TABLE `foto_refeicao` DISABLE KEYS */;
/*!40000 ALTER TABLE `foto_refeicao` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `historico_alimentar`
--

DROP TABLE IF EXISTS `historico_alimentar`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `historico_alimentar` (
  `id_historico` int NOT NULL AUTO_INCREMENT,
  `id_cliente` int NOT NULL,
  `data_referencia` date NOT NULL,
  `observacoes` text,
  `data_registro` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_historico`),
  UNIQUE KEY `uq_historico_cliente_data` (`id_cliente`,`data_referencia`),
  CONSTRAINT `fk_historico_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `historico_alimentar`
--

LOCK TABLES `historico_alimentar` WRITE;
/*!40000 ALTER TABLE `historico_alimentar` DISABLE KEYS */;
/*!40000 ALTER TABLE `historico_alimentar` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `historico_plano_alimentar`
--

DROP TABLE IF EXISTS `historico_plano_alimentar`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `historico_plano_alimentar` (
  `id_historico_plano` int NOT NULL AUTO_INCREMENT,
  `id_plano` int NOT NULL,
  `id_nutricionista` int NOT NULL,
  `tipo_alteracao` enum('CRIACAO','EDICAO','ATIVACAO','CONCLUSAO','CANCELAMENTO') NOT NULL,
  `descricao` text,
  `data_alteracao` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_historico_plano`),
  KEY `fk_historico_plano` (`id_plano`),
  KEY `fk_historico_plano_nutricionista` (`id_nutricionista`),
  CONSTRAINT `fk_historico_plano` FOREIGN KEY (`id_plano`) REFERENCES `plano_alimentar` (`id_plano`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_historico_plano_nutricionista` FOREIGN KEY (`id_nutricionista`) REFERENCES `nutricionista` (`id_nutricionista`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `historico_plano_alimentar`
--

LOCK TABLES `historico_plano_alimentar` WRITE;
/*!40000 ALTER TABLE `historico_plano_alimentar` DISABLE KEYS */;
/*!40000 ALTER TABLE `historico_plano_alimentar` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `item_plano_alimentar`
--

DROP TABLE IF EXISTS `item_plano_alimentar`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `item_plano_alimentar` (
  `id_item_plano` int NOT NULL AUTO_INCREMENT,
  `id_plano` int NOT NULL,
  `id_alimento` int NOT NULL,
  `nome_refeicao` varchar(50) NOT NULL,
  `quantidade` decimal(10,2) NOT NULL,
  `unidade_medida` varchar(20) NOT NULL DEFAULT 'g',
  `id_medida_caseira` int DEFAULT NULL,
  `horario` time DEFAULT NULL,
  `orientacao` text,
  PRIMARY KEY (`id_item_plano`),
  KEY `fk_item_plano` (`id_plano`),
  KEY `fk_item_plano_alimento` (`id_alimento`),
  KEY `fk_item_plano_medida` (`id_medida_caseira`),
  CONSTRAINT `fk_item_plano_alimento` FOREIGN KEY (`id_alimento`) REFERENCES `alimento` (`id_alimento`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_item_plano_medida` FOREIGN KEY (`id_medida_caseira`) REFERENCES `medida_caseira` (`id_medida_caseira`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_item_plano` FOREIGN KEY (`id_plano`) REFERENCES `plano_alimentar` (`id_plano`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_item_plano_quantidade` CHECK ((`quantidade` > 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `item_plano_alimentar`
--

LOCK TABLES `item_plano_alimentar` WRITE;
/*!40000 ALTER TABLE `item_plano_alimentar` DISABLE KEYS */;
/*!40000 ALTER TABLE `item_plano_alimentar` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `item_refeicao`
--

DROP TABLE IF EXISTS `item_refeicao`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `item_refeicao` (
  `id_item_refeicao` int NOT NULL AUTO_INCREMENT,
  `id_refeicao` int NOT NULL,
  `id_alimento` int NOT NULL,
  `quantidade` decimal(10,2) NOT NULL,
  `unidade_medida` varchar(20) NOT NULL DEFAULT 'g',
  `id_medida_caseira` int DEFAULT NULL,
  `observacoes` text,
  PRIMARY KEY (`id_item_refeicao`),
  KEY `fk_item_refeicao_refeicao` (`id_refeicao`),
  KEY `fk_item_refeicao_alimento` (`id_alimento`),
  KEY `fk_item_refeicao_medida` (`id_medida_caseira`),
  CONSTRAINT `fk_item_refeicao_alimento` FOREIGN KEY (`id_alimento`) REFERENCES `alimento` (`id_alimento`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_item_refeicao_medida` FOREIGN KEY (`id_medida_caseira`) REFERENCES `medida_caseira` (`id_medida_caseira`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_item_refeicao_refeicao` FOREIGN KEY (`id_refeicao`) REFERENCES `refeicao` (`id_refeicao`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_item_quantidade` CHECK ((`quantidade` > 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `item_refeicao`
--

LOCK TABLES `item_refeicao` WRITE;
/*!40000 ALTER TABLE `item_refeicao` DISABLE KEYS */;
/*!40000 ALTER TABLE `item_refeicao` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `medida_caseira`
--

DROP TABLE IF EXISTS `medida_caseira`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `medida_caseira` (
  `id_medida_caseira` int NOT NULL AUTO_INCREMENT,
  `id_alimento` int NOT NULL,
  `descricao` varchar(100) NOT NULL,
  `quantidade_g` decimal(10,2) NOT NULL,
  `id_nutricionista` int DEFAULT NULL,
  `data_criacao` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_medida_caseira`),
  UNIQUE KEY `uq_medida_alimento_descricao` (`id_alimento`,`descricao`),
  KEY `fk_medida_caseira_nutricionista` (`id_nutricionista`),
  CONSTRAINT `fk_medida_caseira_alimento` FOREIGN KEY (`id_alimento`) REFERENCES `alimento` (`id_alimento`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_medida_caseira_nutricionista` FOREIGN KEY (`id_nutricionista`) REFERENCES `nutricionista` (`id_nutricionista`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `chk_medida_caseira_g` CHECK ((`quantidade_g` > 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `medida_caseira`
--

LOCK TABLES `medida_caseira` WRITE;
/*!40000 ALTER TABLE `medida_caseira` DISABLE KEYS */;
/*!40000 ALTER TABLE `medida_caseira` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `medida_corporal`
--

DROP TABLE IF EXISTS `medida_corporal`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `medida_corporal` (
  `id_medida` int NOT NULL AUTO_INCREMENT,
  `id_avaliacao` int NOT NULL,
  `circunferencia_cintura` decimal(6,2) DEFAULT NULL,
  `circunferencia_abdominal` decimal(6,2) DEFAULT NULL,
  `circunferencia_quadril` decimal(6,2) DEFAULT NULL,
  `circunferencia_braco` decimal(6,2) DEFAULT NULL,
  `percentual_gordura` decimal(5,2) DEFAULT NULL,
  `massa_magra` decimal(6,2) DEFAULT NULL,
  `observacoes` text,
  PRIMARY KEY (`id_medida`),
  KEY `fk_medida_avaliacao` (`id_avaliacao`),
  CONSTRAINT `fk_medida_avaliacao` FOREIGN KEY (`id_avaliacao`) REFERENCES `avaliacao_nutricional` (`id_avaliacao`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `medida_corporal`
--

LOCK TABLES `medida_corporal` WRITE;
/*!40000 ALTER TABLE `medida_corporal` DISABLE KEYS */;
/*!40000 ALTER TABLE `medida_corporal` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `meta_hidratacao`
--

DROP TABLE IF EXISTS `meta_hidratacao`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `meta_hidratacao` (
  `id_cliente` int NOT NULL,
  `litros` decimal(4,2) NOT NULL,
  `id_nutricionista` int NOT NULL,
  `atualizado_em` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_cliente`),
  CONSTRAINT `fk_meta_hidratacao_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `meta_hidratacao`
--

LOCK TABLES `meta_hidratacao` WRITE;
/*!40000 ALTER TABLE `meta_hidratacao` DISABLE KEYS */;
/*!40000 ALTER TABLE `meta_hidratacao` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `nutricionista`
--

DROP TABLE IF EXISTS `nutricionista`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `nutricionista` (
  `id_nutricionista` int NOT NULL AUTO_INCREMENT,
  `nome` varchar(100) NOT NULL,
  `cpf` varchar(11) NOT NULL,
  `crn` varchar(20) DEFAULT NULL,
  `tipo_profissional` enum('estudante','nutricionista') NOT NULL DEFAULT 'nutricionista',
  `data_nascimento` date NOT NULL,
  `telefone` varchar(14) NOT NULL,
  `email` varchar(255) NOT NULL,
  `senha` varchar(255) NOT NULL,
  PRIMARY KEY (`id_nutricionista`),
  UNIQUE KEY `cpf` (`cpf`),
  UNIQUE KEY `email` (`email`),
  UNIQUE KEY `uq_nutricionista_crn` (`crn`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `nutricionista`
--

LOCK TABLES `nutricionista` WRITE;
/*!40000 ALTER TABLE `nutricionista` DISABLE KEYS */;
/*!40000 ALTER TABLE `nutricionista` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `nutriente`
--

DROP TABLE IF EXISTS `nutriente`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `nutriente` (
  `id_nutriente` int NOT NULL AUTO_INCREMENT,
  `nome_nutriente` varchar(100) NOT NULL,
  `unidade_medida` varchar(20) NOT NULL,
  `categoria` varchar(50) DEFAULT NULL,
  PRIMARY KEY (`id_nutriente`),
  UNIQUE KEY `nome_nutriente` (`nome_nutriente`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `nutriente`
--

LOCK TABLES `nutriente` WRITE;
/*!40000 ALTER TABLE `nutriente` DISABLE KEYS */;
/*!40000 ALTER TABLE `nutriente` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `objetivo_nutricional`
--

DROP TABLE IF EXISTS `objetivo_nutricional`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `objetivo_nutricional` (
  `id_objetivo` int NOT NULL AUTO_INCREMENT,
  `id_cliente` int NOT NULL,
  `tipo_objetivo` enum('PERDA_DE_PESO','GANHO_DE_PESO','GANHO_DE_MASSA_MAGRA','REEDUCACAO_ALIMENTAR','MANUTENCAO','OUTRO') NOT NULL,
  `descricao` text,
  `data_inicio` date NOT NULL,
  `data_fim` date DEFAULT NULL,
  `status_objetivo` enum('ATIVO','CONCLUIDO','CANCELADO') NOT NULL DEFAULT 'ATIVO',
  `data_registro` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_objetivo`),
  KEY `fk_objetivo_cliente` (`id_cliente`),
  CONSTRAINT `fk_objetivo_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_periodo_objetivo` CHECK (((`data_fim` is null) or (`data_fim` >= `data_inicio`)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `objetivo_nutricional`
--

LOCK TABLES `objetivo_nutricional` WRITE;
/*!40000 ALTER TABLE `objetivo_nutricional` DISABLE KEYS */;
/*!40000 ALTER TABLE `objetivo_nutricional` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `plano_alimentar`
--

DROP TABLE IF EXISTS `plano_alimentar`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `plano_alimentar` (
  `id_plano` int NOT NULL AUTO_INCREMENT,
  `id_cliente` int NOT NULL,
  `id_nutricionista` int NOT NULL,
  `nome_plano` varchar(100) NOT NULL,
  `data_inicio` date NOT NULL,
  `data_fim` date DEFAULT NULL,
  `objetivo` text,
  `orientacoes` text,
  `status_plano` enum('RASCUNHO','ATIVO','CONCLUIDO','CANCELADO') NOT NULL DEFAULT 'RASCUNHO',
  `data_criacao` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_plano`),
  KEY `fk_plano_cliente` (`id_cliente`),
  KEY `fk_plano_nutricionista` (`id_nutricionista`),
  CONSTRAINT `fk_plano_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_plano_nutricionista` FOREIGN KEY (`id_nutricionista`) REFERENCES `nutricionista` (`id_nutricionista`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_periodo_plano` CHECK (((`data_fim` is null) or (`data_fim` >= `data_inicio`)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `plano_alimentar`
--

LOCK TABLES `plano_alimentar` WRITE;
/*!40000 ALTER TABLE `plano_alimentar` DISABLE KEYS */;
/*!40000 ALTER TABLE `plano_alimentar` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `plano_meta_nutricional`
--

DROP TABLE IF EXISTS `plano_meta_nutricional`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `plano_meta_nutricional` (
  `id_plano` int NOT NULL,
  `calorias` decimal(7,1) DEFAULT NULL,
  `proteinas_g` decimal(6,1) DEFAULT NULL,
  `carboidratos_g` decimal(6,1) DEFAULT NULL,
  `gorduras_g` decimal(6,1) DEFAULT NULL,
  `fibras_g` decimal(6,1) DEFAULT NULL,
  `atualizado_em` datetime NOT NULL,
  PRIMARY KEY (`id_plano`),
  CONSTRAINT `fk_meta_nutricional_plano` FOREIGN KEY (`id_plano`) REFERENCES `plano_alimentar` (`id_plano`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `plano_meta_nutricional`
--

LOCK TABLES `plano_meta_nutricional` WRITE;
/*!40000 ALTER TABLE `plano_meta_nutricional` DISABLE KEYS */;
/*!40000 ALTER TABLE `plano_meta_nutricional` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `sequencia_id`
--

DROP TABLE IF EXISTS `sequencia_id`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `sequencia_id` (
  `tabela` varchar(64) NOT NULL,
  `ultimo_id` bigint NOT NULL DEFAULT '0',
  PRIMARY KEY (`tabela`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `sequencia_id`
--

LOCK TABLES `sequencia_id` WRITE;
/*!40000 ALTER TABLE `sequencia_id` DISABLE KEYS */;
/*!40000 ALTER TABLE `sequencia_id` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `refeicao`
--

DROP TABLE IF EXISTS `refeicao`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `refeicao` (
  `id_refeicao` int NOT NULL AUTO_INCREMENT,
  `id_cliente` int NOT NULL,
  `nome_refeicao` varchar(50) NOT NULL,
  `data_hora` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `observacoes` text,
  PRIMARY KEY (`id_refeicao`),
  KEY `fk_refeicao_cliente` (`id_cliente`),
  CONSTRAINT `fk_refeicao_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `refeicao`
--

LOCK TABLES `refeicao` WRITE;
/*!40000 ALTER TABLE `refeicao` DISABLE KEYS */;
/*!40000 ALTER TABLE `refeicao` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `restricao_alimentar`
--

DROP TABLE IF EXISTS `restricao_alimentar`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `restricao_alimentar` (
  `id_restricao` int NOT NULL AUTO_INCREMENT,
  `id_cliente` int NOT NULL,
  `tipo_restricao` enum('ALERGIA','INTOLERANCIA','RESTRICAO','PREFERENCIA') NOT NULL,
  `descricao` varchar(255) NOT NULL,
  `observacoes` text,
  `data_registro` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `ativo` tinyint(1) NOT NULL DEFAULT '1',
  PRIMARY KEY (`id_restricao`),
  KEY `fk_restricao_cliente` (`id_cliente`),
  CONSTRAINT `fk_restricao_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `restricao_alimentar`
--

LOCK TABLES `restricao_alimentar` WRITE;
/*!40000 ALTER TABLE `restricao_alimentar` DISABLE KEYS */;
/*!40000 ALTER TABLE `restricao_alimentar` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `resumo_nutricional_refeicao`
--

DROP TABLE IF EXISTS `resumo_nutricional_refeicao`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `resumo_nutricional_refeicao` (
  `id_resumo` int NOT NULL AUTO_INCREMENT,
  `id_refeicao` int NOT NULL,
  `calorias` decimal(10,2) NOT NULL DEFAULT '0.00',
  `proteinas_g` decimal(10,2) NOT NULL DEFAULT '0.00',
  `carboidratos_g` decimal(10,2) NOT NULL DEFAULT '0.00',
  `gorduras_g` decimal(10,2) NOT NULL DEFAULT '0.00',
  `fibras_g` decimal(10,2) NOT NULL DEFAULT '0.00',
  `origem_calculo` enum('MANUAL','BANCO_ALIMENTOS','INTELIGENCIA_ARTIFICIAL') NOT NULL DEFAULT 'BANCO_ALIMENTOS',
  `data_calculo` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_resumo`),
  KEY `fk_resumo_refeicao` (`id_refeicao`),
  CONSTRAINT `fk_resumo_refeicao` FOREIGN KEY (`id_refeicao`) REFERENCES `refeicao` (`id_refeicao`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_resumo_valores` CHECK (((`calorias` >= 0) and (`proteinas_g` >= 0) and (`carboidratos_g` >= 0) and (`gorduras_g` >= 0) and (`fibras_g` >= 0)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `resumo_nutricional_refeicao`
--

LOCK TABLES `resumo_nutricional_refeicao` WRITE;
/*!40000 ALTER TABLE `resumo_nutricional_refeicao` DISABLE KEYS */;
/*!40000 ALTER TABLE `resumo_nutricional_refeicao` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `vinculo_cliente_codigo`
--

DROP TABLE IF EXISTS `vinculo_cliente_codigo`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `vinculo_cliente_codigo` (
  `id_vinculo` int NOT NULL AUTO_INCREMENT,
  `id_cliente` int NOT NULL,
  `id_nutricionista` int NOT NULL,
  `codigo_hash` varchar(255) NOT NULL,
  `tentativas` smallint unsigned NOT NULL DEFAULT '0',
  `criado_em` datetime NOT NULL,
  `expira_em` datetime NOT NULL,
  `usado_em` datetime DEFAULT NULL,
  PRIMARY KEY (`id_vinculo`),
  KEY `ix_vinculo_cliente_prof_data` (`id_cliente`,`id_nutricionista`,`criado_em`),
  KEY `fk_vinculo_nutricionista` (`id_nutricionista`),
  CONSTRAINT `fk_vinculo_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `cliente` (`id_cliente`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_vinculo_nutricionista` FOREIGN KEY (`id_nutricionista`) REFERENCES `nutricionista` (`id_nutricionista`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `vinculo_cliente_codigo`
--

LOCK TABLES `vinculo_cliente_codigo` WRITE;
/*!40000 ALTER TABLE `vinculo_cliente_codigo` DISABLE KEYS */;
/*!40000 ALTER TABLE `vinculo_cliente_codigo` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Dumping routines for database 'verdiva'
--
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-10-12 16:20:33
