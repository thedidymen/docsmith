"""Trust, filesystem, fingerprint and real Matplotlib renderer contracts."""

from pathlib import Path
import shutil
import subprocess
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from docsmith.cli import app
from docsmith.config import load_document_config
from docsmith.core.builder import build_document
from docsmith.renderer.diagrams import (
    DiagramRenderError, render_declared_diagrams, validate_diagram_files,
)
from docsmith.versioning.fingerprint import compute_build_fingerprint


def document(tmp_path: Path):
    (tmp_path / "template").mkdir()
    (tmp_path / "template/template.tex").write_text("template")
    (tmp_path / "template/defaults.yaml").write_text("pdf-engine: xelatex\n")
    (tmp_path / "sections").mkdir()
    (tmp_path / "sections/body.md").write_text("# Chart\n")
    (tmp_path / "chart.py").write_text("raise RuntimeError('script executed')\n")
    (tmp_path / "data.csv").write_text("value\n1\n")
    (tmp_path / "spec.yaml").write_text(
        "project:\n  template: template\nmetadata:\n  title: Chart\n"
        "diagrams:\n  - id: chart\n    type: matplotlib\n    source: chart.py\n"
        "    inputs: [data.csv]\n    output: assets/generated/chart.png\n    format: png\n"
    )
    return load_document_config(tmp_path / "spec.yaml")


def test_trust_is_required_before_any_execution_or_build_files(tmp_path):
    config = document(tmp_path)
    with patch("docsmith.renderer.diagrams.subprocess.run") as run:
        with pytest.raises(DiagramRenderError, match="--allow-python-diagrams"):
            build_document(tmp_path)
        with pytest.raises(DiagramRenderError, match="--allow-python-diagrams"):
            render_declared_diagrams(tmp_path, tmp_path / "build", config)
        validate_diagram_files(tmp_path, tmp_path / "build", config)
        compute_build_fingerprint(tmp_path, config)
    run.assert_not_called()
    assert not (tmp_path / "build").exists()


def test_cli_passes_explicit_permission(tmp_path):
    with patch("docsmith.cli.build_document", side_effect=ValueError("stop")) as build:
        result = CliRunner().invoke(app, ["build", str(tmp_path), "--allow-python-diagrams"])
    assert result.exit_code == 1
    assert build.call_args.kwargs["allow_python_diagrams"] is True


@pytest.mark.parametrize("field,value", [
    ("source", "data.csv"), ("source", "missing.py"),
    ("output", "../escaped.png"), ("output", "/tmp/escaped.png"),
    ("output", "wrong.svg"), ("inputs", ["missing.csv"]),
])
def test_invalid_files_and_outputs(tmp_path, field, value):
    config = document(tmp_path)
    setattr(config.diagrams[0], field, value)
    with pytest.raises((DiagramRenderError, FileNotFoundError)):
        validate_diagram_files(tmp_path, tmp_path / "build", config)


def test_symlink_output_escape_is_rejected(tmp_path):
    config = document(tmp_path)
    (tmp_path / "build").mkdir()
    (tmp_path / "build/assets").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(DiagramRenderError, match="must stay within"):
        validate_diagram_files(tmp_path, tmp_path / "build", config)


def test_code_data_and_template_style_affect_fingerprint(tmp_path):
    config = document(tmp_path)
    previous = compute_build_fingerprint(tmp_path, config)
    for name, content in [("chart.py", "# change\n"), ("data.csv", "value\n2\n"),
                          ("template/matplotlib.mplstyle", "font.size: 9\n")]:
        (tmp_path / name).write_text(content)
        current = compute_build_fingerprint(tmp_path, config)
        assert current != previous
        previous = current


def test_missing_dependency_is_clear(tmp_path):
    config = document(tmp_path)
    with patch("docsmith.renderer.diagrams.matplotlib_available", return_value=False):
        with pytest.raises(DiagramRenderError, match="docsmith\\[matplotlib\\]"):
            render_declared_diagrams(tmp_path, tmp_path / "build", config, allow_python_diagrams=True)


def test_timeout_has_diagram_context(tmp_path):
    config = document(tmp_path)
    with patch("docsmith.renderer.diagrams.matplotlib_available", return_value=True), \
         patch("docsmith.renderer.diagrams.subprocess.run", side_effect=subprocess.TimeoutExpired("python", 120)):
        with pytest.raises(DiagramRenderError, match="chart.*120-second timeout"):
            render_declared_diagrams(tmp_path, tmp_path / "build", config, allow_python_diagrams=True)


def test_template_style_cannot_escape_through_symlink(tmp_path):
    config = document(tmp_path)
    (tmp_path / "outside.mplstyle").write_text("font.size: 9\n")
    (tmp_path / "template/matplotlib.mplstyle").symlink_to(tmp_path / "outside.mplstyle")
    with pytest.raises(DiagramRenderError, match="inside the active template"):
        validate_diagram_files(tmp_path, tmp_path / "build", config)


@pytest.mark.parametrize("script,message", [
    ("pass", "did not generate"),
    ("raise RuntimeError('chart error')", "chart error"),
    ("import sys; from pathlib import Path; Path(sys.argv[2]).write_text('not a PNG')", "invalid PNG"),
])
def test_script_failure_never_accepts_stale_output(tmp_path, script, message):
    pytest.importorskip("matplotlib")
    config = document(tmp_path)
    (tmp_path / "chart.py").write_text(script)
    stale = tmp_path / "build/assets/generated/chart.png"
    stale.parent.mkdir(parents=True)
    stale.write_bytes(b"old output")
    with pytest.raises(DiagramRenderError, match=message):
        render_declared_diagrams(tmp_path, tmp_path / "build", config, allow_python_diagrams=True)
    assert stale.read_bytes() == b"old output"


@pytest.mark.parametrize("styled", [False, True])
def test_real_example_and_mixed_renderer_dispatch(tmp_path, styled):
    pytest.importorskip("matplotlib")
    from PIL import Image
    from docsmith.config import DiagramConfig

    config = document(tmp_path)
    example = Path("examples/documents/authoring_guide/assets/diagrams")
    shutil.copyfile(example / "build_times.py", tmp_path / "chart.py")
    shutil.copyfile(example / "build_times.csv", tmp_path / "build_times.csv")
    if styled:
        (tmp_path / "template/matplotlib.mplstyle").write_text("font.size: 12\n")
    (tmp_path / "flow.mmd").write_text("graph TD\nA-->B\n")
    config.diagrams.append(DiagramConfig(id="flow", type="mermaid", source="flow.mmd",
                                       output="assets/generated/flow.png", format="png"))
    real_run = subprocess.run

    def run(command, **kwargs):
        if command[0] == "/mock/mmdc":
            Image.new("RGB", (10, 10)).save(command[-1])
            return subprocess.CompletedProcess(command, 0)
        assert ("--style" in command) == styled
        assert "-I" in command
        assert kwargs["env"]["MPLBACKEND"] == "Agg"
        return real_run(command, **kwargs)

    with patch("docsmith.renderer.diagrams.shutil.which", return_value="/mock/mmdc"), \
         patch("docsmith.renderer.diagrams.subprocess.run", side_effect=run):
        results = render_declared_diagrams(tmp_path, tmp_path / "build", config, allow_python_diagrams=True)
    assert len(results) == 2
    with Image.open(results[0].output_path) as image:
        assert image.format == "PNG"
        assert image.width == 960
