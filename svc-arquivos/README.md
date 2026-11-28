# svc-arquivos

Serviço de armazenamento privado de bytes. Exige JWT assinado pelo Kealex, verifica tenant ativo e limita arquivos por MAX_UPLOAD_BYTES (padrão 100 MiB). Cada arquivo recebe UUID opaco, fica no diretório do tenant/usuário e não usa o nome original como caminho.

## API

- POST /v1/lex/arquivos: multipart file; aceita PDF, DOC e DOCX com assinatura inicial correspondente. Opcionalmente aceita process_id, validado no mesmo tenant, e `Idempotency-Key` (1–128 caracteres ASCII seguros), com escopo por tenant e uploader. Repetir a mesma requisição retorna o mesmo arquivo; reutilizar a chave com conteúdo, nome, processo diferente ou arquivo já excluído retorna 409. Sem chave, mantém o comportamento compatível. Persiste metadados, tamanho, SHA-256 e auditoria.
- GET /v1/lex/arquivos: lista arquivos não excluídos do usuário autenticado; filtro opcional process_id.
- GET /v1/lex/arquivos/{id}: baixa como anexo após validar tenant e usuário.
- DELETE /v1/lex/arquivos/{id}: registra auditoria, oculta metadados e remove bytes.

A auditoria registra ator, tenant, recurso, ação e data sem conteúdo documental. O acesso está restrito ao usuário que enviou; compartilhamento com outros membros exige política explícita. O processo é validado por ID e tenant no banco compartilhado, sem FK interserviços.

## Banco e migração

A migration `migrations/create_kealex_file_metadata.sql` ainda não foi aplicada. Não a execute em ambiente compartilhado ou de produção durante esta fase. Para ensaio, siga exclusivamente o procedimento MySQL isolado e descartável em `docs/kealex-2.0/MIGRATION_PLAN.md`; a execução depende dos gates e das evidências ali definidos. Arquivos legados sem registro de metadados continuam acessíveis por ID pelo mesmo usuário, mas não aparecem na listagem. Tabela documentos e endpoints legados seguem inalterados. O frontend da tela Documentos agora usa upload real e persiste o caminho autenticado no campo url_arquivo; arquivos legados externos continuam suportados.

## Verifica??o antimalware

Antes de persistir bytes, o servi?o envia o arquivo tempor?rio ao ClamAV `clamd` configurado por `KEALEX_CLAMD_HOST`, `KEALEX_CLAMD_PORT` (padr?o `3310`) e `KEALEX_CLAMD_TIMEOUT_SECONDS` (padr?o `120`). Host vazio, timeout, erro ou resposta desconhecida bloqueia o upload com HTTP 503; uma detec??o expl?cita ? auditada e rejeitada com HTTP 422. Somente `OK` libera o fluxo, e o arquivo tempor?rio ? removido nos casos bloqueados. Mantenha o daemon em rede privada e n?o publique a porta TCP do `clamd`. A pol?tica de quarentena/reten??o e o provisionamento operacional ainda est?o pendentes; o `.env.example` deixa o host vazio deliberadamente, portanto uploads n?o funcionar?o at? o scanner privado ser configurado.

## Armazenamento e testes

O named volume kealex-uploads é compartilhado entre réplicas apenas no mesmo host; não sincroniza multi-host. Valide ACL, backup, retenção e recuperação antes de adotar outro storage.

A suíte força SQLite e diretório de arquivos temporários. Com dependências instaladas, rode:

    python -m unittest discover -s tests -v

Não use MySQL local/compartilhado para esta suíte.

## Limite do protocolo ClamAV
O scanner rejeita `chunk_size` invalido antes de abrir a conexao: o valor deve ser inteiro positivo e caber no campo unsigned de 32 bits do protocolo INSTREAM. Isso evita enviar o terminador sem bytes quando o tamanho e zero. Os testes usam somente o helper de protocolo local; nao validam daemon ClamAV real.

## Recuperacao de falha ao excluir bytes
O tombstone e o evento `delete` sao persistidos antes de remover o arquivo fisico. Se `unlink` falhar, a API registra `delete_cleanup_failed` e responde HTTP 503 com orientacao para repetir a exclusao. A linha tombstoned mantem a referencia necessaria para a proxima chamada tentar a limpeza novamente; o retry bem-sucedido registra `delete_cleanup`. O teste simula uma falha temporaria de filesystem em SQLite/storage temporarios e verifica o evento, o 503 e a recuperacao. Esta rotina nao substitui a politica aprovada de retencao ou purge.

