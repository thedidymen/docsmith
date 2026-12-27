# Docsmith

Docsmith is a Python CLI for building structured Markdown document directories into versioned PDF files using Pandoc and document-local LaTeX templates. It can also scaffold neutral starter document projects and template packs with `docsmith init`.

## Project Direction

Docsmith is a neutral document build engine, not a template pack. Templates live in document repositories or external template packs, while the engine focuses on reproducible document workflows, build orchestration, validation, and version-aware outputs.

## Current Architectural Focus

The current direction is to evolve Docsmith from a PDF-first feature set into a clearer structured document build system with explicit document concepts. During the `0.x` phase, the document and config model may still evolve as those concepts are formalized, but those changes should remain documented and aligned with the implemented behavior.

Consumer repositories are now also helping validate which workflows belong in the engine versus in document-local conventions. Mermaid diagram rendering is now an engine-managed build capability when documents declare diagrams in `spec.yaml`, while consumer repositories remain responsible for their own diagram source files and authoring conventions.

## Design Principles

- Markdown files are for document content, not layout control.
- Metadata carries document data and structural intent used during rendering.
- Templates own layout, presentation, and formatting.
- The engine is the glue that resolves structure, metadata, assembly, and rendering.
- Do not rely on raw LaTeX in Markdown files for title pages or layout hacks; prefer metadata and template changes instead.

## Current MVP

What works today:

- load document configuration from `spec.yaml`
- discover and order Markdown source files
- assemble sources into a combined Markdown build artifact
- validate document inputs before building
- render PDF with Pandoc and document-local templates
- scaffold neutral starter document and template directories with `docsmith init`
- support bibliography and CSL paths when configured
- validate figure/table/listing cross-reference authoring and resolve PDF references
- render declared Mermaid diagrams into build-managed PNG assets during build
- write versioned output filenames
- automatically bump semantic versions when effective build inputs change
- include optional git short hash metadata in output filenames
- avoid overwriting existing outputs with collision suffixes

What does not work yet:

- DOCX output
- multi-format builds

## Supported Output Formats

Current supported build output:

- PDF

The config model already contains `output.formats`, but the implemented build flow currently renders PDF only.

## Installation

### 1. Install Python

Docsmith requires Python 3.11 or newer.

Check your version:

```bash
python3 --version
```

### 2. Install external PDF build dependencies

PDF builds require:

- `pandoc`
- a LaTeX engine compatible with the document template defaults
- `xelatex` available on `PATH`

If a document declares Mermaid diagrams in `spec.yaml`, the build environment must also provide:

- `mmdc` (Mermaid CLI) available on `PATH`

`mmdc` is optional unless the document uses declared Mermaid diagrams.

#### macOS

Install Pandoc:

```bash
brew install pandoc
```

Install a LaTeX distribution that provides `xelatex`:

```bash
brew install --cask mactex-no-gui
```

If `xelatex` is still not found after installation, restart the shell or ensure the TeX binary directory is on `PATH`.

If you want to build documents with declared Mermaid diagrams, install Mermaid CLI as well:

```bash
npm install -g @mermaid-js/mermaid-cli
```

#### Linux

Install Pandoc and a TeX distribution with `xelatex`.

If you want to build documents with declared Mermaid diagrams, also install Mermaid CLI so `mmdc` is available on `PATH`.

Debian/Ubuntu example:

```bash
sudo apt update
sudo apt install pandoc texlive-xetex
```

Fedora example:

```bash
sudo dnf install pandoc texlive-xetex
```

#### Windows

Install:

- Python 3.11+
- Pandoc
- a TeX distribution with `xelatex`, such as MiKTeX or TeX Live

Common approach:

1. Install Python from python.org
2. Install Pandoc from pandoc.org
3. Install MiKTeX or TeX Live
4. Open a new terminal so `pandoc` and `xelatex` are available on `PATH`

If you want to build documents with declared Mermaid diagrams, also install Mermaid CLI and verify `mmdc --version`.

Check both tools:

```powershell
pandoc --version
xelatex --version
```

If you build documents with declared Mermaid diagrams, also check:

```powershell
mmdc --version
```

## Python Environment Setup

