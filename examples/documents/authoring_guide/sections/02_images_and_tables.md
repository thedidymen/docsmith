# Images and Tables

## Reproducible Python charts

@fig:build-times uses a reusable Python script and a small CSV data file in
`assets/diagrams/`. The chart data is illustrative, not a benchmark.

![Illustrative build duration by stage](assets/generated/build_times.png){#fig:build-times width=85%}

The declaration in `spec.yaml` uses `type: matplotlib` and lists the CSV under
`inputs`, so both code and data changes affect the build version. The active
academic template supplies the optional `matplotlib.mplstyle` example. The
script accepts `--output` and optional `--style`; it also works without a style.

Install `pip install -e '.[matplotlib]'` from the engine repository. Review the
script, then build this guide with
`docsmith build examples/documents/authoring_guide --allow-python-diagrams`.
The flag permits executable Python for this invocation; it is not sandboxing.
Generated PNGs live under `build/` and should not be committed.

This section demonstrates a repository-local image asset and a simple Markdown table.

![A small repository-local example image used by the authoring guide.](assets/docsmith-diagram.png)

The image above is intentionally simple. It shows the current pattern for document
assets: place the file under `assets/` and reference it from Markdown with a relative
path.

| Artifact | Produced by | Purpose |
| --- | --- | --- |
| `combined.md` | build flow | assembled Markdown source |
| `runtime-metadata.yaml` | build flow | metadata passed to Pandoc |
| `.docsmith-state.json` | versioning layer | persisted version and fingerprint state |
| `output/*.pdf` | Pandoc render | final document artifact |

For the current MVP, simple Markdown tables are the most maintainable choice unless the
template requires a more specialized LaTeX layout.