## Assinatura binaria em leituras parciais
A verificacao do magic number acumula o prefixo entre leituras do `UploadFile`; ela nao assume que cada chamada a `read(CHUNK_SIZE)` retorna o tamanho solicitado. Assinatura incompatível ou incompleta continua sendo rejeitada antes da persistencia. A regressao usa um stream que entrega somente dois bytes por leitura.

## Recuperacao de falha ao confirmar upload
Se o commit de metadados/auditoria falhar depois que os bytes forem movidos para o destino, o servico tenta remove-los. Se essa remocao tambem falhar, grava uma linha tombstoned e `upload_cleanup_failed`, retornando 503 com `detail.code=upload_cleanup_pending` e o `recoveryId` quando o estado de recuperacao foi persistido. Repetir o mesmo upload com a mesma `Idempotency-Key`, conteudo, nome e processo tenta limpar o orfao, registra `upload_cleanup_recovered` e segue com uma nova gravacao. Chave ou conteudo divergente continua em conflito. O teste injeta falha transitoria de commit e de filesystem, valida o tombstone e conclui a recuperacao no retry. Se banco e armazenamento falharem simultaneamente a ponto de impedir persistir o tombstone, `recoveryId` e nulo e a tentativa ainda exige intervencao operacional.

## Integridade no download
Para arquivos com metadados, o servico recalcula tamanho e SHA-256 antes de iniciar o download. Divergencia ou falha de leitura gera auditoria `download_integrity_failed`, resposta HTTP 503 e nenhum conteudo do arquivo. Arquivos legados sem metadados mantem o fluxo owner-scoped sem verificacao de hash. A validacao le todo o arquivo antes de servir; medir o custo no runtime isolado, incluindo arquivos proximos ao limite de 100 MiB. A verificacao local nao comprova integridade no gateway/deploy nem elimina alteracao concorrente do storage entre a verificacao e a abertura do `FileResponse`.

## Retry de upload e disponibilidade do scanner
Depois de validar assinatura e estrutura, o servi�o procura a chave de idempot�ncia antes de consultar o ClamAV. Um replay s� retorna o registro existente quando chave, ator, conte�do, nome e processo coincidem e os bytes persistidos passam pela confer�ncia de tamanho e SHA-256. O replay � auditado sem depender da disponibilidade atual do scanner, pois o conte�do aceito j� foi escaneado. Se os bytes estiverem ausentes ou divergirem, retorna 503 e registra `upload_replay_integrity_failed`. Upload novo e recupera��o de �rf�o ainda passam pelo ClamAV em modo fail-closed. A su�te isolada passou 38/38; n�o validou daemon real nem filesystem de produ��o.

## Restrictive staged upload permissions - 2026-11-27
`svc-arquivos` now creates the temporary staged upload with `os.open(..., 0o600)`, matching the private destination mode and preventing a permissive process umask from making in-flight legal bytes readable by other local users on POSIX. The full isolated service suite passed 39 tests; the POSIX mode assertion was skipped on this Windows host, so Linux permission behavior still needs CI/runtime verification. No shared storage, database, migration or deployment was used.

## Owner-scoped storage directory permissions - 2026-11-27
The private file service now creates each tenant/user storage directory with mode `0700` and reapplies that mode on POSIX when the directory already exists. Staged and final files use `0600`. This limits local directory traversal/listing to the service account on POSIX hosts. The service suite passed 39 tests on Windows; the combined POSIX directory/file mode assertion was skipped, so Linux mode enforcement still requires CI or isolated runtime evidence. No shared volume was inspected or modified; no database, migration or deployment action occurred.

## Permission-test clarification - 2026-11-27
The file-mode regression now runs on Windows as well and verifies that both staging and destination `os.open` calls request `0600`. Its POSIX-only assertions additionally inspect effective file `0600` and owner-directory `0700`; those assertions were not executed on this Windows host. The isolated svc-arquivos suite passed 39/39 with no skipped test after this adjustment. A local WSL probe returned `E_ACCESSDENIED` while enumerating distributions, Docker has no running engine, and no POSIX runtime is available here. Linux effective-mode verification remains open.

## Orphan recovery ID clarification - 2026-11-27
This supersedes the earlier note that `recoveryId` would be null if tombstone persistence failed. The upload handler now always returns the allocated opaque file ID when bytes were moved and cleanup failed, even if database writes remain unavailable. Once the DB is available, the authenticated owner can call `DELETE /v1/lex/arquivos/{recoveryId}`; when no metadata row exists, deletion remains confined to that owner's storage directory and removes the orphan. If a tombstone was persisted, same-key/content retry still performs automatic orphan cleanup. Regression injects persistent commit failure plus one filesystem unlink failure, confirms no tombstone row exists, then confirms owner-scoped DELETE removes the bytes. svc-arquivos suite passed 40/40. No database, migration or deployment was used.