Create and activate a virtual environment, then install Docsmith in editable mode.

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Quickstart

Create a new document project scaffold:

```bash
docsmith init document my-document
```

Create a new template pack scaffold:

```bash
docsmith init template my-template
```

List shared example templates:

```bash
cd examples
docsmith templates
```

Validate the authoring guide example:

```bash
docsmith validate examples/documents/authoring_guide
```

Build the authoring guide example:

```bash
docsmith build examples/documents/authoring_guide --allow-python-diagrams
```

Run tests:

```bash
pytest
```

## Initialization

`docsmith init` creates neutral starter directories so new projects do not need to copy files by hand.

### `docsmith init document <target_dir>`

Creates a minimal document project with:

- `spec.yaml`
- `references.bib`
- `csl/apa.csl`
- `assets/images/`
- `sections/00_intro.md`
- `sections/01_body.md`
- `sections/30_appendix.md`
- `README.md`

The generated `spec.yaml` uses:

- a local relative `project.template` path
- PDF as the only output format
- semantic versioning with `0.1.0`
- explicit document zones
- an ordered front-matter `toc` item

The scaffold is intentionally neutral. It does not bundle an engine-owned template into the document project. Create a local template pack separately and point `project.template` at it.

Example:

```bash
docsmith init document reports/quarterly-update
```

### `docsmith init template <target_dir>`

Creates a minimal PDF template scaffold with:

- `template.tex`
- `defaults.yaml`
- `metadata.yaml`
- `README.md`
- `partials/titlepage.tex`
- `partials/before-body.tex`
- `partials/after-body.tex`

This scaffold is a generic starting point for a repository-local or external template pack.
Its `defaults.yaml` keeps template-level TOC insertion disabled so document repositories can opt into engine-level structural placement instead of inheriting an implicit template TOC.

Example:

```bash
docsmith init template templates/default
```

## Metadata

`spec.yaml` may define arbitrary top-level `metadata` fields. Docsmith passes that mapping through to Pandoc via `build/runtime-metadata.yaml`, so templates can consume any field exposed as a Pandoc variable.

Example:

```yaml
metadata:
  title: My Document
  author: Jane Doe
  student_number: "123456"
  program:
    name: Example Programme
    track: Applied Research
```

Template rendering stays template-defined. For example, a LaTeX template may use `$title$`, `$author$`, or `$student_number$` without engine changes. Docsmith also adds runtime fields such as `version` and `git_hash`; if those keys collide with user metadata, the runtime values win.

## Document Zones

Docsmith now supports a minimal explicit document zone model in `document:`:

```yaml
document:
  front_matter:
    - 00_preface.md
  main_matter:
    - 10_body.md
  back_matter:
    - 90_notes.md
```

Zone order is always:

- `front_matter`
- `main_matter`
- `back_matter`

Backward compatibility:

- existing documents that use `document.include` still work
- if no zones are configured, Docsmith continues to use `document.include` or fallback discovery
- if both zones and `document.include` are present, zones take precedence

This milestone only introduces structural zones. It does not add table-of-contents placement, bibliography placement, or new appendix behavior.

## Appendices

Appendices are now a first-class structural concept distinct from generic back matter:

```yaml
document:
  main_matter:
    - 10_body.md
  back_matter:
    - 20_notes.md
  appendices:
    - 30_appendix_a.md
    - 31_appendix_b.md
```

Assembly order is:

- `front_matter`
- `main_matter`
- `back_matter`
- `appendices`

For explicit appendices, Docsmith inserts the appendix boundary during assembly so document repositories no longer need to model appendices as generic back matter. Existing documents without `document.appendices` continue to work, including older marker-based appendix content during the transition.

This milestone does not add bibliography placement or table-of-contents placement.

## Bibliography Placement

Bibliography placement is now a first-class structural concept:

```yaml
document:
  back_matter:
    - 20_notes.md
  bibliography:
    enabled: true
    title: Literature
    zone: back_matter
    numbered: false

citations:
  bibliography: references.bib
  csl: csl/apa.csl
```

When enabled, Docsmith emits a Pandoc-native bibliography placeholder in the configured zone, so a manual literature-list Markdown chapter is no longer required. The current structural placement supports `back_matter`.

