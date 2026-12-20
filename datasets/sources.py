"""Every public dataset the project may use, and where its files are kept."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

# Outside the project by default: tens of thousands of photos would slow down a synced folder.
DATA_DIR = Path(os.environ.get("MEDIGUARD_DATA") or Path.home() / ".mediguard" / "datasets")
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

Use = Literal["package", "label", "authenticity", "ocr"]


@dataclass(frozen=True)
class Source:
    slug: str  # the folder under raw/
    use: Use
    url: str
    host: Literal["roboflow", "huggingface"] = "roboflow"
    # As stated in the project plan. download.py records what the files themselves say.
    stated_license: str | None = None
    stated_images: int | None = None
    # Hugging Face only: the exact version, so that everyone gets the same files.
    revision: str | None = None
    note: str = ""

    @property
    def path(self) -> str:
        """workspace/project on Roboflow, owner/name on Hugging Face."""
        return "/".join(self.url.rstrip("/").split("/")[-2:])

    @property
    def folder(self) -> Path:
        return RAW_DIR / self.slug


def _roboflow(slug: str, use: Use, path: str, **details) -> Source:
    return Source(slug, use, f"https://universe.roboflow.com/{path}", **details)


SOURCES: tuple[Source, ...] = (
    # Where the package is
    _roboflow(
        "ocean-medicine-package",
        "package",
        "ocean-phktt/medicine-package",
        stated_license="CC BY 4.0",
        stated_images=3446,
    ),
    _roboflow(
        "boxes-medicine",
        "package",
        "marianaramirezsanchez/boxes-medicine-0vnny",
        stated_license="CC BY 4.0",
        stated_images=12598,
    ),
    _roboflow("yaohe-medicine-box", "package", "yaohe/medicine-box-jdjcw", stated_images=648),
    _roboflow("vela-medicineboxes", "package", "fernando-vela-rdnuo/medicineboxes"),
    _roboflow("one4all-medicinebox", "package", "one4all/medicineboxdetection-4yibx"),
    # Where the name, batch number and dates are
    _roboflow(
        "amrita-name-expiry", "label", "amrita-vishwa-vidyapeetham-wtgwo/name-expiry-detection"
    ),
    Source(
        "tablets-name-date",
        "label",
        "https://blog.roboflow.com/ocr-lot-code-and-expiry-date-verification/",
        stated_images=1716,
        note="The article links to the dataset, so it has to be downloaded by hand.",
    ),
    # How it looks
    _roboflow(
        "counterfeit-cnn",
        "authenticity",
        "counterfeit-paracetamol/counterfeit_cnn",
        stated_license="CC BY 4.0",
    ),
    _roboflow(
        "kpf72-authenticity",
        "authenticity",
        "deep-learning-kpf72/medicine-authenticity-classification-foqrv",
    ),
    _roboflow("harshini-counterfeit", "authenticity", "harshini-t-g-r/counterfeit_med_detection"),
    _roboflow("fakemeddetection", "authenticity", "fakemeddetection/fakemeddetection"),
    _roboflow(
        "drkehowler-prototype", "authenticity", "drkehowler-yahoo-com/prototype-development-c88lum"
    ),
    # Text reading only. These are product photos, not a training set.
    Source(
        "italian-otc",
        "ocr",
        "https://huggingface.co/datasets/mennox/Italian-OTC-medicines",
        host="huggingface",
        stated_license="Apache-2.0",
        revision="29ebcd7385f17a4cdffdc65b5fc7978c543c7b53",
        note="Used only to measure reading of the name.",
    ),
)


def source(slug: str) -> Source:
    for item in SOURCES:
        if item.slug == slug:
            return item
    raise SystemExit(f"Unknown source {slug!r}. Choose from: {', '.join(s.slug for s in SOURCES)}")
