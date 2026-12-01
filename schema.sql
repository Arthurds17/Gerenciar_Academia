-- ============================================================================
-- IronPulse Academy - Gerenciador de Academia
-- Script de criação do banco de dados MySQL e carga inicial de dados (Seed)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS academia_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE academia_db;

-- ----------------------------------------------------------------------------
-- 1. Tabela de Usuários (Autenticação e Controle de Acesso)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS usuarios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    senha_hash VARCHAR(128) NOT NULL,
    nome_completo VARCHAR(120) NOT NULL,
    perfil ENUM('admin', 'recepcao', 'instrutor') NOT NULL DEFAULT 'recepcao',
    ativo TINYINT(1) NOT NULL DEFAULT 1,
    criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 2. Tabela de Planos
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS planos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(80) NOT NULL UNIQUE,
    duracao_dias INT NOT NULL DEFAULT 30,
    valor_mensal DECIMAL(10, 2) NOT NULL,
    descricao VARCHAR(255) NOT NULL DEFAULT '',
    ativo TINYINT(1) NOT NULL DEFAULT 1,
    criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 3. Tabela de Instrutores
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS instrutores (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(120) NOT NULL,
    cpf VARCHAR(14) NOT NULL UNIQUE,
    especialidade VARCHAR(80) NOT NULL,
    cref VARCHAR(30) NOT NULL DEFAULT '',
    telefone VARCHAR(20) NOT NULL DEFAULT '',
    email VARCHAR(120) NOT NULL DEFAULT '',
    turno VARCHAR(30) NOT NULL DEFAULT 'Integral',
    ativo TINYINT(1) NOT NULL DEFAULT 1,
    criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 4. Tabela de Alunos
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alunos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(120) NOT NULL,
    cpf VARCHAR(14) NOT NULL UNIQUE,
    data_nascimento DATE NULL,
    telefone VARCHAR(20) NOT NULL DEFAULT '',
    email VARCHAR(120) NOT NULL DEFAULT '',
    plano_id INT NULL,
    instrutor_id INT NULL,
    data_matricula DATE NOT NULL,
    status ENUM('Ativo', 'Inativo', 'Suspenso') NOT NULL DEFAULT 'Ativo',
    peso_kg DECIMAL(5, 2) NULL,
    altura_cm DECIMAL(5, 2) NULL,
    objetivo VARCHAR(80) NOT NULL DEFAULT 'Hipertrofia',
    observacoes TEXT,
    criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_alunos_nome (nome),
    INDEX idx_alunos_status (status),
    CONSTRAINT fk_alunos_plano FOREIGN KEY (plano_id)
        REFERENCES planos(id) ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_alunos_instrutor FOREIGN KEY (instrutor_id)
        REFERENCES instrutores(id) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 5. Tabela de Pagamentos / Mensalidades
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pagamentos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    aluno_id INT NOT NULL,
    plano_id INT NULL,
    competencia CHAR(7) NOT NULL,
    valor DECIMAL(10, 2) NOT NULL,
    data_vencimento DATE NOT NULL,
    data_pagamento DATE NULL,
    forma_pagamento VARCHAR(30) NOT NULL DEFAULT 'PIX',
    status ENUM('Pago', 'Pendente', 'Atrasado') NOT NULL DEFAULT 'Pendente',
    observacoes VARCHAR(255) NOT NULL DEFAULT '',
    criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_pagamentos_competencia (competencia),
    INDEX idx_pagamentos_status (status),
    CONSTRAINT fk_pagamentos_aluno FOREIGN KEY (aluno_id)
        REFERENCES alunos(id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_pagamentos_plano FOREIGN KEY (plano_id)
        REFERENCES planos(id) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 6. Tabela de Fichas de Treino
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS treinos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    aluno_id INT NOT NULL,
    instrutor_id INT NULL,
    nome_ficha VARCHAR(120) NOT NULL,
    objetivo VARCHAR(80) NOT NULL DEFAULT 'Hipertrofia',
    divisao VARCHAR(40) NOT NULL DEFAULT 'ABC',
    dias_semana VARCHAR(80) NOT NULL DEFAULT 'Seg / Qua / Sex',
    exercicios TEXT NOT NULL,
    ativo TINYINT(1) NOT NULL DEFAULT 1,
    criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_treinos_aluno FOREIGN KEY (aluno_id)
        REFERENCES alunos(id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_treinos_instrutor FOREIGN KEY (instrutor_id)
        REFERENCES instrutores(id) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 7. Tabela de Frequência / Check-in
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS frequencia (
    id INT AUTO_INCREMENT PRIMARY KEY,
    aluno_id INT NOT NULL,
    data_hora DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    observacao VARCHAR(150) NOT NULL DEFAULT '',
    INDEX idx_frequencia_data (data_hora),
    CONSTRAINT fk_frequencia_aluno FOREIGN KEY (aluno_id)
        REFERENCES alunos(id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================================
-- Dados Iniciais (Seed) - Idempotente via INSERT IGNORE
-- Credenciais padrão:
--   admin    / admin123
--   recepcao / 123456
-- ============================================================================

INSERT IGNORE INTO usuarios (id, username, senha_hash, nome_completo, perfil, ativo) VALUES
(1, 'admin', 'a1b2c3d4e5f60718293a4b5c6d7e8f90$44138abc921d1c95bb573a09516cd4c82e8271fc3d9604b7c5f7f1bf26b6292d', 'Administrador IronPulse', 'admin', 1),
(2, 'recepcao', '0f1e2d3c4b5a69788796a5b4c3d2e1f0$626a46dc30793431a3c832f3de59d9ff5052fef2aa10f220a193358d7b74753f', 'Atendente Recepção', 'recepcao', 1);

INSERT IGNORE INTO planos (id, nome, duracao_dias, valor_mensal, descricao, ativo) VALUES
(1, 'Mensal Musculação', 30, 119.90, 'Acesso livre à área de musculação e cardio.', 1),
(2, 'Trimestral Plus', 90, 104.90, 'Musculação + aulas coletivas e avaliação física.', 1),
(3, 'Semestral Performance', 180, 94.90, 'Acesso completo + acompanhamento quinzenal de ficha.', 1),
(4, 'Anual VIP Black', 365, 84.90, 'Acesso irrestrito, todas as modalidades e convidado 2x/mês.', 1);

INSERT IGNORE INTO instrutores (id, nome, cpf, especialidade, cref, telefone, email, turno, ativo) VALUES
(1, 'Lucas Almeida', '101.234.567-03', 'Musculação', 'CREF 045120-G/SP', '(11) 99123-4501', 'lucas.almeida@ironpulse.com', 'Manhã', 1),
(2, 'Camila Ferreira', '102.469.134-95', 'Treinamento Funcional', 'CREF 052811-G/SP', '(11) 99234-5602', 'camila.ferreira@ironpulse.com', 'Tarde', 1),
(3, 'Rafael Souza', '103.703.701-47', 'Cross Training', 'CREF 061390-G/SP', '(11) 99345-6703', 'rafael.souza@ironpulse.com', 'Noite', 1),
(4, 'Juliana Costa', '104.938.268-40', 'Pilates / Mobilidade', 'CREF 070244-G/SP', '(11) 99456-7804', 'juliana.costa@ironpulse.com', 'Integral', 1);

INSERT IGNORE INTO alunos (id, nome, cpf, data_nascimento, telefone, email, plano_id, instrutor_id, data_matricula, status, peso_kg, altura_cm, objetivo, observacoes) VALUES
(1, 'Gabriel Henrique Silva', '106.172.835-83', '1999-04-15', '(11) 98111-2201', 'gabriel.silva@email.com', 4, 1, DATE_SUB(CURDATE(), INTERVAL 180 DAY), 'Ativo', 78.5, 177.0, 'Hipertrofia', 'Treina no período da manhã.'),
(2, 'Mariana Oliveira Santos', '107.407.402-53', '2001-08-22', '(11) 98222-3302', 'mariana.santos@email.com', 2, 2, DATE_SUB(CURDATE(), INTERVAL 140 DAY), 'Ativo', 62.0, 165.0, 'Emagrecimento', 'Foco em funcional e cardio.'),
(3, 'Pedro Augusto Lima', '108.641.969-38', '1995-11-03', '(11) 98333-4403', 'pedro.lima@email.com', 3, 1, DATE_SUB(CURDATE(), INTERVAL 120 DAY), 'Ativo', 86.2, 181.0, 'Força / Performance', 'Sem restrições médicas.'),
(4, 'Ana Beatriz Rocha', '109.876.536-28', '2002-02-19', '(11) 98444-5504', 'ana.rocha@email.com', 1, 4, DATE_SUB(CURDATE(), INTERVAL 90 DAY), 'Ativo', 58.4, 163.0, 'Condicionamento', 'Aulas de mobilidade às terças.'),
(5, 'Thiago Mendes Pereira', '111.111.103-01', '1997-06-11', '(11) 98555-6605', 'thiago.pereira@email.com', 4, 3, DATE_SUB(CURDATE(), INTERVAL 150 DAY), 'Ativo', 82.0, 178.0, 'Hipertrofia', 'Cross training 3x/semana.'),
(6, 'Larissa Martins Costa', '112.345.670-40', '2000-09-28', '(11) 98666-7706', 'larissa.costa@email.com', 2, 2, DATE_SUB(CURDATE(), INTERVAL 75 DAY), 'Ativo', 64.5, 168.0, 'Saúde e Bem-Estar', 'Prefere treinos pela tarde.'),
(7, 'Bruno Carvalho Dias', '113.580.237-86', '1994-12-07', '(11) 98777-8807', 'bruno.dias@email.com', 1, 1, DATE_SUB(CURDATE(), INTERVAL 60 DAY), 'Ativo', 91.0, 179.0, 'Emagrecimento', 'Acompanhamento nutricional externo.'),
(8, 'Fernanda Ribeiro Gomes', '114.814.804-30', '1998-03-30', '(11) 98888-9908', 'fernanda.gomes@email.com', 3, 4, DATE_SUB(CURDATE(), INTERVAL 110 DAY), 'Ativo', 60.2, 166.0, 'Hipertrofia', 'Lesão prévia leve no ombro esquerdo.'),
(9, 'Matheus Cardoso Nunes', '116.049.371-57', '2003-05-14', '(11) 98999-1009', 'matheus.nunes@email.com', 1, 3, DATE_SUB(CURDATE(), INTERVAL 45 DAY), 'Suspenso', 73.0, 175.0, 'Condicionamento', 'Aguardando regularização de mensalidade.'),
(10, 'Beatriz Duarte Alves', '117.283.938-76', '1996-07-09', '(11) 98000-1110', 'beatriz.alves@email.com', 4, 2, DATE_SUB(CURDATE(), INTERVAL 160 DAY), 'Ativo', 56.8, 160.0, 'Saúde e Bem-Estar', 'Frequência regular pela manhã.'),
(11, 'Rodrigo Barbosa Teixeira', '118.518.505-46', '1992-01-25', '(11) 98112-2211', 'rodrigo.teixeira@email.com', 2, 1, DATE_SUB(CURDATE(), INTERVAL 85 DAY), 'Inativo', 88.0, 182.0, 'Emagrecimento', 'Trancou matrícula temporariamente.'),
(12, 'Isabela Monteiro Lopes', '119.753.072-08', '2001-10-17', '(11) 98223-3312', 'isabela.lopes@email.com', 3, 3, DATE_SUB(CURDATE(), INTERVAL 35 DAY), 'Ativo', 61.5, 167.0, 'Hipertrofia', 'Treino focado em membros inferiores.');

INSERT IGNORE INTO pagamentos (id, aluno_id, plano_id, competencia, valor, data_vencimento, data_pagamento, forma_pagamento, status, observacoes) VALUES
-- Mês -3
(1, 1, 4, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 3 MONTH), '%Y-%m'), 84.90, DATE_SUB(CURDATE(), INTERVAL 95 DAY), DATE_SUB(CURDATE(), INTERVAL 96 DAY), 'Cartão de Crédito', 'Pago', 'Mensalidade quitada'),
(2, 2, 2, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 3 MONTH), '%Y-%m'), 104.90, DATE_SUB(CURDATE(), INTERVAL 94 DAY), DATE_SUB(CURDATE(), INTERVAL 94 DAY), 'PIX', 'Pago', 'Pagamento via QR Code'),
(3, 3, 3, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 3 MONTH), '%Y-%m'), 94.90, DATE_SUB(CURDATE(), INTERVAL 92 DAY), DATE_SUB(CURDATE(), INTERVAL 91 DAY), 'Cartão de Débito', 'Pago', ''),
(4, 5, 4, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 3 MONTH), '%Y-%m'), 84.90, DATE_SUB(CURDATE(), INTERVAL 90 DAY), DATE_SUB(CURDATE(), INTERVAL 90 DAY), 'PIX', 'Pago', ''),
-- Mês -2
(5, 1, 4, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 MONTH), '%Y-%m'), 84.90, DATE_SUB(CURDATE(), INTERVAL 65 DAY), DATE_SUB(CURDATE(), INTERVAL 65 DAY), 'Cartão de Crédito', 'Pago', ''),
(6, 2, 2, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 MONTH), '%Y-%m'), 104.90, DATE_SUB(CURDATE(), INTERVAL 64 DAY), DATE_SUB(CURDATE(), INTERVAL 63 DAY), 'PIX', 'Pago', ''),
(7, 3, 3, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 MONTH), '%Y-%m'), 94.90, DATE_SUB(CURDATE(), INTERVAL 62 DAY), DATE_SUB(CURDATE(), INTERVAL 62 DAY), 'PIX', 'Pago', ''),
(8, 4, 1, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 MONTH), '%Y-%m'), 119.90, DATE_SUB(CURDATE(), INTERVAL 61 DAY), DATE_SUB(CURDATE(), INTERVAL 60 DAY), 'Dinheiro', 'Pago', ''),
(9, 7, 1, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 MONTH), '%Y-%m'), 119.90, DATE_SUB(CURDATE(), INTERVAL 60 DAY), DATE_SUB(CURDATE(), INTERVAL 59 DAY), 'PIX', 'Pago', ''),
-- Mês -1
(10, 1, 4, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m'), 84.90, DATE_SUB(CURDATE(), INTERVAL 35 DAY), DATE_SUB(CURDATE(), INTERVAL 36 DAY), 'Cartão de Crédito', 'Pago', ''),
(11, 2, 2, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m'), 104.90, DATE_SUB(CURDATE(), INTERVAL 34 DAY), DATE_SUB(CURDATE(), INTERVAL 34 DAY), 'PIX', 'Pago', ''),
(12, 5, 4, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m'), 84.90, DATE_SUB(CURDATE(), INTERVAL 32 DAY), DATE_SUB(CURDATE(), INTERVAL 31 DAY), 'PIX', 'Pago', ''),
(13, 6, 2, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m'), 104.90, DATE_SUB(CURDATE(), INTERVAL 31 DAY), DATE_SUB(CURDATE(), INTERVAL 30 DAY), 'Cartão de Débito', 'Pago', ''),
(14, 8, 3, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m'), 94.90, DATE_SUB(CURDATE(), INTERVAL 30 DAY), DATE_SUB(CURDATE(), INTERVAL 29 DAY), 'PIX', 'Pago', ''),
(15, 9, 1, DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m'), 119.90, DATE_SUB(CURDATE(), INTERVAL 28 DAY), NULL, 'Boleto', 'Atrasado', 'Cobrança enviada via WhatsApp'),
-- Mês atual
(16, 1, 4, DATE_FORMAT(CURDATE(), '%Y-%m'), 84.90, DATE_SUB(CURDATE(), INTERVAL 5 DAY), DATE_SUB(CURDATE(), INTERVAL 6 DAY), 'Cartão de Crédito', 'Pago', 'Recorrência mensal'),
(17, 2, 2, DATE_FORMAT(CURDATE(), '%Y-%m'), 104.90, DATE_SUB(CURDATE(), INTERVAL 4 DAY), DATE_SUB(CURDATE(), INTERVAL 4 DAY), 'PIX', 'Pago', ''),
(18, 3, 3, DATE_FORMAT(CURDATE(), '%Y-%m'), 94.90, DATE_SUB(CURDATE(), INTERVAL 3 DAY), DATE_SUB(CURDATE(), INTERVAL 3 DAY), 'PIX', 'Pago', ''),
(19, 4, 1, DATE_FORMAT(CURDATE(), '%Y-%m'), 119.90, DATE_ADD(CURDATE(), INTERVAL 5 DAY), NULL, 'PIX', 'Pendente', 'Vence em 5 dias'),
(20, 5, 4, DATE_FORMAT(CURDATE(), '%Y-%m'), 84.90, DATE_SUB(CURDATE(), INTERVAL 2 DAY), DATE_SUB(CURDATE(), INTERVAL 2 DAY), 'Cartão de Débito', 'Pago', ''),
(21, 6, 2, DATE_FORMAT(CURDATE(), '%Y-%m'), 104.90, DATE_ADD(CURDATE(), INTERVAL 7 DAY), NULL, 'Boleto', 'Pendente', ''),
(22, 7, 1, DATE_FORMAT(CURDATE(), '%Y-%m'), 119.90, DATE_SUB(CURDATE(), INTERVAL 7 DAY), NULL, 'PIX', 'Atrasado', 'Aguardando retorno do aluno'),
(23, 10, 4, DATE_FORMAT(CURDATE(), '%Y-%m'), 84.90, DATE_SUB(CURDATE(), INTERVAL 1 DAY), DATE_SUB(CURDATE(), INTERVAL 1 DAY), 'PIX', 'Pago', ''),
(24, 12, 3, DATE_FORMAT(CURDATE(), '%Y-%m'), 94.90, DATE_SUB(CURDATE(), INTERVAL 1 DAY), DATE_SUB(CURDATE(), INTERVAL 1 DAY), 'Cartão de Crédito', 'Pago', '');

INSERT IGNORE INTO treinos (id, aluno_id, instrutor_id, nome_ficha, objetivo, divisao, dias_semana, exercicios, ativo) VALUES
(1, 1, 1, 'Hipertrofia Clássica ABC', 'Hipertrofia', 'ABC', 'Seg / Qua / Sex', 'Treino A (Peito/Tríceps): Supino Reto 4x10, Crucifixo Inclinado 3x12, Tríceps Pulley 4x12.\nTreino B (Costas/Bíceps): Puxada Frontal 4x10, Remada Curvada 4x10, Rosca Direta 3x12.\nTreino C (Pernas/Ombros): Agachamento Livre 4x8, Leg Press 45 4x12, Desenvolvimento 4x10.', 1),
(2, 2, 2, 'Circuito Metabólico Funcional', 'Emagrecimento', 'Funcional / Cardio', 'Ter / Qui / Sáb', '1. Kettlebell Swing 4x15\n2. Agachamento com Salto 4x12\n3. Corda Naval 4x30s\n4. Prancha Isométrica 4x45s\n5. Esteira HIIT 15min.', 1),
(3, 3, 1, 'Força Máxima ABCD', 'Força / Performance', 'ABCD', 'Seg / Ter / Qui / Sex', 'A: Supino 5x5 + Desenvolvimento 4x6.\nB: Levantamento Terra 5x5 + Barra Fixa 4x8.\nC: Agachamento 5x5 + Stiff 4x8.\nD: Acessórios Core e Braços 3x12.', 1),
(4, 4, 4, 'Mobilidade e Base Full Body', 'Condicionamento', 'Full Body', 'Seg / Qua / Sex', '1. Alongamento Dinâmico 10min\n2. Agachamento Taça 3x12\n3. Remada Baixa 3x12\n4. Flexão Inclinada 3x10\n5. Ponte de Glúteo 3x15.', 1),
(5, 5, 3, 'WOD & Hipertrofia Cross', 'Hipertrofia', 'ABC', 'Seg / Qua / Sex / Sáb', 'Bloco Força: Clean & Jerk técnico 4x5 + Thruster 4x10.\nWOD: AMRAP 12min (10 Burpees, 15 Box Jumps, 20 Wall Balls).', 1),
(6, 12, 3, 'Ênfase Inferiores AB', 'Hipertrofia', 'AB', 'Seg / Ter / Qui / Sex', 'Treino A (Inferiores): Agachamento Búlgaro 4x10, Elevação Pélvica 4x12, Cadeira Extensora 4x15.\nTreino B (Superiores): Puxada Neutra 4x12, Desenvolvimento Halteres 3x12, Abdominal Infra 4x15.', 1);

INSERT IGNORE INTO frequencia (id, aluno_id, data_hora, observacao) VALUES
(1, 1, DATE_SUB(NOW(), INTERVAL 6 DAY), 'Check-in matinal'),
(2, 2, DATE_SUB(NOW(), INTERVAL 6 DAY), 'Aula funcional'),
(3, 3, DATE_SUB(NOW(), INTERVAL 6 DAY), 'Treino de força'),
(4, 5, DATE_SUB(NOW(), INTERVAL 6 DAY), 'Cross Training'),
(5, 1, DATE_SUB(NOW(), INTERVAL 5 DAY), 'Musculação'),
(6, 4, DATE_SUB(NOW(), INTERVAL 5 DAY), 'Mobilidade + Full Body'),
(7, 6, DATE_SUB(NOW(), INTERVAL 5 DAY), 'Treino tarde'),
(8, 8, DATE_SUB(NOW(), INTERVAL 5 DAY), 'Superiores'),
(9, 10, DATE_SUB(NOW(), INTERVAL 5 DAY), 'Check-in matinal'),
(10, 2, DATE_SUB(NOW(), INTERVAL 4 DAY), 'Funcional'),
(11, 3, DATE_SUB(NOW(), INTERVAL 4 DAY), 'Musculação'),
(12, 7, DATE_SUB(NOW(), INTERVAL 4 DAY), 'Cardio 40min'),
(13, 12, DATE_SUB(NOW(), INTERVAL 4 DAY), 'Treino A'),
(14, 1, DATE_SUB(NOW(), INTERVAL 3 DAY), 'Treino C'),
(15, 5, DATE_SUB(NOW(), INTERVAL 3 DAY), 'WOD'),
(16, 6, DATE_SUB(NOW(), INTERVAL 3 DAY), 'Musculação'),
(17, 10, DATE_SUB(NOW(), INTERVAL 3 DAY), 'Check-in matinal'),
(18, 12, DATE_SUB(NOW(), INTERVAL 3 DAY), 'Treino B'),
(19, 2, DATE_SUB(NOW(), INTERVAL 2 DAY), 'Funcional'),
(20, 4, DATE_SUB(NOW(), INTERVAL 2 DAY), 'Full Body'),
(21, 8, DATE_SUB(NOW(), INTERVAL 2 DAY), 'Inferiores'),
(22, 1, DATE_SUB(NOW(), INTERVAL 1 DAY), 'Treino A'),
(23, 3, DATE_SUB(NOW(), INTERVAL 1 DAY), 'Treino B'),
(24, 5, DATE_SUB(NOW(), INTERVAL 1 DAY), 'Cross Training'),
(25, 10, DATE_SUB(NOW(), INTERVAL 1 DAY), 'Check-in matinal'),
(26, 12, DATE_SUB(NOW(), INTERVAL 1 DAY), 'Treino A'),
(27, 1, NOW(), 'Treino em andamento'),
(28, 2, NOW(), 'Check-in recepção'),
(29, 6, NOW(), 'Check-in recepção');
