"""Build-managed diagram rendering helpers."""

from __future__ import annotations

import shutil
import subprocess
import importlib.util
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from docsmith.config import DiagramConfig, DocsmithConfig
from docsmith.core.paths import resolve_document_path


class DiagramRenderError(RuntimeError):
    """Raised when diagram rendering fails."""


@dataclass(frozen=True)
class RenderedDiagram:
    """A generated diagram asset produced during build."""

    diagram_id: str
    source_path: Path
    output_path: Path


def diagram_renderer_code_path() -> Path:
    """Return the engine-owned diagram renderer helper path."""
    return Path(__file__).resolve()


def build_managed_diagram_output_path(build_dir: Path, declared_output: str | Path) -> Path:
    """Map a declared output path to its build-managed location."""
    output_relative = Path(declared_output)
    if output_relative.is_absolute():
        raise DiagramRenderError(
            f"Diagram output path must be relative to the document build directory: {declared_output}"
        )

    build_root = build_dir.resolve()
    output_path = (build_root / output_relative).resolve()
    if not output_path.is_relative_to(build_root):
        raise DiagramRenderError(
            f"Diagram output path must stay within the document build directory: {declared_output}"
        )

    return output_path


def require_python_diagram_trust(config: DocsmithConfig, allowed: bool) -> None:
    """Reject executable document content unless this invocation trusts it."""
    if not allowed and any(d.type == "matplotlib" for d in config.diagrams):
        raise DiagramRenderError(
            "Matplotlib diagrams execute Python code. Review the scripts and their "
            "dependencies, then pass --allow-python-diagrams for this trusted build. "
            "Scripts run with your permissions; this is not a sandbox."
        )


def matplotlib_style_path(document_root: Path, config: DocsmithConfig) -> Path | None:
    """Resolve the optional, template-owned Matplotlib style contract."""
    root = resolve_document_path(config.project.template, document_root).resolve()
    style = root / "matplotlib.mplstyle"
    if not style.exists() and not style.is_symlink():
        return None
    if not style.is_file() or not style.resolve().is_relative_to(root):
        raise DiagramRenderError(f"Matplotlib style must be a file inside the active template: {style}")
    return style.resolve()


def validate_diagram_files(document_root: Path, build_dir: Path, config: DocsmithConfig) -> None:
    """Validate file contracts without importing or executing document scripts."""
    outputs: dict[Path, DiagramConfig] = {}
    for diagram in config.diagrams:
        source = resolve_document_path(diagram.source, document_root)
        if not source.is_file():
            raise FileNotFoundError(f"Diagram source file not found: {source}")
        output = build_managed_diagram_output_path(build_dir, diagram.output)
        previous = outputs.get(output)
        if previous and "matplotlib" in (diagram.type, previous.type):
            raise DiagramRenderError(f"Conflicting diagram output path: {diagram.output}")
        outputs[output] = diagram
        if diagram.type == "matplotlib":
            if source.suffix != ".py" or output.suffix.lower() != ".png":
                raise DiagramRenderError(f"Matplotlib diagram `{diagram.id}` requires .py source and .png output")
            for path in [source, *(resolve_document_path(p, document_root) for p in diagram.inputs)]:
                if not path.is_file() or not path.resolve().is_relative_to(document_root.resolve()):
                    raise DiagramRenderError(f"Matplotlib input must be a file inside the document root: {path}")
            matplotlib_style_path(document_root, config)
        elif diagram.inputs:
            raise DiagramRenderError("Diagram inputs are supported only for Matplotlib")


def matplotlib_available() -> bool:
    """Check availability without importing optional Matplotlib."""
    return importlib.util.find_spec("matplotlib") is not None


