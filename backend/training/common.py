"""What the training and evaluation scripts share: where things are, and the metrics.

The metrics are written out here because scikit-learn would be a large package for a few lines.
"""

import csv
import json
import platform
import random
import subprocess
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
WEIGHTS = REPO / "backend" / "model_weights"


def data_dir() -> Path:
    import sys

    sys.path.append(str(REPO / "datasets"))
    from sources import PROCESSED_DIR

    return PROCESSED_DIR


def read_manifest(folder: Path) -> list[dict]:
    manifest = folder / "manifest.csv"
    if not manifest.is_file():
        raise SystemExit(
            f"There is no prepared set at {folder}.\n"
            "Run: npm run datasets -- download, then: npm run datasets -- prepare"
        )
    with manifest.open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def set_seed(seed: int) -> None:
    import torch

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def pick_device(wanted: str) -> str:
    import torch

    if wanted != "auto":
        return wanted
    return "cuda" if torch.cuda.is_available() else "cpu"


def divide(part: float, whole: float) -> float | None:
    """None when there is nothing to divide by: "no data" must not look like a score of 0."""
    return round(part / whole, 4) if whole else None


def binary_metrics(truth: Sequence[int], scores: Sequence[float], threshold: float) -> dict:
    """1 is the class we look for (counterfeit)."""
    truth, flagged = np.asarray(truth, bool), np.asarray(scores, float) >= threshold
    tp, fp = int((truth & flagged).sum()), int((~truth & flagged).sum())
    fn, tn = int((truth & ~flagged).sum()), int((~truth & ~flagged).sum())
    return {
        "photos": len(truth),
        "threshold": threshold,
        "precision": divide(tp, tp + fp),
        "recall": divide(tp, tp + fn),
        "f1": divide(2 * tp, 2 * tp + fp + fn),
        "false_alarm_rate": divide(fp, fp + tn),
        "accuracy": divide(tp + tn, len(truth)),
        "roc_auc": roc_auc(truth, np.asarray(scores, float)),
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
    }


def roc_auc(truth: np.ndarray, scores: np.ndarray) -> float | None:
    """How often a random counterfeit scores higher than a random authentic photo."""
    positive, negative = scores[truth], scores[~truth]
    if not len(positive) or not len(negative):
        return None
    wins = (positive[:, None] > negative).sum() + 0.5 * (positive[:, None] == negative).sum()
    return round(float(wins) / (len(positive) * len(negative)), 4)


def _git(*words: str) -> str | None:
    result = subprocess.run(  # noqa: S603
        ["git", *words],  # noqa: S607
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() or None


def run_details(command: str) -> dict:
    """Enough to repeat a run and to know where its numbers came from."""
    commit = _git("rev-parse", "--short", "HEAD")
    if commit and _git("status", "--porcelain", "--", "backend", "scripts", "datasets"):
        commit += " with later changes"
    return {
        "command": command,
        "date": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "commit": commit,
        "python": platform.python_version(),
        "computer": f"{platform.system()} {platform.machine()}",
    }


def save_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
