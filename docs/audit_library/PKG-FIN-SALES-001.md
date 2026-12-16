# PKG-FIN-SALES-001 — Revenue, Sales and Receivables

**Status:** controlled draft for methodology review. **Languages:** Persian/English identifiers. **Jurisdictions:** Iran and international. **Core framework:** IFRS with local overlays.

## Included content

- 9 process areas; 32 risk IDs (including retired SAL-R027); 32 control IDs (including retired SAL-C027).
- 20 audit procedures; 6 checklists with 172 questions (22 + 30 + 24 + 30 + 36 + 30).
- Suggested many-to-many risk/control links and evidence, testing, assessment and snapshot field definitions.

## Integration design

The application already contains Checklist Center, Template Center, Risk Center, Internal Controls and Planning Center. This package is intended as a common catalog source for those existing workspaces, not a parallel module. The loader is read-only and does not alter the database. A repository/migration must next persist versioned library records, approval workflow, relationships and immutable engagement snapshots using the existing migration chain. Imports must be idempotent and preserve legacy identifiers/history.

## Content governance

- CL01 is marked reconstructed from the approved 22-question structure because its exact verbatim wording was not present in the available implementation context.
- CL02–CL06 are reconstructed from the approved scope and quality requirements. Their complete 150 prompts are included, but must be reconciled with the approved master wording before publication.
- The effective date of Iranian Accounting Standard 43 remains unconfirmed pending an official source; no definitive date is asserted.
- Paragraph-level citations, local adoption dates and sector overlays are publication gates.
- A checklist response, completed test or absence of exceptions does not automatically establish control effectiveness or support an unmodified audit opinion.

## Release sequence

1. Methodology review and paragraph-level source validation.
2. Versioned catalog tables and safe migration through `ensure_schema()`.
3. Idempotent import into the existing Risk, Internal Control and Checklist services.
4. Engagement selection with frozen snapshots; later library edits must never mutate an existing audit file.
5. UI integration through existing centers.
6. Migration, import-idempotency, snapshot-isolation and regression tests.
