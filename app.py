CREATE TABLE IF NOT EXISTS operadores (
    id_operador TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    centro_custo TEXT NOT NULL DEFAULT 'NÃO DEFINIDO'
);

CREATE TABLE IF NOT EXISTS controle_epis (
    id_entrega SERIAL PRIMARY KEY,
    id_operador TEXT NOT NULL REFERENCES operadores(id_operador),
    tipo_epi TEXT NOT NULL,
    ca_numero TEXT,
    data_entrega TEXT NOT NULL,
    status TEXT NOT NULL,
    observacao TEXT
);

CREATE TABLE IF NOT EXISTS apontamentos (
    id_apontamento SERIAL PRIMARY KEY,
    id_operador TEXT NOT NULL REFERENCES operadores(id_operador),
    processo TEXT NOT NULL
);

INSERT INTO operadores (id_operador, nome, centro_custo) VALUES
    ('OP01', 'RICHARD SILVA', 'SOLDAGEM'),
    ('OP02', 'ANA COSTA', 'MONTAGEM GERAL'),
    ('OP03', 'BRUNO ALVES', 'PINTURA')
ON CONFLICT (id_operador) DO NOTHING;

INSERT INTO controle_epis (id_operador, tipo_epi, ca_numero, data_entrega, status, observacao) VALUES
    ('OP01', 'Máscara de Solda', '12345', '2026-06-20', 'Entregue', '[MÁSCARA DE SOLDA OBRIGATÓRIO] Atendimento inicial'),
    ('OP02', 'Óculos de Proteção', '67890', '2026-06-21', 'Solicitado', '[ÓCULOS DE PROTEÇÃO OBRIGATÓRIO] Novo colaborador'),
    ('OP03', 'Bota de Segurança com Biqueira', '11223', '2026-06-22', 'Entregue', '[BOTA OBRIGATÓRIA] Substituição por desgaste');
