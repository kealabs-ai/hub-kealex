# Testing strategy

Use isolated DB, synthetic identities and temporary storage. Override DB dependency and assert no shared/production DB access before API tests. Cover tenant/resource ACL, invalid auth, size/content validation, interrupted upload cleanup, metadata/link/list/download, audit and deletion. Mock paid providers. Record exact command and outcome; existing test files do not prove passing behavior.
