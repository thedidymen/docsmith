from pathlib import Path

import pytest

from docsmith.config import load_document_config
from docsmith.core.crossrefs import (
    scan_markdown_cross_references,
    validate_markdown_cross_references,
)


def _create_document(document_root: Path, markdown_lines: list[str]) -> None:
    sections_dir = document_root / "sections"
    sections_dir.mkdir(parents=True)
    (sections_dir / "10_body.md").write_text("\n".join(markdown_lines) + "\n", encoding="utf-8")
    (document_root / "spec.yaml").write_text(
        "\n".join(
            [
                "project:",
                "  template: templates/technical_report",
                "metadata:",
                "  title: Cross Reference Example",
                "document:",
                "  main_matter:",
                "    - 10_body.md",
            ]
        ),
        encoding="utf-8",
    )


def test_scan_markdown_cross_references_discovers_figure_table_and_references(
    tmp_path: Path,
) -> None:
    document_root = tmp_path / "document"
    _create_document(
        document_root,
        [
            "Zie @fig:registratieproces.",
            "",
            "![Procesdiagram](assets/generated/registratieproces.png){#fig:registratieproces width=80%}",
            "",
            "| Scenario | Resultaat |",
            "|---|---|",
            "| Geldige invoer | Vastgelegd |",
            "",
            "Table: Resultaten van validatiescenario's {#tbl:validatie}",
            "",
            "Zie @tbl:validatie.",
        ],
    )
    config = load_document_config(document_root / "spec.yaml")

    scan_result = scan_markdown_cross_references(document_root, config)

    assert [target.kind for target in scan_result.targets] == ["figure", "table"]
    assert [target.target_id for target in scan_result.targets] == [
        "fig:registratieproces",
        "tbl:validatie",
    ]
    assert [reference.target_id for reference in scan_result.references] == [
        "fig:registratieproces",
        "tbl:validatie",
    ]


def test_scan_markdown_cross_references_accepts_colon_table_caption(tmp_path: Path) -> None:
    document_root = tmp_path / "document"
    _create_document(
        document_root,
        [
            "See @tbl:requirements.",
            "",
            "| ID | Requirement | Status |",
            "|---|---|---|",
            "| R-01 | Descriptive content | Must |",
            "",
            ': Requirements {#tbl:requirements column-widths="15,70,15"}',
        ],
    )
    config = load_document_config(document_root / "spec.yaml")

    detail = validate_markdown_cross_references(document_root, config)

    assert detail == "Validated 1 cross-reference target(s) and 1 reference(s)"


def test_validate_markdown_cross_references_accepts_caption_without_id(tmp_path: Path) -> None:
    document_root = tmp_path / "document"
    _create_document(
        document_root,
        [
            "![Procesdiagram](assets/generated/registratieproces.png){width=80%}",
            "",
            "| Scenario | Resultaat |",
            "|---|---|",
            "| Geldige invoer | Vastgelegd |",
            "",
            "Table: Resultaten van validatiescenario's",
        ],
    )
    config = load_document_config(document_root / "spec.yaml")

    detail = validate_markdown_cross_references(document_root, config)

    assert detail == "No figure/table/listing cross-reference authoring detected"


def test_validate_markdown_cross_references_rejects_duplicate_ids(tmp_path: Path) -> None:
    document_root = tmp_path / "document"
    _create_document(
        document_root,
        [
            "![Procesdiagram A](a.png){#fig:registratieproces}",
            "![Procesdiagram B](b.png){#fig:registratieproces}",
        ],
    )
    config = load_document_config(document_root / "spec.yaml")

    try:
        validate_markdown_cross_references(document_root, config)
    except ValueError as exc:
        message = str(exc)
    else:
        raise AssertionError("Expected duplicate cross-reference IDs to fail validation")

    assert "Duplicate cross-reference ID `fig:registratieproces`" in message


