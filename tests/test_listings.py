"""Real PDF checks for listing geometry, content and cross-reference contracts."""

from pathlib import Path
import shutil
import subprocess

import pytest

from docsmith.core.builder import build_document
from docsmith.core.assembler import assemble_markdown
from docsmith.config import load_document_config
from docsmith.renderer.pandoc import PandocRenderError, cross_reference_filter_path, build_pandoc_command
from docsmith.versioning.fingerprint import collect_fingerprint_inputs


def listing(name: str, lines: list[str], caption: str | None = None) -> str:
    return '\n'.join([f'```{{#lst:{name} .text caption="{caption or name}"}}', *lines, '```'])


def create_pdf_document(root: Path, markdown: str, *, style: str = "") -> None:
    """Use a minimal third-party-style template with no Docsmith-specific imports."""
    (root / "sections").mkdir(parents=True, exist_ok=True)
    (root / "templates/plain").mkdir(parents=True, exist_ok=True)
    (root / "sections/body.md").write_text(markdown, encoding="utf-8")
    (root / "spec.yaml").write_text(
        "project:\n  template: templates/plain\nmetadata:\n  title: Listings\n"
        "document:\n  main_matter:\n    - body.md\n"
        "versioning:\n  include_git_hash: false\n", encoding="utf-8",
    )
    (root / "templates/plain/defaults.yaml").write_text(
        "from: markdown\npdf-engine: xelatex\n", encoding="utf-8",
    )
    (root / "templates/plain/template.tex").write_text(
        "\\documentclass[10pt,a4paper]{article}\n"
        "\\usepackage[margin=25mm]{geometry}\n"
        "\\usepackage[T1]{fontenc}\n"
        "\\usepackage{hyperref}\n\\pagestyle{empty}\n"
        "\\setlength{\\parindent}{0pt}\n" + style +
        "\n\\begin{document}\n$body$\n\\end{document}\n", encoding="utf-8",
    )


def pagination_markdown() -> str:
    """Five acceptance cases, including a neutral 86-column ASCII screen."""
    screen = [
        "+" + "-" * 84 + "+",
        "|" + " APPLICATION / OVERVIEW".ljust(84) + "|",
        "|" + "  Navigation        | Search: [________________]   [Search]".ljust(84) + "|",
        "|" + "  > Overview        | Name                 Status          Action".ljust(84) + "|",
        "|" + "    Documents       | Design report        Draft           [Open]".ljust(84) + "|",
        "|" + "    Settings        | Review notes         Ready           [Open]".ljust(84) + "|",
        "+" + "-" * 84 + "+",
    ]
    return "\n\n".join([
        "SHORT-BEFORE. See @lst:short, @lst:moved, @lst:long and @lst:screen.",
        listing("short", ["SHORT-START", "  indented    value  ", "", "SHORT-END"]),
        *[f"Context paragraph {i:02d}: ordinary document text." for i in range(28)],
        "MOVE-BEFORE.",
        listing("moved", [f"MOVE-{i:03d}" for i in range(32)]),
        listing("long", [f"LONG-{i:03d}    unchanged content" for i in range(95)]),
        listing("screen", screen, "Wide ASCII screen"),
        "END-OF-DOCUMENT. See @lst:screen.",
    ])


@pytest.fixture
def pdf_tools():
    if not shutil.which("pandoc") or not shutil.which("xelatex"):
        pytest.skip("pandoc and xelatex are required")
    return pytest.importorskip("pymupdf", reason="install docsmith[pdf-test] for PDF geometry checks")


def test_real_pdf_listing_pagination_and_whitespace(tmp_path: Path, pdf_tools) -> None:
    create_pdf_document(tmp_path, pagination_markdown())
    result = build_document(tmp_path)
    pdf = pdf_tools.open(result.output_path)
    texts = [page.get_text() for page in pdf]

    def page_of(text: str) -> int:
        return next(i for i, contents in enumerate(texts) if text in contents)

    assert page_of("SHORT-BEFORE") == page_of("SHORT-START") == page_of("SHORT-END")
    assert page_of("MOVE-000") == page_of("MOVE-031") == page_of("Listing 2: moved")
    assert page_of("MOVE-000") == page_of("MOVE-BEFORE") + 1
    assert page_of("LONG-000") == page_of("Listing 3: long")
    assert page_of("LONG-000") == page_of("MOVE-031")  # use remaining space
    assert page_of("LONG-094") > page_of("LONG-000")
    full_text = "\n".join(texts)
    assert "See Listing 1, Listing 2, Listing 3 and Listing 4." in full_text
    assert "See Listing 4." in full_text
    for i in range(95):
        assert full_text.count(f"LONG-{i:03d}") == 1
    assert all(text.strip() for text in texts)  # no blank pages
    # Check every visible character against the A4 content rectangle, including
    # long-listing continuation pages; a successful TeX exit alone is insufficient.
    margin = 25 * 72 / 25.4
    for page in pdf:
        assert page.rect.width == pytest.approx(210 * 72 / 25.4, abs=1)
        for word in page.get_text("words"):
            assert word[0] >= margin - 1
            assert word[2] <= page.rect.width - margin + 1
            assert word[1] >= margin - 2
            assert word[3] <= page.rect.height - margin + 2

    short_page = pdf[page_of("SHORT-START")]
    lines = [line for block in short_page.get_text("dict")["blocks"]
             if "lines" in block for line in block["lines"]]
    code = [line for line in lines if any("indented" in s["text"] for s in line["spans"])][0]
    # PDF extractors may split a line at a large gap; measure actual glyph
    # positions below rather than assuming an extractor reconstructs spaces.
    assert "indented" in "".join(s["text"] for s in code["spans"])
    assert all("mono" in s["font"].lower() or "tt" in s["font"].lower() for s in code["spans"])
    start = short_page.search_for("SHORT-START")[0]
    end = short_page.search_for("SHORT-END")[0]
    indent = short_page.search_for("indented")[0]
    value = short_page.search_for("value")[0]
    cell_width = start.width / len("SHORT-START")
    assert indent.x0 - start.x0 == pytest.approx(2 * cell_width, abs=0.1)
    assert value.x0 - indent.x1 == pytest.approx(4 * cell_width, abs=0.1)
    assert end.y0 - start.y0 == pytest.approx(36, abs=0.5)  # includes the blank line
    screen_page = pdf[page_of("APPLICATION / OVERVIEW")]
    border = screen_page.search_for("+" + "-" * 84 + "+")[0]
    assert border.width > 0.9 * (screen_page.rect.width - 2 * margin)