Optional `numbered: false` adds `{.unnumbered}` to the generated bibliography
heading. The heading remains listed in the table of contents. `numbered: true`
(the default when omitted) retains the existing plain heading behavior, with
numbering determined by the document's normal Pandoc/template settings. Placement,
the bibliography placeholder and citation processing are unchanged. An empty
title still omits the heading entirely.

Backward compatibility:

- documents without `document.bibliography` continue to work
- existing manual literature-list Markdown sections still work during transition

This milestone is about bibliography placement only. Table-of-contents placement remains a future milestone.

## Ordered Generated Items In Zones

Docsmith now supports ordered structural items inside document zones. A zone can contain:

- authored Markdown files
- generated structural items

The first supported generated item type is `toc`, and it is currently supported in `document.front_matter`.

```yaml
document:
  front_matter:
    - file: 00_preface.md
    - file: 01_summary.md
    - generated: toc
      title: Inhoudsopgave
      numbered: false
      listed: true
  main_matter:
    - 10_inleiding.md
```

This makes the generated TOC a first-class ordered item in the document structure, so it can appear after authored front-matter sections without a consumer-side Lua repositioning filter.

TOC semantics:

- `title` defaults to `Contents`
- `numbered` defaults to `false`
- `listed` defaults to `true`

With the default `numbered: false`, the TOC heading stays unnumbered, so the first main-matter chapter can remain chapter 1 unless you explicitly choose otherwise.

Docsmith encodes these semantics directly in the assembled Markdown using Pandoc-friendly heading attributes, so templates can stay neutral and consumer repositories no longer need structural TOC reordering.

Backward compatibility:

- documents without any structural TOC config continue to work
- legacy `document.toc` remains supported during transition
- when both an ordered generated TOC item and legacy `document.toc` are present, the ordered `front_matter` item takes precedence and legacy `document.toc` is ignored
- existing manual TOC sections still work during transition

Legacy transition example:

```yaml
document:
  toc:
    enabled: true
    title: Inhoudsopgave
    zone: front_matter
```

The legacy form still inserts a structural TOC at the start of `front_matter`. Migrate to the ordered item form when you need explicit placement after authored front-matter content.

This closes the main structural workaround loop for the current document workflow: metadata, zones, appendices, bibliography placement, and TOC placement are now explicit engine concepts, and TOC positioning inside front matter no longer requires consumer-side Lua reordering.

## Figure, Table And Listing Cross-References

Docsmith supports figure, table and numbered code listing cross-references in PDF builds.

Authoring syntax:

```md
Zie @fig:registratieproces.

![Procesdiagram van het registratieproces](assets/generated/registratieproces.png){#fig:registratieproces width=80%}

| Scenario | Verwacht resultaat |
|---|---|
| Geldige invoer | Inschrijving wordt vastgelegd |

Table: Resultaten van validatiescenario's {#tbl:validatie}

Zie @tbl:validatie.
```

Current behavior:

- validation and builds reject duplicate, invalid and missing figure, table or listing IDs
- PDF rendering resolves `@fig:...` and `@tbl:...` through the PDF writer's figure and table counters
- PDF references follow the rendered caption numbering and caption language of the active template

Current limitations:

- this is implemented for figures, tables, code listings, headings and equations
- this is currently wired for PDF output only
- section, appendix and equation references are also supported as described below

### Headings, appendices and equations

Add a `sec:` ID to a numbered heading at any supported heading level, including
appendix headings. Use ATX (`#`) headings and the same prefix in all document zones:

```markdown
# Requirements {#sec:requirements}
## Constraints {#sec:constraints}

See @sec:requirements and @sec:constraints.

$$
S = \sum_{i=1}^{n} w_i x_i
$$ {#eq:weighted-score}

See @eq:weighted-score.
```

The formula ID goes immediately after the closing `$$` on the same line.
Single-line `$$x = 1$$ {#eq:example}` also works. Tagged equations are numbered;
untagged display math is unchanged. No raw LaTeX numbering or labels are needed.

