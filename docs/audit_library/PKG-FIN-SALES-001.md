# PKG-FIN-SALES-001 — Revenue, Sales and Receivables

**Status:** controlled draft for methodology review. **Languages:** Persian/English identifiers. **Jurisdictions:** Iran and international. **Core framework:** IFRS with local overlays.

## Included content

- 9 process areas; 32 risk IDs (including retired SAL-R027); 32 control IDs (including retired SAL-C027).
- 20 audit procedures; 6 checklists with 172 questions (22 + 30 + 24 + 30 + 36 + 30).
- Suggested many-to-many risk/control links and evidence, testing, assessment and snapshot field definitions.

## Running the library workspace\n\nUntil the historical desktop view-mixin modules are restored, launch this workspace directly from the repository root with `python main.py --revenue-library`. This mode uses the configured AuditPro SQLite database, supports selecting an existing engagement or creating a new one, installs the package version, attaches selected risks/controls to the engagement, and records immutable engagement snapshots. The default `python main.py` path still targets the legacy full desktop shell and remains blocked by the missing `ui.views` modules.\n\n## Integration design

The application already contains Checklist Center, Template Center, Risk Center, Internal Controls and Planning Center. This package is a common catalog source for those workspaces, not a parallel assessment module. The current feature branch adds versioned package, item, relationship and engagement-snapshot tables through `ensure_schema()`. Package payloads are content-hashed and immutable; a content change requires a new package version. Risk definitions are bridged idempotently into the existing reusable `risk_catalog`; checklist templates and their questions are imported into the existing versioned checklist-template catalog as drafts. Selected risks can be attached through `RiskCatalogService`, while selected controls are created in the existing project-scoped `internal_controls` center and linked through `PlanningIntegrationService` and its many-to-many bridge. Engagement snapshots are built from the installed database version, not the current source JSON, and are protected against update/delete. Legacy project risks and controls are not rewritten.

## Content governance

- CL01 is marked reconstructed from the approved 22-question structure because its exact verbatim wording was not present in the available implementation context.
- CL02–CL06 are reconstructed from the approved scope and quality requirements. Their complete 150 prompts are included, but must be reconciled with the approved master wording before publication.
- The effective date of Iranian Accounting Standard 43 remains unconfirmed pending an official source; no definitive date is asserted.
- Paragraph-level citations, local adoption dates and sector overlays are publication gates.
- A checklist response, completed test or absence of exceptions does not automatically establish control effectiveness or support an unmodified audit opinion.

## Release sequence

1. **Completed in feature branch:** versioned catalog persistence and safe migration through `ensure_schema()`.
2. **Completed in feature branch:** idempotent import/bridge to the existing reusable Risk and Checklist catalogs.
3. **Completed in feature branch:** project-level attachment of selected risks and controls, including many-to-many links.
4. **Completed in feature branch:** immutable engagement snapshots pinned to the installed package version.
5. **Completed:** five focused persistence/integration tests pass in GitHub Actions (Python 3.11).
6. **Outstanding:** full UI workflow through the existing desktop screens, full-suite/UI regression testing, approval/publishing workflow for this package, and methodology review of reconstructed checklist wording and paragraph-level references.
7. **Repository UI blocker:** both the current feature branch and its `main` base contain no tracked `ui/views/` files, while `legacy/audit_app.py` imports numerous `ui.views.*` modules. The existing desktop view layer must be restored before safely wiring and regression-testing a new library screen.
