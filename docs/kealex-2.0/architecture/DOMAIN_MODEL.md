# Domain model — current and target

Current canonical clients are in clientes. processos represents numbered official processes; audit found numero required. documentos metadata is handled by central/document service code while bytes are separate. Activities, deadlines, hearings, billing, analysis conversations and tracked external processes exist as distinct modules; no single case aggregate connects the full journey.

Target LegalCase may exist before CNJ and link multiple existing clients, official processes/procedures, documents, petitions, tasks, deadlines, hearings and financial records. Preserve legacy IDs. Separate office workflow state from official tribunal state.

Store one binary object with opaque ID and tenant scope; metadata references it and a link relation associates allowed client/process/case/petition resources. Cross-tenant links are forbidden. Office-member access to another uploader's file is unresolved and must be decided before R1.
