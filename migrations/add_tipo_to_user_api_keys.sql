-- Separa as credenciais pessoais de IA em dois tipos:
--   'provedor': chave da conta no provedor (ex.: Gemini, Groq); model fica vazio e o chat usa o modelo padrao do provedor.
--   'modelo':   chave + modelo especifico usado no chat (comportamento anterior; padrao para linhas existentes).
-- Aplicar antes de publicar o svc-configuracoes com este codigo.
ALTER TABLE user_api_keys
    ADD COLUMN tipo VARCHAR(20) NOT NULL DEFAULT 'modelo' AFTER provider;
