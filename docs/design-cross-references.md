# Docsmith Cross-References Design

## Section and equation extension (PDF)

ATX headings use explicit attributes: `# Requirements {#sec:requirements}`.
The same namespace applies to all heading levels and appendix headings. Existing
non-`sec:` heading IDs remain ordinary Pandoc anchors. `@sec:requirements` resolves
to the actual LaTeX heading counter, not a second engine numbering sequence.
The template's document class, top-level division and appendix structure determine
whether the result is e.g. chapter 2, section 2.1 or appendix A.

Standalone display math accepts an ID immediately after its closing dollars,
on the same line: `$$x = 1$$ {#eq:score}`. Multiline math is also supported, ending
with `$$ {#eq:score}`. Only tagged formulas become LaTeX `equation` environments;
untagged math is unchanged. Authors supply math content, not numbering or labels.
IDs follow the existing lowercase ASCII convention. `@eq:score` references the
native equation counter, including template-defined chapter resets.

Both reference kinds use hyperref's `\\autoref`, so links and localized names
follow the active template (including Babel settings). Existing PDF templates
already load hyperref. Optional template hooks `\\docsmithsectionref` and
`\\docsmithmathref` each take a label ID and default to `\\autoref`.

Templates can opt into heading titles by defining `\docsmithsectionref` in their
preamble to call `\docsmithsectionreflong{#1}`. This engine-provided helper uses
`\hyperref[ID]{\autoref*{ID} - \nameref*{ID}}`: the native heading label supplies
both the number and title, with one link around the full reference (no nested
links). Hyperref already provides nameref; no additional package is required.
The short default and existing one-argument template overrides remain unchanged.
The title follows the rendered heading, including subsequent edits and references
across source files. Label language, typography and short/long selection remain
template concerns; no authoring syntax or spec option is added.

Validation spans all source files and rejects duplicates, invalid IDs, missing
targets and references to `.unnumbered`/`-` headings or disabled section numbering
in template defaults. A PDF-time guard additionally rejects headings rendered
without a numbered hyperref anchor (e.g. template `secnumdepth` or book front
matter); it never silently borrows the preceding heading's number. Unused IDs
on unnumbered headings remain allowed. Raw LaTeX sectioning and arbitrary
template macros are not interpreted by the Markdown validator.

The existing Lua filter runs before Citeproc. Bibliography citations and existing
figure/table/listing references retain their behavior. Grouped/mixed citations,
setext heading IDs and non-PDF output remain outside this extension's contract.

## Listing extension (PDF)

Numbered listings use fenced code blocks with `{#lst:name .text caption="Description"}`
and prose references `@lst:name`. IDs follow `lst:[a-z0-9][a-z0-9_-]*`.
An `lst:` ID requires a nonempty caption; a caption on a code block requires a
valid listing ID. Ordinary code blocks, including ordinary non-listing IDs,
retain Pandoc's existing behavior. Captions are plain text. Listings have an
independent, document-wide counter; figures and tables are unchanged.

The Python scanner validates listing declarations and references alongside
figures and tables, ignoring fenced code contents and inline code examples.
The engine-owned PDF Lua filter emits literal, escaped monospace lines, retaining
spaces, blank lines and indentation (tabs display at four-column stops). It does
not wrap, highlight, crop or shrink listing content. It measures each line against
the active `\\linewidth` and fails the build with the listing ID and line number
if the selected template cannot accommodate it. A4 fitting depends on the
template's actual font and margins, not a hardcoded character-count limit.

The filter installs its LaTeX mechanics at the beginning of the document body,
without requiring a particular template preamble or additional TeX packages.
It measures the complete caption and code once. Listings no taller than
`\\textheight` are emitted as one box, allowing TeX to move the box to the next
page. Taller listings are unboxed with break opportunities between lines and
the caption attached to the first line. No floats or unconditional page breaks
are used. Individual code lines are indivisible. A caption plus first line taller
than a page cannot satisfy this contract and is rejected.

Templates may define `\\docsmithlistingname` (default `Listing`),
`\\docsmithlistingfont` (default `\\ttfamily`), and
`\\docsmithlistingcaptionfont` (default `\\normalfont`). The engine owns
`docsmithlisting` numbering, labels, fitting checks and pagination; templates
own font sizes, font families, margins and thus usable page geometry. A template
must keep `\\docsmithlistingfont` monospaced. No template changes are necessary
to enable the defaults. Listing support is PDF-only and opt-in through the
authoring syntax, and the existing filter fingerprint covers these mechanics.

Supported declarations are standalone backtick or tilde fences (optionally
indented by up to three spaces). Nested/container listing declarations are not
part of this initial authoring contract. References use the same single-target
citation syntax as figures and tables; grouped bibliography/cross-reference
citations remain outside the contract.