def test_real_pdf_rejects_overwide_listing(tmp_path: Path, pdf_tools) -> None:
    create_pdf_document(tmp_path, listing("wide", ["X" * 160]))
    with pytest.raises(PandocRenderError, match="Listing lst:wide line 1 exceeds text width"):
        build_document(tmp_path)
    assert not (tmp_path / "build/.docsmith-state.json").exists()


def test_template_controls_listing_name_and_font(tmp_path: Path, pdf_tools) -> None:
    create_pdf_document(tmp_path, "See @lst:custom.\n\n" + listing("custom", ["CUSTOM"]), style=(
        "\\newcommand{\\docsmithlistingname}{Codevoorbeeld}\n"
        "\\newcommand{\\docsmithlistingfont}{\\ttfamily\\small}\n"
    ))
    pdf = pdf_tools.open(build_document(tmp_path).output_path)
    assert "See Codevoorbeeld 1." in pdf[0].get_text()
    assert "Codevoorbeeld 1: custom" in pdf[0].get_text()


def test_filter_preserves_literal_characters_and_ordinary_code() -> None:
    if not shutil.which("pandoc"):
        pytest.skip("pandoc is required")
    markdown = listing("literal", ['  a  b  ', '', '\\end{verbatim} # $ % & _ { } ~ ^', '\tx'])
    result = subprocess.run(
        ["pandoc", "-f", "markdown", "-t", "latex", "--preserve-tabs",
         "--lua-filter", str(cross_reference_filter_path())],
        input=markdown + '\n\n```text\nordinary\n```\n', text=True, capture_output=True, check=True,
    )
    assert "\\char92\\relax " in result.stdout
    assert "\\kern\\fontdimen2\\font " * 4 + "\\char120\\relax " in result.stdout
    assert "\\docsmithlistingline{lst:literal}{2}{}" in result.stdout
    ordinary = subprocess.run(
        ["pandoc", "-f", "markdown", "-t", "latex"],
        input='```text\nordinary\n```\n', text=True, capture_output=True, check=True,
    ).stdout
    assert result.stdout.endswith(ordinary)


def test_build_rejects_duplicate_listings_before_rendering(tmp_path: Path) -> None:
    create_pdf_document(tmp_path, listing("same", ["a"]) + "\n\n" + listing("same", ["b"]))
    with pytest.raises(ValueError, match="Duplicate cross-reference ID"):
        build_document(tmp_path)
    assert not (tmp_path / "build").exists()


def test_listing_assembly_and_filter_fingerprint(tmp_path: Path) -> None:
    markdown = listing("source", ["  a  b  ", "", "<!-- APPENDIX -->", "\tvalue"])
    create_pdf_document(tmp_path, markdown)
    assert markdown in assemble_markdown(tmp_path)
    inputs = collect_fingerprint_inputs(tmp_path, load_document_config(tmp_path / "spec.yaml"))
    assert any(item.path == cross_reference_filter_path() for item in inputs)


def test_real_pdf_rejects_impossible_caption(tmp_path: Path, pdf_tools) -> None:
    create_pdf_document(tmp_path, listing("caption", ["first"], "caption " * 1500))
    with pytest.raises(PandocRenderError, match="caption and first line exceed"):
        build_document(tmp_path)


def test_crossrefs_run_before_citeproc_from_template_defaults(tmp_path: Path) -> None:
    if not shutil.which("pandoc"):
        pytest.skip("pandoc is required")
    create_pdf_document(tmp_path, "See @lst:example and [@source].\n\n" + listing("example", ["code"]))
    defaults = tmp_path / "templates/plain/defaults.yaml"
    defaults.write_text(defaults.read_text() + "citeproc: true\n")
    spec = tmp_path / "spec.yaml"
    spec.write_text(spec.read_text() + "citations:\n  bibliography: references.bib\n")
    (tmp_path / "references.bib").write_text('@book{source, title={Reference Book}, author={Example, Alice}, year={2026}}')
    config = load_document_config(spec)
    output = tmp_path / "result.tex"
    from unittest.mock import patch
    from docsmith.renderer.pandoc import render_pdf
    run = subprocess.run
    results = []

    def capture(command, **kwargs):
        # Exercise render_pdf's real defaults preparation but inspect LaTeX.
        command[command.index("-o") + 1] = str(output)
        result = run(command, **kwargs)
        results.append(result)
        return result

    with patch("docsmith.renderer.pandoc.subprocess.run", side_effect=capture):
        render_pdf(tmp_path / "sections/body.md", tmp_path / "result.pdf",
                   document_root=tmp_path, config=config)
    result = results[-1]
    assert "citation" not in result.stderr.lower()
    assert r"\docsmithlistingname~\ref{lst:example}" in output.read_text()
    assert "Reference Book" in output.read_text()