def test_validate_markdown_cross_references_rejects_invalid_target_ids(tmp_path: Path) -> None:
    document_root = tmp_path / "document"
    _create_document(
        document_root,
        [
            "![Procesdiagram](a.png){#figure:registratieproces}",
            "",
            "Table: Resultaten van validatiescenario's {#tbl:Validatie}",
        ],
    )
    config = load_document_config(document_root / "spec.yaml")

    try:
        validate_markdown_cross_references(document_root, config)
    except ValueError as exc:
        message = str(exc)
    else:
        raise AssertionError("Expected invalid cross-reference IDs to fail validation")

    assert "Invalid figure ID `figure:registratieproces`" in message
    assert "Invalid table ID `tbl:Validatie`" in message


def test_validate_markdown_cross_references_rejects_missing_targets(tmp_path: Path) -> None:
    document_root = tmp_path / "document"
    _create_document(
        document_root,
        [
            "Zie @fig:registratieproces.",
            "Zie @tbl:validatie.",
            "",
            "![Procesdiagram](a.png){#fig:ander-doel}",
        ],
    )
    config = load_document_config(document_root / "spec.yaml")

    try:
        validate_markdown_cross_references(document_root, config)
    except ValueError as exc:
        message = str(exc)
    else:
        raise AssertionError("Expected missing cross-reference targets to fail validation")

    assert "Missing cross-reference target `fig:registratieproces`" in message
    assert "Missing cross-reference target `tbl:validatie`" in message


@pytest.mark.parametrize("fence", ["```", "~~~~"])
def test_listing_targets_ignore_literal_code(tmp_path: Path, fence: str) -> None:
    _create_document(tmp_path, [
        "See @lst:screen and `@lst:literal`.",
        f'{fence}{{#lst:screen .text caption="Screen #not-an-id"}}',
        "    @lst:literal", "![Not a figure](x.png){#fig:fake}",
        "Table: Not a table {#tbl:fake}", "```" if fence == "~~~~" else "~~~",
        fence, "", "```text", "@lst:also-literal", "```",
    ])
    config = load_document_config(tmp_path / "spec.yaml")
    result = scan_markdown_cross_references(tmp_path, config)
    assert [(t.kind, t.target_id) for t in result.targets] == [("listing", "lst:screen")]
    assert [r.target_id for r in result.references] == ["lst:screen"]
    assert validate_markdown_cross_references(tmp_path, config).startswith("Validated 1")


@pytest.mark.parametrize(("markdown", "message"), [
    ('```{#lst:Bad .text caption="Bad"}\nx\n```', "Invalid listing ID"),
    ('```{#lst: .text caption="Bad"}\nx\n```', "Invalid listing ID"),
    ('```{#code:name .text caption="Bad"}\nx\n```', "Invalid listing ID"),
    ('```{.text caption="Bad"}\nx\n```', "Invalid listing ID"),
    ('```{#lst:one .text}\nx\n```', "requires a nonempty caption"),
    ('```{#lst:one .text caption="  "}\nx\n```', "requires a nonempty caption"),
    ("See @lst:missing.", "Missing cross-reference target `lst:missing`"),
    ("See @lst:Bad.", "Invalid cross-reference target"),
    ('```{#lst:one caption="One"}\nx\n```\n\n'
     '```{#lst:one caption="Two"}\ny\n```', "Duplicate cross-reference ID"),
])
def test_invalid_listings(tmp_path: Path, markdown: str, message: str) -> None:
    _create_document(tmp_path, markdown.splitlines())
    with pytest.raises(ValueError, match=message):
        validate_markdown_cross_references(tmp_path, load_document_config(tmp_path / "spec.yaml"))


def test_ordinary_code_ids_are_unchanged(tmp_path: Path) -> None:
    _create_document(tmp_path, ['```{#example .python}', 'print("hello")', '```'])
    assert not scan_markdown_cross_references(
        tmp_path, load_document_config(tmp_path / "spec.yaml")
    ).has_authoring
