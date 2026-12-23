# Basic Markdown Authoring {#sec:basic-markdown}

This section demonstrates everyday authoring patterns that Docsmith already supports
because the current MVP passes standard Markdown through Pandoc.

## Headings and Hierarchy {#sec:heading-hierarchy}

Use normal heading levels to produce a readable document structure:

### Third-Level Heading {#sec:third-level}

This paragraph includes **bold text**, *italic text*, and `inline code` for short
references to filenames, commands, or markers such as `<!-- APPENDIX -->`.

## Lists

Unordered list:

- write content in small, focused sections
- keep filenames ordered when sequence matters
- store figures and other reusable assets under `assets/`

Ordered list:

1. Write or update `spec.yaml`.
2. Add or revise Markdown section files.
3. Run `docsmith validate`.
4. Run `docsmith build`.

## Block Quotes

> Keep the source document readable first. The current Docsmith MVP is strongest when
> authors can review the Markdown directly without needing a complex preprocessor.

## Numbered Equations

An explicit ID numbers a display equation. For example, @eq:weighted-score
defines a weighted score; the equation number follows the active template.

$$
S = \sum_{i=1}^{n} w_i x_i
$$ {#eq:weighted-score}

Without an ID, display math keeps its normal unnumbered presentation:

$$
\sum_{i=1}^{n} w_i = 1
$$

Headings can be referenced at different levels: see @sec:basic-markdown,
@sec:heading-hierarchy and @sec:third-level. Appendix references use the same
syntax, for example @sec:build-artifacts.

The template chooses whether these references show only the number or also the
heading title. Short references are the default. To include titles, template
authors can define the existing hook in the LaTeX preamble (not in document
content):

```latex
\newcommand{\docsmithsectionref}[1]{\docsmithsectionreflong{#1}}
```

With that template setting, @sec:heading-hierarchy includes the title
"Headings and Hierarchy" after the number, separated by a hyphen. The whole
reference stays clickable. Renaming the target heading updates the reference
automatically; the Markdown syntax stays unchanged.
