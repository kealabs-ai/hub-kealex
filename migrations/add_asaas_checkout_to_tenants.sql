-- Kealex v2.0: stores a hosted Asaas checkout while the payer completes
-- recurring subscription enrollment. Apply only through the approved
-- migration gate; this file is intentionally not executed by application code.
ALTER TABLE tenants
    ADD COLUMN asaas_checkout_id VARCHAR(80) NULL;

CREATE INDEX idx_tenants_asaas_checkout_id
    ON tenants (asaas_checkout_id);
