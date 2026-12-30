"""Turns the saved results into docs/EVALUATION.md. It writes numbers only from those files."""

import json
from pathlib import Path

INTRO = """# Evaluation

Every number on this page was measured by [scripts/evaluate.py](../scripts/evaluate.py) or by a training run, and
copied here by the script. The raw results are in [docs/results](results). Nothing is estimated or taken from
other projects.

**Read this first**

- **MediGuard has never been tested on counterfeit medicines.** No number here says how well it finds them.
- **The whole checks use drawn boxes**, not photographs. They have clean print and no folds, foil or dotted ink.
  Expect worse results in real use.
- The range after each share is its 95% confidence interval.
"""
MODELS = {
    "package_yolov8n": ("Package detector, YOLOv8n", "npm run train -- yolo --install"),
    "label_yolov8n": ("Print detector, YOLOv8n", "npm run train -- yolo --task label --install"),
    "efficientnet_b0": ("Visual model, EfficientNetB0", "npm run train -- cnn --install"),
    "efficientnet_b0-synthetic": (
        "The same, with synthetic photos",
        "npm run train -- cnn --synthetic",
    ),
    "resnet50": ("Visual model, ResNet50", "npm run train -- cnn --arch resnet50 --install"),
    "resnet50-synthetic": (
        "The same, with synthetic photos",
        "npm run train -- cnn --arch resnet50 --synthetic",
    ),
}


def percent(share: float | None) -> str:
    return "–" if share is None else f"{share * 100:.1f}%"


def interval(item: dict) -> str:
    if item["share"] is None:
        return "no photos"
    bounds = f"{item['low'] * 100:.0f} to {item['high'] * 100:.0f}%"
    return f"**{percent(item['share'])}** ({item['hits']} of {item['of']}; {bounds})"


def table(head: list[str], rows: list[list]) -> str:
    lines = [head, ["---"] * len(head), *rows]
    return "\n".join("| " + " | ".join(str(cell) for cell in line) + " |" for line in lines)


def source_line(run: dict) -> str:
    return f"Measured on {run['date'][:10]} at commit `{run['commit']}` with `{run['command']}`."


def names_section(result: dict) -> list[str]:
    rows = [
        ["The brand is in the text that was read", interval(result["brand_read_exactly"])],
        ["The same, allowing a small misreading", interval(result["brand_read_nearly"])],
        ["Matched to the right record", interval(result["identified_right"])],
        ["Matched to a record of the same family", interval(result["identified_family"])],
        ["Matched to a different brand", interval(result["identified_other"])],
        ["Not matched to any record", interval(result["not_identified"])],
    ]
    issues = [[code, interval(part)] for code, part in result["brand_read_despite"].items()]
    return [
        "Real product photos from an Italian online shop: one clean package on white, 450 × 450 pixels. The shop's "
        "list gives each name. The brand is the part before the star, such as `BUSCOPAN` in `BUSCOPAN*6SUPP 10MG`. "
        f"The records held all {result['brands_in_records']} brands of the list, so each photo could be "
        "mistaken for any other.",
        table(["Of " + f"{result['photos']} photos", "Share"], rows),
        f"{result['not_an_image']} more files of the set are web pages saved as `.jpg` and were left out. "
        "Same family means the first five letters are the same, such as `ACTIGRIP` for "
        "`ACTIGRIP GIORNO NOTTE`. These photos show no batch number or dates, so they measure the name only. "
        "The image-quality checks complained about some of these photos. This is how often the brand could "
        "be read anyway, allowing a small misreading:",
        table(["Complaint", "Brand read anyway"], issues),
    ]


def text_row(name: str, part: dict) -> list:
    fields = [interval(part[f]) for f in ("name", "batch", "mfg", "expiry", "all_four")]
    return [name, percent(part["cer"]), percent(part["wer"]), *fields]


