"""Conservative cross-reference scanning for supported Markdown document elements."""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass
from pathlib import Path

from docsmith.config import DocsmithConfig, template_numbers_sections
from docsmith.core.discovery import resolve_document_structure

ID_NAME_PATTERN = r"[a-z0-9][a-z0-9_-]*"
FIGURE_ID_PATTERN = re.compile(rf"^fig:{ID_NAME_PATTERN}$")
TABLE_ID_PATTERN = re.compile(rf"^tbl:{ID_NAME_PATTERN}$")
LISTING_ID_PATTERN = re.compile(rf"^lst:{ID_NAME_PATTERN}$")
ID_PATTERNS = {"figure": FIGURE_ID_PATTERN, "table": TABLE_ID_PATTERN, "listing": LISTING_ID_PATTERN}
PREFIXES = {"figure": "fig:", "table": "tbl:", "listing": "lst:"}
ID_PATTERNS.update({kind: re.compile(rf"^{prefix}:{ID_NAME_PATTERN}$")
                    for kind, prefix in (("section", "sec"), ("equation", "eq"))})
PREFIXES.update(section="sec:", equation="eq:")
REFERENCE_PATTERN = re.compile(r"(?<![\\\w])@(?P<raw>(?:fig|tbl|lst|sec|eq):[A-Za-z0-9_-]*)")
HEADING_PATTERN = re.compile(r"^ {0,3}#{1,6}\s+.*?\{(?P<attrs>[^}]+)\}\s*(?:#+\s*)?$")
FENCE_PATTERN = re.compile(r"^ {0,3}(?P<fence>`{3,}|~{3,})(?P<attrs>.*)$")
INLINE_CODE_PATTERN = re.compile(r"(`+).*?(?<!`)\1(?!`)")
IMAGE_WITH_ATTRIBUTES_PATTERN = re.compile(r"!\[[^\]]*]\([^)]+\)\{(?P<attrs>[^}]*)\}")
ATTRIBUTE_ID_PATTERN = re.compile(r"#(?P<raw>[^\s}]+)")
TABLE_CAPTION_PATTERN = re.compile(r"^(?:Table:\s+|:\s+).*\{(?P<attrs>[^}]*)\}\s*$")


@dataclass(frozen=True)
class CrossReferenceTarget:
    """A discovered reference target with its source location and numbering status."""

    kind: str
    target_id: str
    path: Path
    line_number: int
    caption: str | None = None
    numbered: bool = True


@dataclass(frozen=True)
class CrossReferenceUsage:
    """A discovered cross-reference in source Markdown prose."""

    target_id: str
    path: Path
    line_number: int


@dataclass(frozen=True)
class CrossReferenceScanResult:
    """Discovered cross-reference targets and usages for a document."""

    targets: tuple[CrossReferenceTarget, ...]
    references: tuple[CrossReferenceUsage, ...]

    @property
    def has_authoring(self) -> bool:
        """Return whether any supported cross-reference authoring was found."""
        return bool(self.targets or self.references)


def _extract_attribute_id(attributes: str) -> str | None:
    """Return the first attribute ID in a Pandoc-style attribute block."""
    match = ATTRIBUTE_ID_PATTERN.search(attributes)
    if match is None:
        return None
    return match.group("raw")


