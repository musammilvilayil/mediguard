"""Trains YOLOv8n to find the package, or the name, batch number and dates on it.

Run from the repo root:
    npm run train -- yolo                      package detector
    npm run train -- yolo --task label         print detector
    npm run train -- yolo --leave-out yaohe-medicine-box

Only with --install do the weights become the app's model. The app has no use for the print
detector yet; see backend/model_weights/MODEL_CARD.md.
"""

import argparse
import os
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("YOLO_AUTOINSTALL", "false")
os.environ.setdefault("YOLO_OFFLINE", "true")  # no usage reports

from training.common import (
    WEIGHTS,
    data_dir,
    pick_device,
    read_manifest,
    run_details,
    save_json,
)

INSTALLED_NAME = {"package": "package_yolov8n", "label": "label_yolov8n"}


def write_config(root: Path, folder: Path, name: str, splits: dict[str, list[dict]]) -> Path:
    """A YOLO data file that lists the photos one by one, so any part of a set can be used."""
    names = yaml.safe_load((root / "data.yaml").read_text(encoding="utf-8"))["names"]
    config = {"path": str(root), "names": names}
    for split, rows in splits.items():
        listing = folder / f"{name}-{split}.txt"
        listing.write_text("\n".join((root / r["file"]).as_posix() for r in rows), "utf-8")
        config[split] = str(listing)
    target = folder / f"{name}.yaml"
    target.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return target


def measure(model, config: Path, options) -> dict:
    result = model.val(
        data=str(config),
        split="test",
        imgsz=options.size,
        batch=options.batch,
        device=options.device,
        workers=options.workers,
        plots=False,
        verbose=False,
        project=str(options.out.resolve()),
        name="test",
        exist_ok=True,
    )
    box = result.box
    return {
        "precision": round(float(box.mp), 4),
        "recall": round(float(box.mr), 4),
        "map50": round(float(box.map50), 4),
        "map50_95": round(float(box.map), 4),
        "by_class": {
            result.names[int(index)]: round(float(box.ap50[position]), 4)
            for position, index in enumerate(box.ap_class_index)
        },
    }


def parse(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--task", choices=list(INSTALLED_NAME), default="package")
    parser.add_argument("--data", type=Path, help="the prepared set")
    parser.add_argument("--out", type=Path, default=Path("runs/yolo"))
    parser.add_argument("--base", default=str(WEIGHTS / "yolov8n.pt"))
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--patience", type=int, default=20)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--size", type=int, default=640)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--leave-out", metavar="SOURCE", help="train without it, then test on it")
    parser.add_argument("--install", action="store_true", help="make this the app's model")
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> Path:
    options = parse(arguments)
    from ultralytics import YOLO

    options.device = pick_device(options.device)
    root = options.data or data_dir() / options.task
    rows = read_manifest(root)
    if options.leave_out:
        unseen = [row for row in rows if row["source"] == options.leave_out]
        if not unseen:
            raise SystemExit(f"No photos come from {options.leave_out!r}.")
        groups = {row["group"] for row in unseen}
        rows = [row for row in rows if row["group"] not in groups]
        splits = {
            "train": [row for row in rows if row["split"] != "val"],
            "val": [row for row in rows if row["split"] == "val"],
            "test": unseen,
        }
    else:
        splits = {s: [r for r in rows if r["split"] == s] for s in ("train", "val", "test")}
    if empty := [split for split, members in splits.items() if not members]:
        raise SystemExit(f"These splits have no photos: {', '.join(empty)}")

    name = INSTALLED_NAME[options.task] + (
        f"-without-{options.leave_out}" if options.leave_out else ""
    )
    options.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        model = YOLO(options.base)
        model.train(
            data=str(write_config(root, folder, "all", splits)),
            epochs=options.epochs,
            patience=options.patience,
            batch=options.batch,
            imgsz=options.size,
            device=options.device,
            workers=options.workers,
            seed=options.seed,
            project=str(options.out.resolve()),
            name=name,
            exist_ok=True,
            plots=False,
            # A photo can be turned and tilted, but mirrored print does not exist.
            degrees=10,
            perspective=0.0003,
            fliplr=0.5 if options.task == "package" else 0.0,
        )
        best = options.out / name / "weights" / "best.pt"
        model = YOLO(best)
        report = {
            "model": name,
            "task": options.task,
            "photos": {split: len(members) for split, members in splits.items()},
            "settings": {
                key: str(value) if isinstance(value, Path) else value
                for key, value in vars(options).items()
            },
            "test": measure(model, folder / "all.yaml", options),
            "test_by_source": {},
            "run": run_details("npm run train -- yolo " + " ".join(arguments or sys.argv[1:])),
        }
        for source in sorted({row["source"] for row in splits["test"]}):
            part = [row for row in splits["test"] if row["source"] == source]
            config = write_config(root, folder, source, {**splits, "test": part})
            report["test_by_source"][source] = {
                "photos": len(part),
                **measure(model, config, options),
            }

    results = options.out / f"{name}.json"
    save_json(results, report)
    print(f"Test: {report['test']}")
    print(f"Saved {best} and {results}")
    if options.install:
        if options.leave_out:
            raise SystemExit("A model trained without one source is for measuring only.")
        (WEIGHTS / f"{name}.pt").write_bytes(best.read_bytes())
        (WEIGHTS / f"{name}.json").write_bytes(results.read_bytes())
        print(f"Installed as {WEIGHTS / name}.pt")
    return best


if __name__ == "__main__":
    main()
