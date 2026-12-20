"""Trains the network that compares a package's look with known counterfeits.

Run from the repo root:
    npm run train -- cnn                                  EfficientNetB0
    npm run train -- cnn --arch resnet50
    npm run train -- cnn --synthetic                      also learn from the edited photos
    npm run train -- cnn --leave-one-source-out           how well it does on an unseen source

Weights go to backend/model_weights/<arch>.pt only with --install, so an experiment never
replaces the model in use by accident.
"""

import argparse
import copy
import csv
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.classifier import _MEAN, _STD, build_model

from training.common import (
    WEIGHTS,
    binary_metrics,
    data_dir,
    divide,
    pick_device,
    read_manifest,
    run_details,
    save_json,
    set_seed,
)

CLASSES = ["authentic", "counterfeit"]


class Photos:
    """Prepared exactly as the app does it (see classifier.classify), plus changes for training."""

    def __init__(self, root: Path, rows: list[dict], size: int, *, augment: bool, seed: int = 0):
        self.root, self.rows, self.size, self.augment = root, rows, size, augment
        self.seed, self.epoch = seed, 0

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int):
        import torch

        row = self.rows[index]
        # imdecode and not imread, which cannot open paths with special letters on Windows
        data = np.fromfile(self.root / row["file"], np.uint8)
        pixels = cv2.cvtColor(cv2.imdecode(data, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
        if self.augment:
            pixels = vary(pixels, np.random.default_rng((self.seed, self.epoch, index)))
        pixels = cv2.resize(pixels, (self.size, self.size), interpolation=cv2.INTER_AREA) / 255.0
        tensor = torch.from_numpy(((pixels - _MEAN) / _STD).transpose(2, 0, 1)).float()
        return tensor, CLASSES.index(row["label"])


def vary(pixels: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """What changes between two photos of one package: framing, tilt, light, focus, file quality.

    Never mirrored. Mirrored print does not exist, and print is what a copy gets wrong.
    """
    height, width = pixels.shape[:2]
    h, w = (int(side * rng.uniform(0.8, 1.0)) for side in (height, width))
    top, left = int(rng.integers(0, height - h + 1)), int(rng.integers(0, width - w + 1))
    pixels = pixels[top : top + h, left : left + w]
    turn = cv2.getRotationMatrix2D((w / 2, h / 2), rng.uniform(-8, 8), 1)
    pixels = cv2.warpAffine(pixels, turn, (w, h), borderMode=cv2.BORDER_REFLECT)
    pixels = np.clip(pixels * rng.uniform(0.75, 1.25) * rng.uniform(0.95, 1.05, 3), 0, 255)
    pixels = pixels.astype(np.uint8)
    if rng.random() < 0.3:
        pixels = cv2.GaussianBlur(pixels, (0, 0), rng.uniform(0.5, 1.5))
    if rng.random() < 0.5:
        quality = [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(45, 95))]
        pixels = cv2.imdecode(cv2.imencode(".jpg", pixels, quality)[1], cv2.IMREAD_COLOR)
    return pixels


def _loader(photos: Photos, options, *, shuffle: bool):
    import torch

    order = torch.Generator().manual_seed(options.seed)
    return torch.utils.data.DataLoader(
        photos, options.batch, shuffle=shuffle, num_workers=options.workers, generator=order
    )


def scores_of(model, photos: Photos, options) -> np.ndarray:
    import torch

    model.eval()
    parts = []
    with torch.inference_mode():
        for images, _ in _loader(photos, options, shuffle=False):
            probabilities = torch.softmax(model(images.to(options.device)), dim=1)
            parts.append(probabilities[:, CLASSES.index("counterfeit")].cpu().numpy())
    return np.concatenate(parts)


def measure(model, root: Path, rows: list[dict], options) -> dict:
    """Overall and per source, because one large source can hide a bad result on the others."""
    if not rows:
        return {"photos": 0}
    scores = scores_of(model, Photos(root, rows, options.size, augment=False), options)
    truth = [CLASSES.index(row["label"]) for row in rows]
    result = binary_metrics(truth, scores, options.threshold)
    result["by_source"] = {
        source: binary_metrics(
            [t for t, row in zip(truth, rows, strict=True) if row["source"] == source],
            [s for s, row in zip(scores, rows, strict=True) if row["source"] == source],
            options.threshold,
        )
        for source in sorted({row["source"] for row in rows})
    }
    return result


def fit(root: Path, train: list[dict], val: list[dict], options):
    """Transfer learning in two steps: first the new last layer, then the whole network slowly."""
    import torch

    set_seed(options.seed)
    counts = [sum(row["label"] == name for row in train) for name in CLASSES]
    if not all(counts):
        raise SystemExit(
            f"Both classes are needed for training. Found {dict(zip(CLASSES, counts, strict=True))}"
        )
    if not val:
        raise SystemExit("There are no validation photos, so there is no way to know when to stop.")
    model = build_model(options.arch, pretrained=not options.from_scratch).to(options.device)
    head = model.classifier if options.arch == "efficientnet_b0" else model.fc
    # The rarer class counts for more, so that guessing the common one is no way out.
    weights = torch.tensor([sum(counts) / (2 * count) for count in counts]).float()
    loss_of = torch.nn.CrossEntropyLoss(weights.to(options.device), label_smoothing=0.05)
    photos = Photos(root, train, options.size, augment=True, seed=options.seed)
    best, best_loss, waited, history = None, float("inf"), 0, []
    for epoch in range(options.epochs):
        warming_up = epoch < options.head_epochs and not options.from_scratch
        if epoch in (0, options.head_epochs):
            for parameter in model.parameters():
                parameter.requires_grad = not warming_up
            for parameter in head.parameters():
                parameter.requires_grad = True
            rate = options.rate * (10 if warming_up else 1)
            active = [p for p in model.parameters() if p.requires_grad]
            optimizer = torch.optim.AdamW(active, lr=rate, weight_decay=1e-4)
        photos.epoch = epoch
        model.train()
        total = 0.0
        for images, labels in _loader(photos, options, shuffle=True):
            if len(labels) < 2 and len(train) > 1:
                continue  # batch normalisation cannot work with one photo
            optimizer.zero_grad()
            loss = loss_of(model(images.to(options.device)), labels.to(options.device))
            loss.backward()
            optimizer.step()
            total += loss.item() * len(labels)
        val_loss = _loss(model, root, val, loss_of, options)
        history.append({"epoch": epoch + 1, "train": round(total / len(train), 4), "val": val_loss})
        print(f"  epoch {epoch + 1}: training {total / len(train):.3f}, validation {val_loss:.3f}")
        if val_loss < best_loss:
            best, best_loss, waited = copy.deepcopy(model.state_dict()), val_loss, 0
        else:
            waited += 1
            if waited >= options.patience:
                print(f"  stopped: no better for {waited} epochs")
                break
    model.load_state_dict(best)
    return model, history


def _loss(model, root: Path, rows: list[dict], loss_of, options) -> float:
    import torch

    model.eval()
    total = 0.0
    with torch.inference_mode():
        for images, labels in _loader(
            Photos(root, rows, options.size, augment=False), options, shuffle=False
        ):
            loss = loss_of(model(images.to(options.device)), labels.to(options.device))
            total += loss.item() * len(labels)
    return round(total / len(rows), 4)


def leave_one_source_out(root: Path, rows: list[dict], options) -> dict:
    """Trains once per source, without it, and tests on all of it.

    This is the closest the public data gets to the real question: does it work on packages and
    cameras it has never seen?
    """
    results = {}
    for held_out in sorted({row["source"] for row in rows}):
        rest = [row for row in rows if row["source"] != held_out]
        print(f"Without {held_out}:")
        # A group can span sources. Its members must not be on both sides.
        unseen = [row for row in rows if row["source"] == held_out]
        groups = {row["group"] for row in unseen}
        rest = [row for row in rest if row["group"] not in groups]
        train = [row for row in rest if row["split"] != "val"]
        val = [row for row in rest if row["split"] == "val"]
        if len({row["label"] for row in train}) < 2 or not val:
            results[held_out] = {"skipped": "the other sources do not have both classes"}
            continue
        model, _ = fit(root, train, val, options)
        results[held_out] = measure(model, root, unseen, options)
    return results


def parse(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--arch", choices=["efficientnet_b0", "resnet50"], default="efficientnet_b0"
    )
    parser.add_argument("--data", type=Path, help="the prepared authenticity set")
    parser.add_argument("--out", type=Path, default=Path("runs/cnn"))
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--head-epochs", type=int, default=3)
    parser.add_argument("--patience", type=int, default=6)
    parser.add_argument("--batch", type=int, default=32)
    parser.add_argument("--size", type=int, default=224)
    parser.add_argument("--rate", type=float, default=1e-4)
    parser.add_argument("--threshold", type=float, default=0.5, help="CNN_MAX_SCORE in .env")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--workers", type=int, default=0)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--synthetic", action="store_true", help="add the synthetic photos")
    parser.add_argument("--leave-one-source-out", action="store_true")
    parser.add_argument("--from-scratch", action="store_true", help="without ImageNet weights")
    parser.add_argument("--install", action="store_true", help="make this the app's model")
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> Path:
    options = parse(arguments)
    import torch

    options.device = pick_device(options.device)
    root = options.data or data_dir() / "authenticity"
    rows = read_manifest(root)
    split = {name: [r for r in rows if r["split"] == name] for name in ("train", "val", "test")}
    if options.synthetic:
        log = root / "synthetic.csv"
        if not log.is_file():
            raise SystemExit("There are no synthetic photos. Run: npm run datasets -- synthesize")
        with log.open(encoding="utf-8") as file:
            split["train"] += [{**row, "label": "counterfeit"} for row in csv.DictReader(file)]

    name = f"{options.arch}{'-synthetic' if options.synthetic else ''}"
    started = time.monotonic()
    print(f"Training {name} on {len(split['train'])} photos ({options.device})")
    model, history = fit(root, split["train"], split["val"], options)
    report = {
        "model": name,
        "synthetic_photos_used": options.synthetic,
        "photos": {key: len(value) for key, value in split.items()},
        "settings": {
            key: str(value) if isinstance(value, Path) else value
            for key, value in vars(options).items()
        },
        "history": history,
        "validation": measure(model, root, split["val"], options),
        "test": measure(model, root, split["test"], options),
        "minutes": divide(time.monotonic() - started, 60),
        "run": run_details("npm run train -- cnn " + " ".join(arguments or sys.argv[1:])),
    }
    if options.leave_one_source_out:
        report["unseen_source"] = leave_one_source_out(root, rows, options)

    version = time.strftime("%Y%m%d-%H%M")
    weights = options.out / f"{name}.pt"
    weights.parent.mkdir(parents=True, exist_ok=True)
    saved = {
        "arch": options.arch,
        "classes": CLASSES,
        "image_size": options.size,
        "version": version,
        "state_dict": {key: value.cpu() for key, value in model.state_dict().items()},
    }
    torch.save(saved, weights)
    save_json(weights.with_suffix(".json"), report)
    print(f"Test: {report['test']}")
    print(f"Saved {weights} and {weights.with_suffix('.json').name}")
    if options.install:
        for suffix, text in ((".pt", "weights"), (".json", "results")):
            target = WEIGHTS / f"{options.arch}{suffix}"
            target.write_bytes(weights.with_suffix(suffix).read_bytes())
            print(f"Installed the {text} as {target}")
    return weights


if __name__ == "__main__":
    main()
