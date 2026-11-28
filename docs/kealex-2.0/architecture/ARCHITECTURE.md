# Target architecture

Retain distributed Python/FastAPI backend, central application, domain services, gateway, shared MySQL, Docker Compose and integrations. Make ownership explicit; keep stable HTTP contracts, tenant/resource authorization and vertical feature slices. Apply layers proportionally; do not create services without a cohesion/scaling reason.

Frontend -> API gateway -> central API/legacy routes and identity, clients, processes, document metadata/analysis, file bytes, operations/integrations -> shared MySQL. svc-arquivos also depends on private uploads volume. Current bytes and metadata are separate; R1 must decide the integration contract. This is an observed high-level topology, not finalized ownership. Full Compose/gateway inventory remains open.
