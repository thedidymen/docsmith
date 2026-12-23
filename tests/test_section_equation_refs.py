"""Section/equation validation and real PDF numbering/link integration."""

from pathlib import Path
import shutil
import subprocess

import pytest

from docsmith.config import load_document_config
from docsmith.core.crossrefs import validate_markdown_cross_references
from docsmith.core.builder import build_document
from docsmith.renderer.pandoc import PandocRenderError, cross_reference_filter_path


def create_document(root: Path, *, documentclass="article", language="english", extra=""):
    (root / "sections").mkdir(parents=True, exist_ok=True)
    (root / "template").mkdir(exist_ok=True)
    (root / "template/defaults.yaml").write_text(
        "from: markdown\npdf-engine: xelatex\nnumber-sections: true\nciteproc: true\n"
        f"top-level-division: {'chapter' if documentclass == 'report' else 'section'}\n"
    )
    (root / "template/template.tex").write_text(
        f"\\documentclass[a4paper]{{{documentclass}}}\n"
        f"\\usepackage[{language}]{{babel}}\n"
        "\\usepackage{hyperref}\n\\usepackage{amsmath}\n"
        + extra + "\n\\begin{document}\n$body$\n\\end{document}\n"
    )
    (root / "spec.yaml").write_text(
        "project:\n  template: template\nmetadata:\n  title: References\n"
        "document:\n  main_matter: [body.md, references.md]\n  appendices: [appendix.md]\n"
        "versioning:\n  include_git_hash: false\n"
    )
    (root / "sections/body.md").write_text(
        "# Requirements {#sec:requirements}\n\n"
        "## Details {#sec:details}\n\n### Constraint {#sec:constraint}\n\n"
        "$$\nS = \\sum_{i=1}^{3} w_i x_i\n$$ {#eq:score}\n\n"
        "$$z = 17$$\n"
    )
    (root / "sections/references.md").write_text(
        "See @sec:requirements, @sec:details and @sec:constraint.\n\n"
        "See @eq:score and @eq:appendix.\n\nSee @sec:appendix.\n"
    )
    (root / "sections/appendix.md").write_text(
        "# Supplement {#sec:appendix}\n\nBack to @sec:requirements.\n\n"
        "$$a = 2$$ {#eq:appendix}\n"
    )
    return load_document_config(root / "spec.yaml")


@pytest.mark.parametrize("markdown,message", [
    ("# Bad {#sec:Bad}\n", "Invalid section ID"),
    ("$$x=1$$ {#eq:Bad}\n", "Invalid equation ID"),
    ("# A {#sec:duplicate}\n\n# B {#sec:duplicate}\n", "Duplicate cross-reference"),
    ("$$a=1$$ {#eq:duplicate}\n\n$$b=2$$ {#eq:duplicate}\n", "Duplicate cross-reference"),
    ("See @sec:missing and @eq:missing.\n", "Missing cross-reference"),
    ("# Hidden {#sec:hidden .unnumbered}\n\nSee @sec:hidden.\n", "no valid numbering"),
    ("# Hidden {#sec:hidden -}\n\nSee @sec:hidden.\n", "no valid numbering"),
])
def test_invalid_authoring_reports_source(tmp_path, markdown, message):
    config = create_document(tmp_path)
    (tmp_path / "sections/references.md").write_text("")
    (tmp_path / "sections/appendix.md").write_text("")
    (tmp_path / "sections/body.md").write_text(markdown)
    with pytest.raises(ValueError, match=message) as error:
        validate_markdown_cross_references(tmp_path, config)
    assert "body.md:" in str(error.value)


def test_validation_crosses_files_and_ignores_literals(tmp_path):
    config = create_document(tmp_path)
    path = tmp_path / "sections/references.md"
    path.write_text(path.read_text() + "\n`@sec:literal`\n\n```text\n$$x$$ {#eq:score}\n@eq:literal\n```\n")
    assert validate_markdown_cross_references(tmp_path, config) == "Validated 6 cross-reference target(s) and 7 reference(s)"


def test_disabled_numbering_is_rejected_before_render(tmp_path):
    config = create_document(tmp_path)
    defaults = tmp_path / "template/defaults.yaml"
    defaults.write_text(defaults.read_text().replace("number-sections: true", "number-sections: false"))
    with pytest.raises(ValueError, match="no valid numbering"):
        validate_markdown_cross_references(tmp_path, config)


@pytest.fixture
def pdf_tools():
    if not shutil.which("pandoc") or not shutil.which("xelatex"):
        pytest.skip("Pandoc and XeLaTeX required")
    return pytest.importorskip("pymupdf")