`sec:` and `eq:` names use lowercase ASCII letters, digits, `_` and `-`, starting
with a letter or digit. Duplicate IDs, invalid IDs and missing targets fail
validation with source locations. References to `.unnumbered`/`-` headings or
headings when template defaults disable `number-sections` also fail. PDF rendering
additionally checks template-specific numbering suppression such as `secnumdepth`.

Numbers come from the rendered document's native LaTeX counters, including chapter
hierarchies and alphabetical appendices. References are clickable and use the
active template's hyperref/Babel names and language. The existing example templates
need no changes. Templates may override `\docsmithsectionref{ID}` and
`\docsmithmathref{ID}`; both default to `\autoref{ID}`. Templates providing these
references must load hyperref, as the existing PDF templates already do.

To show the heading title as well (for example `Bijlage G - Interview Academy
Attendance`), add this to the active template's LaTeX preamble:

```latex
\newcommand{\docsmithsectionref}[1]{\docsmithsectionreflong{#1}}
```

If the template already defines this hook, replace its definition instead.
The engine-provided `\docsmithsectionreflong{ID}` combines the localized name and
number with ` - ` and the title from the target heading. The entire reference is
clickable, including the title. Titles and numbers update automatically, also
across Markdown files and in appendices. This uses hyperref's existing nameref
support, with no new dependency. Omit the override to retain short references;
authors continue to write the same `@sec:...` syntax.

This feature is PDF-only and supports individual references in prose across
Markdown files. Grouped/mixed bibliography-cross-reference citations, raw LaTeX
headings and setext heading declarations are not part of this authoring contract.

### Numbered code listings

Use a standalone fenced code block with an ID and a nonempty plain-text caption:

````md
See @lst:screen.

```{#lst:screen .text caption="Application overview"}
+------------------------------+
| Documents          [Search]  |
|   Design report    [Open]    |
+------------------------------+
```
````

IDs follow `lst:[a-z0-9][a-z0-9_-]*`. Backtick and tilde fences are supported.
Captions and references share an independent, document-wide listing counter.
Code examples inside fences or inline code do not count as references. Ordinary
code blocks without listing attributes retain their existing rendering.

Listings retain monospace text, indentation, repeated and trailing spaces, and
blank lines. Tabs display at four-column stops. Numbered listings use literal
text without syntax highlighting, automatic wrapping or font shrinking. A listing
and its caption stay together if they fit on a page; otherwise the complete
listing moves to the next page. Listings taller than a page can break between
lines, with the caption kept with the first line. Content is never cropped.

Each line is measured against the template's actual text width. An overwide
listing fails the PDF build with its ID and line number. Adjust the source or
the template's margins/monospace font explicitly; A4 alone does not determine
how many columns fit. Font size is never reduced automatically.

Templates can optionally define `\docsmithlistingname`,
`\docsmithlistingfont` and `\docsmithlistingcaptionfont` in their preamble.
Defaults are `Listing`, `\ttfamily` and `\normalfont`. Keep the code font
monospaced. Numbering, validation, fitting and pagination remain engine-owned;
fonts and page geometry remain template-owned. Existing templates need no new
packages or imports. See [the contract](docs/design-cross-references.md).

The [authoring guide](examples/documents/authoring_guide/sections/07_code_listings.md)
contains a working ASCII screen example. PDF acceptance tests cover a short
listing, relocation to the next page, a multi-page listing, a near-width ASCII
screen, captions/references, and rejection of overwide content:

```bash
pip install -e '.[dev,pdf-test]'
pytest -q tests/test_listings.py
```

These tests require Pandoc and XeLaTeX; geometry checks additionally use PyMuPDF.

## Table Column Widths

Normal Pandoc Markdown tables can optionally declare output-independent relative
column weights on their caption:

```md
| ID | Requirement | Status |
|---|---|---|
| R-01 | A requirement with considerably more descriptive text | Must |

: Requirements {#tbl:requirements column-widths="15,70,15"}
```

Every value must be a positive number, and the number of values must match the
number of columns. The values are relative weights and do not need to add up to
100: `2,8,1,1` and `20,80,10,10` describe the same proportions. Docsmith
normalizes them into Pandoc's native column-width representation, allowing long
content to wrap within the available table width. Absolute units such as `cm`
and `pt` are intentionally not accepted.