def text_section(result: dict) -> list[str]:
    head = ["Photos", "CER", "WER", "Name", "Batch", "Made", "Expiry", "All four"]
    wrong = [
        f"{label}: batch {interval(result[key]['batch_wrong'])}, "
        f"expiry date {interval(result[key]['expiry_wrong'])}"
        for key, label in (("clear", "clear"), ("hard", "hard"))
    ]
    return [
        "Drawn boxes with random names, batch numbers, dates, label styles and font sizes. *Hard* photos are "
        "smaller, more tilted, dimmer, softer, noisier and have paler print. CER and WER are the share of "
        "characters and words that were read wrong. A field counts only when it is exactly right.",
        table(head, [text_row("Clear", result["clear"]), text_row("Hard", result["hard"])]),
        "A value that is read wrong matters more than one that is not read, because it can cause a false alert. "
        f"Read, but wrong: {'; '.join(wrong)}.",
    ]


def size_section(result: dict) -> list[str]:
    rows = [
        [f"{side} px", percent(part["cer"]), interval(part["batch"]), interval(part["expiry"])]
        for side, part in result.items()
    ]
    return [
        "The same clear boxes, shrunk. The box fills about 70% of the width. Photos with a shorter side "
        "below `QUALITY_LOW_SIDE` lose points, and those below `QUALITY_MIN_SIDE` are refused.",
        table(["Shorter side", "CER", "Batch right", "Expiry right"], rows),
    ]


def blur_section(result: dict) -> list[str]:
    rows = [
        [kind, label, part["photos"], percent(part["cer"])]
        + [interval(part[key]) for key in ("batch", "expiry", "expiry_wrong")]
        for kind, groups in result.items()
        for label, part in groups.items()
    ]
    head = [
        "Blur",
        "Sharpness",
        "Photos",
        "CER",
        "Batch right",
        "Expiry right",
        "Expiry read, but wrong",
    ]
    return [
        "Drawn boxes, half of them hard, more and more out of focus or shaken in a random direction, grouped by "
        "the sharpness the app measures. "
        "A photo below `QUALITY_BLURRY` loses 30 points, and one below `QUALITY_SOFT` 10. A difference from the "
        "records in a blurry photo is never called suspicious, because it may be a reading error.",
        table(head, rows),
    ]


def decisions_section(result: dict) -> list[str]:
    cases = [
        [case, row["expected"], row["APPEARS_GENUINE"], row["SUSPICIOUS"], row["UNABLE_TO_VERIFY"]]
        for case, row in result["cases"].items()
    ]
    meaning = {
        "record_found": "The right record was found, when there is one",
        "sensitivity": "Sensitivity: a box that differs from its record is called suspicious",
        "conflict_called_genuine": "A box that differs from its record appears genuine",
        "false_alerts": "False alerts: any other photo is called suspicious",
        "false_alerts_on_matching": "False alerts on boxes that match their record",
        "genuine_without_match": "Appears genuine without a matching record",
        "expired_noticed": "An expired box is reported as expired",
        "inconclusive_on_readable": "Inconclusive, although the photo shows a recorded batch",
    }
    rows = [
        [label, *(interval(result[part][key]) for part in ("clear", "hard"))]
        for key, label in meaning.items()
    ]
    return [
        f"Complete checks, from the uploaded file to the answer, against {result['records']} made-up records. Half the "
        "photos are clear and half are hard. No trained detector, visual model or Gemini took part.",
        table(["What the photo shows", "Right answer", "Genuine", "Suspicious", "Unable"], cases),
        table(["", "Clear photos", "Hard photos"], rows),
        "A suspicious box here is one whose printed batch, dates or name differ from its record. "
        "That is all the app can notice. **A copy with the right batch number and dates would pass.**",
    ]