## Status

This document defines figure, table, listing, section and equation cross-references.
The extensions above add to the original figure/table design below.

Implemented today:

- validation of duplicate and invalid IDs across all five supported namespaces
- validation of missing reference targets and unnumbered heading references
- PDF rendering support for `@fig:...`, `@tbl:...`, `@lst:...`, `@sec:...` and `@eq:...` through an engine-owned Pandoc Lua filter

Not implemented:

- DOCX cross-reference rendering
- an engine-level label-language setting (section/equation names follow the template)
- stricter optional warning modes such as unused IDs

The purpose of this document is to make the first implementation small, explicit, and compatible with Docsmith's neutral engine role.

## Goals

Docsmith should support:

- automatic figure numbering
- automatic table numbering
- references from text to figures and tables
- validation of duplicate IDs, invalid IDs, and missing reference targets
- gradual migration without breaking existing documents

Docsmith should not use this feature to smuggle presentation policy into Markdown. Numbering and references are engine concepts; caption layout and typography remain template concerns.

## Proposed Authoring Syntax

### Figures

Use ordinary Markdown image syntax with a caption plus an explicit attribute ID:

```md
![Procesdiagram van het registratieproces](assets/generated/registratieproces.png){#fig:registratieproces width=80%}
```

Proposed convention:

- figures that participate in cross-references should use an explicit ID
- figure IDs must start with `fig:`
- the part after `fig:` should be lowercase kebab-case or snake-case ASCII text with digits allowed
- recommended pattern: `fig:[a-z0-9][a-z0-9_-]*`

Examples:

- `fig:registratieproces`
- `fig:context_overview`
- `fig:api-flow-01`

### Tables

Use a normal Markdown table followed by a caption line with an explicit attribute ID:

```md
| Scenario | Verwacht resultaat |
|---|---|
| Geldige invoer | Inschrijving wordt vastgelegd |

Table: Resultaten van validatiescenario's {#tbl:validatie}
```

Proposed convention:

- tables that participate in cross-references should use an explicit ID
- table IDs must start with `tbl:`
- the part after `tbl:` follows the same pattern as figures
- recommended pattern: `tbl:[a-z0-9][a-z0-9_-]*`

Examples:

- `tbl:validatie`
- `tbl:acceptatiecriteria`
- `tbl:api-status-codes`

### References in text

Use citation-like target syntax in Markdown prose:

```md
Zie @fig:registratieproces.
Zie @tbl:validatie.
```

This keeps references short, readable, and consistent with Pandoc-style source conventions.

## Authoring Rules

### Prefixes

`fig:` and `tbl:` are required.

Reasoning:

- they make target type explicit
- they avoid collisions between figures and tables
- they make validation simpler and clearer
- they leave room for future namespaces such as `sec:` or `app:`

### Caption without ID

Allowed.

Effect:

- the figure or table renders normally according to the existing document flow
- it is not cross-referenceable through the planned Docsmith feature
- no numbering guarantee is promised by this design unless the chosen output pipeline numbers all captioned items consistently

This preserves backward compatibility for existing documents and supports gradual migration.

### ID without references

Allowed.

First implementation behavior:

- no build failure
- no warning in the first implementation

Possible later enhancement:

- optional warning for unused IDs

### Reference target does not exist

Should be an error in the first implementation.

Reasoning:

- a dangling cross-reference is a broken document contract, not a style issue
- silent fallback would make versioned outputs look complete while containing invalid references
- document authors need deterministic feedback before rendering

### Invalid ID format

Should be an error.

Reasoning:

- invalid IDs create ambiguity in parsing and future extensibility
- the format needs to remain stable across templates and renderer options

## Engine Responsibilities

Docsmith should own the document-level contract and validation behavior, not the caption styling.

Docsmith responsibilities:

- parse the assembled Markdown for figure IDs, table IDs, and `@fig:` or `@tbl:` references
- validate duplicate figure and table IDs
- validate ID format
- validate that each reference target exists
- surface clear error messages with source-file context when possible
- preserve source boundaries through assembly so diagnostics can still point back to authored files
- pass the required Pandoc or filter arguments once the implementation approach is chosen
- keep cross-reference support opt-in and backward compatible
- include any new cross-reference configuration and helper files in the build fingerprint once they exist

### Validation ownership

Planned validation rules:

- duplicate `fig:` IDs: error
- duplicate `tbl:` IDs: error
- invalid `fig:` or `tbl:` ID format: error
- reference to a missing `fig:` or `tbl:` target: error
- caption without ID: allowed
- unused IDs: no warning in first implementation

