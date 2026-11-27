-- PostgreSQL: proposta, nao executar sem backup, revisao e saneamento.
-- Primeiro identificar duplicidades; nao apagar automaticamente.
SELECT evento_id, COUNT(*) FROM pagamento GROUP BY evento_id HAVING COUNT(*) > 1;
SELECT * FROM precatorio WHERE numero_processo !~ '^[0-9]{20}$' OR valor_face <= 0;
-- Executar somente depois de resolver os registros inconsistentes.
BEGIN;
ALTER TABLE pagamento ADD CONSTRAINT pagamento_evento_unico UNIQUE (evento_id);
ALTER TABLE pagamento ADD CONSTRAINT pagamento_id_nao_vazio CHECK (btrim(evento_id) <> '');
ALTER TABLE pagamento ADD COLUMN atualizado_em TIMESTAMPTZ;
ALTER TABLE precatorio ADD CONSTRAINT precatorio_cnj_formato CHECK (numero_processo ~ '^[0-9]{20}$');
ALTER TABLE precatorio ADD CONSTRAINT precatorio_face_positivo CHECK (valor_face > 0);
ALTER TABLE precatorio ADD COLUMN apresentado_em DATE;
CREATE TABLE importacao_evento (
    id BIGSERIAL PRIMARY KEY,
    arquivo TEXT NOT NULL,
    registro INTEGER NOT NULL,
    evento_id TEXT,
    recebido_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL CHECK (status IN ('aceito','corrigido','descartado','incerto')),
    motivo TEXT NOT NULL,
    original JSONB NOT NULL
);
COMMIT;
-- Preencher atualizado_em a partir da fonte validada antes de exigir NOT NULL.
-- Importador: em uma transacao, consultar evento_id e comparar payload.
-- INSERT ... ON CONFLICT (evento_id) DO NOTHING evita duplicacao, mas
-- o conflito precisa ser comparado e auditado; nao e autorizacao para ignorar.
-- Nao somar incrementos ao saldo em reexecucoes. Recalcular a partir dos eventos
-- confirmados; estornos e substituicoes exigem regra de negocio confirmada.