def scan_markdown_cross_references(
    document_root: Path,
    config: DocsmithConfig,
) -> CrossReferenceScanResult:
    """Scan resolved Markdown sources for supported IDs and references.

    The scanner is intentionally conservative. It supports only the authoring
    patterns documented in ``docs/design-cross-references.md``:

    - figures on a single line using Markdown image syntax plus attributes
    - tables using a single-line ``: ... {#tbl:...}`` or legacy
      ``Table: ... {#tbl:...}`` caption
    - standalone fenced listings with ``lst:`` IDs and captions
    - ATX headings with ``sec:`` IDs and tagged display math with ``eq:`` IDs
    - prose references to supported namespaces
    """
    structure = resolve_document_structure(document_root, config)
    targets: list[CrossReferenceTarget] = []
    references: list[CrossReferenceUsage] = []

    for markdown_path in structure.files:
        content = markdown_path.read_text(encoding="utf-8")
        fence: str | None = None
        in_math = False
        for line_number, line in enumerate(content.splitlines(), start=1):
            fence_match = FENCE_PATTERN.match(line)
            if fence is not None:
                if (fence_match and fence_match.group("fence")[0] == fence[0]
                        and len(fence_match.group("fence")) >= len(fence)
                        and not fence_match.group("attrs").strip()):
                    fence = None
                continue
            if fence_match:
                fence = fence_match.group("fence")
                attributes = fence_match.group("attrs").strip()
                if attributes.startswith("{") and attributes.endswith("}"):
                    try:
                        tokens = shlex.split(attributes[1:-1])
                    except ValueError as exc:
                        raise ValueError(f"Invalid code attributes at {markdown_path}:{line_number}: {exc}") from exc
                    ids = [token[1:] for token in tokens if token.startswith("#")]
                    caption = next((token[8:] for token in tokens if token.startswith("caption=")), None)
                    if caption is not None or any(value.startswith("lst:") for value in ids):
                        if len(ids) > 1:
                            raise ValueError(f"Multiple listing IDs at {markdown_path}:{line_number}")
                        targets.append(CrossReferenceTarget(
                            kind="listing", target_id=ids[0] if ids else "",
                            path=markdown_path, line_number=line_number, caption=caption,
                        ))
                continue
            # Authoring examples and literal code must not create phantom targets.
            if line.startswith("    ") or line.startswith("\t"):
                continue
            line = INLINE_CODE_PATTERN.sub("", line)
            if in_math or line.lstrip().startswith("$$"):
                tail = line if in_math else line.lstrip()[2:]
                closing = re.search(r"(?<!\\)\$\$", tail)
                if closing:
                    attributes = re.fullmatch(r"\s*\{([^}]*)\}\s*", tail[closing.end():])
                    if attributes:
                        raw_id = _extract_attribute_id(attributes[1])
                        if raw_id is not None:
                            targets.append(CrossReferenceTarget(
                                "equation", raw_id, markdown_path, line_number,
                            ))
                    in_math = False
                else:
                    in_math = True
                continue
            heading = HEADING_PATTERN.match(line)
            if heading:
                attrs = heading.group("attrs")
                raw_id = _extract_attribute_id(attrs)
                if raw_id is not None and raw_id.startswith("sec:"):
                    targets.append(CrossReferenceTarget(
                        "section", raw_id, markdown_path, line_number,
                        numbered=not any(token in (".unnumbered", "-") for token in attrs.split()),
                    ))
            for image_match in IMAGE_WITH_ATTRIBUTES_PATTERN.finditer(line):
                raw_id = _extract_attribute_id(image_match.group("attrs"))
                if raw_id is None:
                    continue
                targets.append(
                    CrossReferenceTarget(
                        kind="figure",
                        target_id=raw_id,
                        path=markdown_path,
                        line_number=line_number,
                    )
                )

            table_match = TABLE_CAPTION_PATTERN.match(line.strip())
            if table_match is not None:
                raw_id = _extract_attribute_id(table_match.group("attrs"))
                if raw_id is not None:
                    targets.append(
                        CrossReferenceTarget(
                            kind="table",
                            target_id=raw_id,
                            path=markdown_path,
                            line_number=line_number,
                        )
                    )

            for reference_match in REFERENCE_PATTERN.finditer(line):
                references.append(
                    CrossReferenceUsage(
                        target_id=reference_match.group("raw"),
                        path=markdown_path,
                        line_number=line_number,
                    )
                )

    return CrossReferenceScanResult(targets=tuple(targets), references=tuple(references))


def validate_markdown_cross_references(
    document_root: Path,
    config: DocsmithConfig,
) -> str:
    """Validate supported cross-references and heading numbering in Markdown."""
    scan_result = scan_markdown_cross_references(document_root, config)

    target_index: dict[str, CrossReferenceTarget] = {}
    errors: list[str] = []

    for target in scan_result.targets:
        is_valid = ID_PATTERNS[target.kind].fullmatch(target.target_id)
        expected_prefix = PREFIXES[target.kind]

        if target.kind == "listing" and not (target.caption or "").strip():
            errors.append(f"Listing `{target.target_id}` requires a nonempty caption at {target.path}:{target.line_number}.")

        if is_valid is None:
            errors.append(
                (
                    f"Invalid {target.kind} ID `{target.target_id}` at "
                    f"{target.path}:{target.line_number}. "
                    f"{target.kind.capitalize()} IDs must start with `{expected_prefix}` "
                    "and use lowercase ASCII letters, digits, `_`, or `-` after the prefix."
                )
            )
            continue

        if target.target_id in target_index:
            original = target_index[target.target_id]
            errors.append(
                (
                    f"Duplicate cross-reference ID `{target.target_id}` at "
                    f"{target.path}:{target.line_number}; first defined at "
                    f"{original.path}:{original.line_number}."
                )
            )
            continue

        target_index[target.target_id] = target

    for reference in scan_result.references:
        pattern = next(pattern for kind, pattern in ID_PATTERNS.items()
                       if reference.target_id.startswith(PREFIXES[kind]))
        if pattern.match(reference.target_id) is None:
            errors.append(
                (
                    f"Invalid cross-reference target `{reference.target_id}` at "
                    f"{reference.path}:{reference.line_number}."
                )
            )
            continue

        if reference.target_id not in target_index:
            errors.append(
                (
                    f"Missing cross-reference target `{reference.target_id}` referenced at "
                    f"{reference.path}:{reference.line_number}."
                )
            )
        elif target_index[reference.target_id].kind == "section":
            target = target_index[reference.target_id]
            if not target.numbered or not template_numbers_sections(document_root, config):
                errors.append(
                    f"Section `{target.target_id}` at {target.path}:{target.line_number} "
                    f"has no valid numbering; referenced at {reference.path}:{reference.line_number}. "
                    "Enable number-sections in template defaults and use a numbered heading."
                )

    if errors:
        raise ValueError(" ".join(errors))

    if not scan_result.targets and not scan_result.references:
        return "No figure/table/listing cross-reference authoring detected"

    return (
        f"Validated {len(scan_result.targets)} cross-reference target(s) and "
        f"{len(scan_result.references)} reference(s)"
    )


def document_has_cross_reference_authoring(
    document_root: Path,
    config: DocsmithConfig,
) -> bool:
    """Return whether a document uses supported cross-reference syntax."""
    return scan_markdown_cross_references(document_root, config).has_authoring