### Error behavior

When implemented, Docsmith should fail validation and build for structural cross-reference errors instead of trying to degrade silently.

Expected error categories:

- duplicate target ID
- invalid target ID format
- unresolved cross-reference target
- invalid target type prefix

The preferred reporting model is one clear issue per offending target or reference, with authored file paths and enough local context to fix the problem quickly.

### Fingerprinting and versioning

Cross-reference support should not change the current fingerprinting model conceptually.

Once implemented, the fingerprint should continue to include:

- `spec.yaml`
- Markdown source files
- active template files
- any cross-reference helper scripts or filter files if Docsmith starts shipping them

Rationale:

- changing IDs or references changes document meaning and should affect build versioning through the Markdown source fingerprint
- changing the cross-reference resolution mechanism should affect versioning if that mechanism is part of the effective output pipeline

## Template Responsibilities

Templates should continue to own presentation, not cross-reference correctness.

Template responsibilities:

- visual styling of figure captions
- visual styling of table captions
- placement of figure captions below figures
- placement of table captions above tables
- label language such as `Figure`, `Figuur`, `Table`, or `Tabel`, unless a later design deliberately moves that into engine config
- PDF typography, spacing, alignment, and layout details

Template non-responsibilities:

- discovering duplicate IDs
- validating broken references
- deciding whether a figure or table is logically referenceable
- inventing ad hoc numbering rules that contradict the engine contract

## Implementation Options

### Option A: Pandoc-native behavior only

Interpretation:

- rely only on Pandoc's built-in parsing and writer behavior
- avoid extra tools or filters

Pros:

- lowest dependency impact
- simplest runtime story
- best portability on paper

Cons:

- Pandoc alone does not provide a complete generic figure and table cross-reference system for the target authoring contract
- table references are especially awkward without additional machinery
- validation of missing targets and duplicate IDs would still require Docsmith-side parsing
- output behavior may vary by format and template assumptions

Dependency impact:

- no new external dependency

Template impact:

- templates may still need writer-specific assumptions to achieve good results

Portability impact:

- good in theory, but functionality is incomplete for Docsmith's goals

Complexity:

- deceptively low; the missing capabilities push complexity back into Docsmith or author workarounds

Fit with Docsmith architecture:

- weak for the first implementation because it does not give a complete, stable contract

### Option B: pandoc-crossref

Interpretation:

- depend on `pandoc-crossref` for numbering and reference resolution

Pros:

- mature, purpose-built solution
- supports figures, tables, equations, and more
- familiar in Pandoc ecosystems

Cons:

- introduces an extra external dependency beyond Pandoc
- increases setup and compatibility burden for users
- makes Docsmith less predictable across environments unless installation is tightly managed
- couples the engine more strongly to one external cross-reference tool

Dependency impact:

- significant; new required executable or packaging story needed

Template impact:

- moderate; templates may need to align with generated labels or writer output conventions

Portability impact:

- weaker than Pandoc-only because all build environments must install and support the extra tool

Complexity:

- medium operational complexity even if implementation code is smaller

Fit with Docsmith architecture:

- acceptable technically, but weaker strategically because Docsmith is trying to keep the engine surface lean and predictable

### Option C: Custom lightweight Docsmith Pandoc Lua filter

Interpretation:

- ship a Docsmith-owned Pandoc Lua filter to resolve figure and table numbering plus references

Pros:

- no new non-Pandoc dependency
- keeps logic close to the renderer pipeline
- Docsmith can shape behavior to its own contract
- easier portability than `pandoc-crossref`

Cons:

- Docsmith must own and maintain filter logic
- testing burden increases
- AST-level behavior may become renderer-specific if not designed carefully
- validation still needs a clean engine-side contract, not just filter behavior

Dependency impact:

- no extra executable dependency, but does add shipped filter logic

Template impact:

- moderate; templates still need to render the resulting numbered elements well

Portability impact:

- better than `pandoc-crossref`, assuming Pandoc Lua filters are available

Complexity:

- medium implementation complexity

Fit with Docsmith architecture:

- good if the contract is documented first and the filter remains narrow and neutral

### Option D: Hybrid approach

Interpretation:

- Docsmith validates and prepares the authoring contract
- Pandoc plus a Docsmith-owned output-stage mechanism resolves numbering and final references
- the first implementation may use a lightweight Docsmith Lua filter, but the validation and contract stay engine-owned

Pros:

- clean separation of concerns
- Docsmith owns document correctness and migration behavior
- output resolution remains in the rendering pipeline where numbering belongs
- validation can fail early before expensive rendering
- preserves room to change the rendering mechanism later without changing author syntax

