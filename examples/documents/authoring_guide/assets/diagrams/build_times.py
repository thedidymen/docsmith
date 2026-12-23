"""Reusable headless chart script: data belongs to the document, style to its template."""

import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--style", type=Path)
    args = parser.parse_args()
    with Path(__file__).with_name("build_times.csv").open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    style = (matplotlib.rc_params_from_file(args.style, fail_on_error=True,
             use_default_template=False) if args.style else {})
    with plt.rc_context(style):
        fig, ax = plt.subplots(figsize=(6, 3.2), layout="constrained")
        ax.bar([row["stage"] for row in rows], [float(row["seconds"]) for row in rows])
        ax.set_ylabel("Time (seconds)")
        ax.set_title("Illustrative document build times")
        ax.set_axisbelow(True)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(args.output, format="png", dpi=160)
        plt.close(fig)


if __name__ == "__main__":
    main()