@pytest.mark.parametrize("documentclass,language", [("article", "english"), ("report", "english"), ("report", "dutch")])
def test_real_pdf_native_numbers_appendices_and_links(tmp_path, pdf_tools, documentclass, language):
    create_document(tmp_path, documentclass=documentclass, language=language)
    result = build_document(tmp_path)
    pdf = pdf_tools.open(result.output_path)
    text = "\n".join(page.get_text() for page in pdf)
    assert "sec:" not in text and "eq:" not in text and "??" not in text
    assert "1.1" in text and "1.1.1" in text
    if documentclass == "report":
        assert "(1.1)" in text and "(A.1)" in text
    else:
        assert "(1)" in text and "(2)" in text
        assert "(3)" not in text  # unlabelled display math did not increment
    assert ("Appendix A" if language == "english" else "Bijlage A") in text
    links = [link for page in pdf for link in page.get_links()
             if link["kind"] in (pdf_tools.LINK_GOTO, pdf_tools.LINK_NAMED)]
    assert len(links) == 7
    assert all(0 <= link["page"] < len(pdf) for link in links)


def test_real_pdf_renumbers_after_structural_change(tmp_path, pdf_tools):
    create_document(tmp_path)
    body = tmp_path / "sections/body.md"
    body.write_text("# New chapter\n\n$$q=0$$ {#eq:first}\n\n" + body.read_text())
    pdf = pdf_tools.open(build_document(tmp_path).output_path)
    text = "\n".join(page.get_text() for page in pdf)
    assert "section 2" in text and "Equation 2" in text
    assert "(3)" in text


@pytest.mark.parametrize("style", ["short", "long", "custom"])
def test_template_section_reference_style_and_full_links(tmp_path, pdf_tools, style):
    overrides = {
        "short": "",
        "long": r"\newcommand{\docsmithsectionref}[1]{\docsmithsectionreflong{#1}}",
        "custom": r"\newcommand{\docsmithsectionref}[1]{\hyperref[#1]{Custom~\ref*{#1}}}",
    }
    create_document(tmp_path, documentclass="report", language="dutch", extra=overrides[style])
    body = tmp_path / "sections/body.md"
    body.write_text(body.read_text().replace("Details", "Beoordeling van de *oplossingen* & 50%"))
    appendix = tmp_path / "sections/appendix.md"
    appendix.write_text(appendix.read_text().replace("Supplement", "Interview Academy Attendance"))
    # Separate source file; the appendix reference is a forward reference.
    (tmp_path / "sections/references.md").write_text("@sec:details.\n\n@sec:appendix.\n")
    with pdf_tools.open(build_document(tmp_path).output_path) as pdf:
        page = pdf[0]
        expected = [
            "paragraaf 1.1 - Beoordeling van de oplossingen & 50%",
            "Bijlage A - Interview Academy Attendance",
        ] if style == "long" else (
            ["Custom 1.1", "Custom A"] if style == "custom" else ["paragraaf 1.1", "Bijlage A"]
        )
        links = page.get_links()
        assert len(links) == 2  # one annotation per complete, single-line reference
        for link, label, destination in zip(links, expected, [0, 1]):
            # Use word centers: TeX link rectangles can touch the preceding line.
            linked_text = " ".join(
                word[4].rstrip(".") for word in page.get_text("words")
                if pdf_tools.Point((word[0] + word[2]) / 2, (word[1] + word[3]) / 2)
                in link["from"]
            )
            assert linked_text == label
            assert link["page"] == destination
        assert "??" not in page.get_text()


def test_long_reference_updates_after_heading_rename(tmp_path, pdf_tools):
    create_document(tmp_path, extra=r"\newcommand{\docsmithsectionref}[1]{\docsmithsectionreflong{#1}}")
    build_document(tmp_path)
    body = tmp_path / "sections/body.md"
    body.write_text(body.read_text().replace("Requirements", "Updated requirements"))
    with pdf_tools.open(build_document(tmp_path).output_path) as pdf:
        text = " ".join(page.get_text() for page in pdf)
        assert "section 1 - Updated requirements" in text
        assert "section 1 - Requirements" not in text


def test_template_suppressed_numbering_fails_in_pdf(tmp_path, pdf_tools):
    create_document(tmp_path, extra="\\setcounter{secnumdepth}{0}")
    with pytest.raises(PandocRenderError, match="no valid numbering"):
        build_document(tmp_path)


def test_new_references_do_not_change_bibliography_citations(tmp_path):
    if not shutil.which("pandoc"):
        pytest.skip("Pandoc required")
    bibliography = tmp_path / "references.bib"
    bibliography.write_text('@book{example, title={Reference Book}, author={Example, Alice}, year={2026}}')
    source = "# Heading {#sec:test}\n\nSee @sec:test, @eq:test and [@example].\n\n$$x=1$$ {#eq:test}\n"
    result = subprocess.run(
        ["pandoc", "-f", "markdown", "-t", "latex", "--number-sections",
         "--lua-filter", str(cross_reference_filter_path()), "--citeproc", "--bibliography", str(bibliography)],
        input=source, text=True, capture_output=True, check=True,
    )
    assert "not found" not in result.stderr
    assert r"\docsmithsectionref{sec:test}" in result.stdout
    assert r"\docsmithmathref{eq:test}" in result.stdout
    assert "Reference Book" in result.stdout