Cons:

- requires both engine-side validation design and output-side resolution design
- slightly more moving parts than a pure external-tool solution
- needs disciplined documentation to avoid hidden coupling

Dependency impact:

- low if implemented with a shipped Docsmith Lua filter later
- avoids introducing a new external tool initially

Template impact:

- controlled and limited; templates keep layout ownership

Portability impact:

- good if the output mechanism stays within standard Pandoc capabilities

Complexity:

- medium, but with clearer boundaries than the other options

Fit with Docsmith architecture:

- strongest fit
- preserves Docsmith as the owner of authoring contracts, validation, and orchestration without pushing everything into templates or external tools

## Recommended First Implementation Approach

Recommended approach: Option D, the hybrid model, with these boundaries:

- Docsmith defines the authoring syntax and validation rules
- Docsmith validates IDs and references before rendering
- Docsmith preserves authored source boundaries through assembly for diagnostics
- Docsmith passes a Docsmith-owned, lightweight Pandoc Lua filter to resolve numbering and references in output
- templates remain responsible for layout and styling only

Why this is the best first implementation:

- it matches Docsmith's architecture better than a hard dependency on `pandoc-crossref`
- it keeps the authoring contract stable even if the output mechanism changes later
- it lets validation happen independently from the final rendering mechanics
- it avoids overloading templates with semantic correctness rules
- it keeps the engine neutral and reusable across consumer repositories

## Validation Model

This validation model is now implemented for figures and tables.

### Rule set for first implementation

- duplicate figure IDs should be errors
- duplicate table IDs should be errors
- invalid figure ID formats should be errors
- invalid table ID formats should be errors
- references to missing targets should be errors
- captions without IDs should be allowed
- unused IDs should not produce warnings in the first implementation

### Why missing targets are errors

Missing targets should be errors rather than warnings because:

- they indicate a broken document contract
- they produce misleading final output if allowed through
- they are usually cheap for authors to fix once surfaced precisely

### Possible later strictness controls

Possible future configuration, not part of the first implementation:

- strict mode for warning on captioned figures or tables without IDs
- warning mode for unused IDs
- future controls for section or appendix cross-reference namespaces

## Backward Compatibility and Migration

### Compatibility guarantees

- existing documents without figure or table IDs continue to build
- existing documents without cross-references continue to build
- existing figure and table Markdown syntax does not break
- cross-reference support is opt-in through added IDs and `@fig:` or `@tbl:` references

### Gradual migration

Consumer repositories should be able to migrate incrementally:

1. keep existing figures and tables unchanged
2. add IDs only to figures or tables that need stable references
3. replace manual prose such as `see the figure below` with explicit `@fig:` or `@tbl:` references
4. tighten validation later if the project wants stricter authoring discipline

This avoids forcing a repository-wide rewrite and keeps adoption low-risk.

### Mermaid and generated diagrams

Mermaid-generated diagrams should be treated as ordinary figures once they exist as image assets in the document repository or build workspace.

That means:

- the cross-reference model does not need a separate diagram concept
- figure numbering applies to generated diagrams the same way it applies to hand-created images
- any source-to-image workflow remains separate from the cross-reference design unless a later diagram-rendering design explicitly adds that capability

## Future Scope Boundaries

This design, including its extensions, covers:

- figures
- tables
- code listings
- headings and appendices using `sec:`
- tagged display equations using `eq:`
- text references to these document elements

Not part of this first design:

- bibliography citation behavior
- automatic diagram generation
- template localization config

## Open Questions

1. Should future cross-reference authoring extend beyond individual references and ATX headings?
2. Should label language such as `Figure` versus `Figuur` remain template-controlled, or should Docsmith eventually expose a config-level language contract?
3. Should cross-reference strictness become configurable, for example warning on captioned figures or tables without IDs?
4. Should Docsmith later expose a machine-readable manifest of discovered IDs and resolved references for editor tooling or CI reporting?
5. Is a single generic attribute-based authoring contract sufficient across future output formats, especially DOCX?
6. Should Docsmith validate reference usage only in prose, or also in metadata and generated content if those surfaces later become referenceable?

## Current Implementation Boundary

The current implementation stays intentionally narrow:

1. validation enforces the figure/table/listing/section/equation authoring contract
2. assembly preserves the cross-reference syntax unchanged
3. PDF rendering uses a Docsmith-owned Lua filter to resolve references through native LaTeX counters; `sec:` and `eq:` use hyperref's localized, clickable `\autoref`

Still out of scope:

- output-format parity beyond PDF
- engine-level localization configuration (names remain template-owned)
- richer cross-reference formatting such as prefixes, suffixes, or grouped references