def speed_section(result: dict) -> list[str]:
    steps = ["prepare", "quality", "detection", "qr", "ocr", "cnn", "matching", "total"]
    rows = [
        [
            name,
            part["checks"],
            *(part["median_ms"].get(step, "–") for step in steps),
            part["slowest_in_20_ms"],
            part["memory_mb"],
        ]
        for name, part in result["photos"].items()
    ]
    return [
        f"On the development computer: {result['cores']} processor threads, {result['ram_gb']} GB of memory, no graphics "
        "card. One check at a time, as the API does it, outside Docker. Times are medians in milliseconds.",
        table(["Photo", "Checks", *steps, "95th percentile", "Memory, MB"], rows),
        f"Loading the models takes {result['seconds_to_load_models']} s when the API starts, and raises its memory "
        f"from {result['memory_before_models_mb']} to {result['memory_with_models_mb']} MB.",
    ]


def own_section(result: dict) -> list[str]:
    rows = [
        [label, interval(result[key])]
        for key, label in (
            ("name", "Name"),
            ("batch", "Batch number"),
            ("mfg", "Manufacturing date"),
            ("expiry", "Expiry date"),
        )
    ]
    return [
        f"{result['photos']} photos, compared with values that a person read from the packages.",
        table(["Exactly right", "Share"], rows),
    ]


SECTIONS = {
    "names": ("Reading the name on real product photos", names_section),
    "own": ("Reading the project's own photos", own_section),
    "text": ("Reading all fields on drawn boxes", text_section),
    "size": ("How small a photo can be", size_section),
    "blur": ("How blurry a photo can be", blur_section),
    "decisions": ("Whole checks", decisions_section),
    "speed": ("Time and memory", speed_section),
}
MISSING = {
    "own": "**Not measured.** The correct values must first be filled in by eye. See "
    "[annotated_ocr](../datasets/annotated_ocr/README.md).",
}


def _load(folder: Path, name: str) -> dict | None:
    file = folder / f"{name}.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else None


def models_section(folder: Path) -> str:
    rows, unseen = [], []
    for name, (label, command) in MODELS.items():
        report = _load(folder, name)
        if report is None:
            rows.append([label, "**Not trained**", f"`{command}`"])
            continue
        test = report["test"]
        keys = ("precision", "recall", "f1", "false_alarm_rate", "roc_auc", "map50", "map50_95")
        numbers = ", ".join(f"{k.replace('_', ' ')} {test[k]}" for k in keys if k in test)
        if "confusion" in test:
            numbers += ", confusion " + ", ".join(f"{k} {v}" for k, v in test["confusion"].items())
        photos = report["photos"]["test"]
        rows.append([label, f"{numbers} on {photos} test photos", f"`{report['run']['command']}`"])
        for source, result in report.get("unseen_source", {}).items():
            if "skipped" in result:
                unseen.append([label, source, result["skipped"], "–", "–"])
            else:
                values = [result["photos"], result["precision"], result["recall"]]
                unseen.append([label, source, *values])
    parts = ["## Trained models", table(["Model", "Test result", "Command"], rows)]
    if unseen:
        parts.append(
            "Trained without one source and then tested on it, which is closer to real use:"
        )
        parts.append(table(["Model", "Source never seen", "Photos", "Precision", "Recall"], unseen))
    parts.append(
        "A trained model is used by the app only if its file is in `model_weights`. The "
        "[model card](../model_weights/MODEL_CARD.md) says which ones are, and why the others are left out. "
        "Without a model the app does that step in a simpler way or skips it, and says so in every result. "
        "No accuracy is claimed for real counterfeits."
    )
    return "\n\n".join(parts)


def write_report(results: Path, target: Path) -> None:
    parts = [INTRO.rstrip(), models_section(results)]
    for name, (title, section) in SECTIONS.items():
        saved = _load(results, name)
        parts.append(f"## {title}")
        if saved is None:
            parts.append(MISSING.get(name, f"**Not measured.** Run `npm run evaluate -- {name}`."))
            continue
        parts += [*section(saved["result"]), source_line(saved["run"])]
    target.write_text("\n\n".join(parts) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {target}")