def _render_matplotlib_diagram(
    document_root: Path, build_dir: Path, config: DocsmithConfig, diagram: DiagramConfig,
) -> RenderedDiagram:
    """Execute a trusted script and publish only a verified, newly generated PNG."""
    if not matplotlib_available():
        raise DiagramRenderError("Matplotlib is required: install 'docsmith[matplotlib]' in Docsmith's Python environment.")
    source = resolve_document_path(diagram.source, document_root).resolve()
    output = build_managed_diagram_output_path(build_dir, diagram.output)
    style = matplotlib_style_path(document_root, config)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="docsmith-matplotlib-", dir=build_dir) as temporary:
        work = Path(temporary).resolve()
        generated = work / "diagram.png"
        command = [sys.executable, "-I", str(source), "--output", str(generated)]
        if style is not None:
            command.extend(["--style", str(style)])
        env = dict(os.environ, MPLBACKEND="Agg", MPLCONFIGDIR=str(work / "config"))
        try:
            subprocess.run(command, cwd=work, env=env, check=True, capture_output=True,
                           text=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            raise DiagramRenderError(
                f"Matplotlib rendering failed for `{diagram.id}` ({source}): "
                f"{exc.stderr or exc.stdout or f'exit status {exc.returncode}'}"
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise DiagramRenderError(f"Matplotlib diagram `{diagram.id}` exceeded the 120-second timeout") from exc
        except OSError as exc:
            raise DiagramRenderError(f"Could not run Matplotlib diagram `{diagram.id}`: {exc}") from exc
        if generated.is_symlink() or not generated.is_file():
            raise DiagramRenderError(f"Matplotlib diagram `{diagram.id}` did not generate the expected PNG (--output)")
        try:
            from PIL import Image

            with Image.open(generated) as image:
                if image.format != "PNG":
                    raise ValueError("output is not PNG")
                image.verify()
        except (OSError, ValueError, SyntaxError) as exc:
            raise DiagramRenderError(f"Matplotlib diagram `{diagram.id}` produced an invalid PNG: {exc}") from exc
        generated.replace(output)
    return RenderedDiagram(diagram.id, source, output)


def _render_mermaid_diagram(
    document_root: Path,
    build_dir: Path,
    diagram: DiagramConfig,
) -> RenderedDiagram:
    """Render one Mermaid diagram declaration with Mermaid CLI."""
    mmdc_path = shutil.which("mmdc")
    if mmdc_path is None:
        raise DiagramRenderError(
            "Mermaid diagrams are declared, but `mmdc` is not available on PATH. "
            "Install Mermaid CLI to build documents with declared Mermaid diagrams."
        )

    source_path = resolve_document_path(diagram.source, document_root)
    output_path = build_managed_diagram_output_path(build_dir, diagram.output)

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise DiagramRenderError(
            f"Could not create the build-managed diagram output directory: {output_path.parent}"
        ) from exc

    command = [
        mmdc_path,
        "-i",
        str(source_path),
        "-o",
        str(output_path),
    ]

    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        details: list[str] = [f"Mermaid rendering failed for diagram `{diagram.id}`."]
        if exc.stderr and exc.stderr.strip():
            details.append(f"stderr: {exc.stderr.strip()}")
        if exc.stdout and exc.stdout.strip():
            details.append(f"stdout: {exc.stdout.strip()}")
        raise DiagramRenderError(" ".join(details)) from exc
    except FileNotFoundError as exc:
        raise DiagramRenderError(
            "Could not start Mermaid CLI (`mmdc`). Install Mermaid CLI and ensure it is on PATH."
        ) from exc

    return RenderedDiagram(
        diagram_id=diagram.id,
        source_path=source_path,
        output_path=output_path,
    )


def render_declared_diagrams(
    document_root: Path,
    build_dir: Path,
    config: DocsmithConfig,
    *,
    allow_python_diagrams: bool = False,
) -> list[RenderedDiagram]:
    """Render all declared diagrams into the build directory."""
    rendered: list[RenderedDiagram] = []
    require_python_diagram_trust(config, allow_python_diagrams)
    validate_diagram_files(document_root, build_dir, config)

    for diagram in config.diagrams:
        if diagram.type == "matplotlib":
            rendered.append(_render_matplotlib_diagram(document_root, build_dir, config, diagram))
            continue
        if diagram.type != "mermaid":
            raise DiagramRenderError(f"Unsupported declared diagram type during build: {diagram.type}")
        if diagram.format != "png":
            raise DiagramRenderError(
                f"Unsupported declared Mermaid output format during build: {diagram.format}"
            )
        rendered.append(_render_mermaid_diagram(document_root, build_dir, diagram))

    return rendered
