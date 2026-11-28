# Kealex 2.0 — master plan

## Mission
Incrementally evolve the existing platform while preserving deployed behavior, records, identifiers, integrations and the React/TypeScript frontend. This plan does not declare 2.0 implemented.

## Baseline
Backend HEAD 15f032e (2026-11-25), clean before these documents. Frontend sibling repository kealex uses React, TypeScript and Vite. Backend services use Python 3.12 slim containers, FastAPI, SQLAlchemy 2.0 and MySQL/PyMySQL. Compose declares a central API and domain services; runtime state is unverified. Existing svc-arquivos already handles byte upload/download/delete with JWT and tenant/user paths, but has no metadata association/listing or uniform audit.

## Target
Retain service boundaries; make API and data ownership explicit. Keep shared MySQL and existing identifiers compatible. Use feature/domain responsibilities in current services, tenant/resource authorization, private object storage, audit and tested recovery. Avoid new infrastructure without evidence.

## Releases
- R0: baseline, compatibility, service/API/data/security map, isolated validation environment, Gate 0.
- R1: complete existing document flow: upload, metadata, resource link, list, authorized download, audit and isolated tests; integrate frontend after contract review.
- R2: internal LegalCase without CNJ, compatible links to existing processes/clients, migration rehearsal and domain review.
- Later: attendance/contracts, petition lifecycle, deadlines/hearings, integrations and AI governance behind acceptance gates.

No full rewrite, mass service migration, production deploy, destructive operation or paid provider call in R0. Legal workflow requires human legal review.