The attribute is optional. Tables without `column-widths` continue through
Pandoc unchanged. Writers that understand Pandoc column widths can use them;
PDF output uses them to size its wrapping table columns.

## Example Document

Docsmith includes a shared example repository layout under `examples/`:

- `examples/templates/`
- `examples/documents/authoring_guide/`
- `examples/documents/docsmith_architecture/`
- `examples/documents/technical_report_demo/`

This keeps the repository self-contained while avoiding template duplication across
multiple documents.

The main feature-complete authoring example lives at
`examples/documents/authoring_guide`.

The shared example template set includes:

- `examples/templates/academic_thesis`
- `examples/templates/technical_report`

It demonstrates:

- title page metadata
- automatic table of contents
- ordered Markdown sections
- basic Markdown authoring patterns
- a repository-local image asset
- a Markdown table
- a bibliography-backed citation with a local CSL file
- appendix handling via `<!-- APPENDIX -->`
- visible version metadata on the generated title page
- document-local template paths in `spec.yaml`

Docsmith renders declared Mermaid and Matplotlib diagrams to build-managed PNGs.
Markdown continues to reference ordinary image paths; captions and `@fig:`
references are unchanged.

### Matplotlib charts

Install the optional dependency into the Python environment running Docsmith:

```bash
pip install 'docsmith[matplotlib]'
# From a source checkout: pip install -e '.[matplotlib]'
```

Declare Python sources alongside any existing Mermaid diagrams:

```yaml
diagrams:
  - id: build-times
    type: matplotlib
    source: assets/diagrams/build_times.py
    inputs: [assets/diagrams/build_times.csv]
    output: assets/generated/build_times.png
    format: png
```

Use the generated asset normally:

```markdown
![Build times](assets/generated/build_times.png){#fig:build-times}
See @fig:build-times.
```

Python scripts are executable code. **Review the repository and dependencies**
before allowing execution for a build:

```bash
docsmith build path/to/document --allow-python-diagrams
```

The flag is required each invocation, including CI. No config file can grant
permission. The Python API likewise defaults to refusal; trusted callers pass
`build_document(path, allow_python_diagrams=True)`. `docsmith validate` never
executes scripts. This permission is not a sandbox: scripts have your filesystem,
network and process permissions. Use an isolated environment for untrusted code.

Script contract:

- Accept required `--output PATH` and optional `--style PATH`; save a PNG to the
  supplied output, not a hardcoded repository path. Return nonzero on errors.
- Execution uses Docsmith's Python with `-I`, a temporary working directory,
  the headless Agg backend, temporary Matplotlib config/cache and a 120s timeout.
- Resolve data relative to `Path(__file__)`; do not rely on the current directory
  or automatic sibling imports. Install dependencies in Docsmith's environment.
- List external data files under `inputs`. Code, inputs and template styles affect
  the build fingerprint; undeclared imports/data are not discovered automatically.
- Source and inputs must be files within the document root. Outputs must be PNG
  paths inside `build/`, including after resolving symlinks. Missing, invalid or
  stale outputs cannot silently satisfy a successful build.

The active template may supply `matplotlib.mplstyle` at its root. Docsmith passes
it via `--style`; the script applies it explicitly. Without that file no style
argument is supplied. This keeps chart content in the document and presentation
in the template. The style is included in existing template fingerprinting.
Pin Python, packages and fonts and avoid network/clock-dependent inputs for
reproducible charts. Generated images under `build/` need not be committed.

The authoring guide includes a [reusable script](examples/documents/authoring_guide/assets/diagrams/build_times.py),
[CSV data](examples/documents/authoring_guide/assets/diagrams/build_times.csv),
and [template style](examples/templates/academic_thesis/matplotlib.mplstyle).
Its build now requires the optional extra and `--allow-python-diagrams`.
PGFPlots is not supported.

Validate it:

```bash
docsmith validate examples/documents/authoring_guide
```

Build it:

```bash
docsmith build examples/documents/authoring_guide --allow-python-diagrams
```

Expected behavior:

- validation prints a `PASS` or `FAIL` line per check
- build prints whether content changes were detected
- build prints whether the semantic version was kept or bumped
- build prints the final output path

The smaller shared-template demo remains available at
`examples/documents/technical_report_demo`, but the authoring guide is the better first
example for new users.

To try the alternate layout, change `project.template` in the authoring guide `spec.yaml`
from `../../templates/academic_thesis` to `../../templates/technical_report` and rebuild.

## Architecture Example

Docsmith also includes an architecture-style example document at
`examples/documents/docsmith_architecture`.

It demonstrates:

- a neutral report template
- architecture-oriented section structure
- a repository-local diagram image
- a component table
- an appendix
- version-aware build output

Validate it:

```bash
docsmith validate examples/documents/docsmith_architecture
```

Build it:

```bash
docsmith build examples/documents/docsmith_architecture
```

This example doubles as lightweight high-level architecture documentation for the current
Docsmith system.

## Versioning Behavior

Docsmith separates semantic version from build identity.

### Semantic version

- `spec.yaml` defines `versioning.initial_version`
- the evolving build version is stored in `build/.docsmith-state.json`
- `spec.yaml` is not rewritten during builds

### Automatic bumping

For `semver` documents:

- first build uses `initial_version`
- if the build fingerprint is unchanged, the semantic version stays the same
- if the fingerprint changed, Docsmith bumps `PATCH`

Fingerprint inputs currently include:

- `spec.yaml`
- included Markdown source files
- active document-local template files
- bibliography and CSL files when configured

### Build identity metadata

- if `versioning.include_git_hash` is enabled and git is available, the short git hash is added to the output filename
- if git is unavailable, builds still work normally

### Collision suffixes

If an output file already exists, Docsmith avoids overwriting it by adding suffixes such as:

- `_01`
- `_02`

### CLI overrides

The build command supports:

```bash
docsmith build <document_dir> --bump patch
docsmith build <document_dir> --bump minor
docsmith build <document_dir> --bump major
docsmith build <document_dir> --no-bump
```

## Build Artifacts

Docsmith writes two main artifact areas inside a document directory.

### `build/`

Internal build artifacts:

- `combined.md`
- `runtime-metadata.yaml`
- `.docsmith-state.json`

Purpose:

- assembled Markdown for rendering
- runtime metadata passed to Pandoc
- persisted version/fingerprint state for future builds

### `output/`

Final rendered files:

- versioned PDF output, for example:
  - `technical_report_demo_v0.1.0.pdf`
  - `technical_report_demo_v0.1.1_ab12cd3.pdf`
  - `technical_report_demo_v0.1.1_ab12cd3_01.pdf`

## CLI Commands

### `docsmith build <document_dir>`

Builds the document and prints:

- change detection status
- semantic version result
- git hash if available
- final output path

### `docsmith validate <document_dir>`

Validates the document configuration and inputs without rendering.

Checks:

- `spec.yaml` loading
- input root existence
- included Markdown existence
- template existence and required files
- bibliography and CSL path existence
- output directory resolution and creatability

### `docsmith templates`

Lists template directories under `./templates` in the current working tree.

## Minimal Config Example

```yaml
project:
  template: ../../templates/academic_thesis

metadata:
  title: Docsmith Example Document
  author: Docsmith Contributors

document:
  input_root: sections

output:
  directory: output
  basename: technical_report_demo
  formats:
    - pdf

versioning:
  strategy: semver
  initial_version: 0.1.0
  include_git_hash: false
```

## Troubleshooting

### `Pandoc executable not found`

Cause:

- `pandoc` is not installed
- `pandoc` is installed but not on `PATH`

Check:

```bash
pandoc --version
```

### `xelatex` not found or PDF build fails in LaTeX

Cause:

- no TeX distribution is installed
- `xelatex` is not on `PATH`
- the installed TeX packages are incomplete

Check:

```bash
xelatex --version
```

If needed, install or repair your TeX distribution, then retry the build.

## Status

Docsmith is currently a real but narrow MVP:

- PDF build flow is implemented
- validation is implemented
- semantic version bumping is implemented
- document-local templates are implemented
- broader roadmap items such as DOCX output are not yet available
