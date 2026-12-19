"""Compares a package's look with the counterfeit examples a CNN was trained on.

The score is "similarity to the learned counterfeit class", from 0 to 1. It is not the
probability that a medicine is counterfeit: the public training sets are small, cover few
brands, and their labels are unverified. The decision rules never call a package suspicious
because of this score alone.

Weights are a dictionary saved by training/train_cnn.py:
{"arch", "classes", "image_size", "version", "state_dict"}
"""

import logging
from dataclasses import dataclass
from functools import lru_cache

import cv2
import numpy as np

from app.config import Settings

logger = logging.getLogger("mediguard")
SCORE_MEANING = (
    "Similarity to the counterfeit examples the model was trained on, from 0 to 1. "
    "It is not the probability that this medicine is counterfeit."
)
_MEAN, _STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)  # what ImageNet weights expect


@dataclass(frozen=True)
class ClassifierResult:
    available: bool
    score: float | None = None
    arch: str | None = None
    version: str | None = None


UNAVAILABLE = ClassifierResult(available=False)


def build_model(arch: str, classes: int = 2, *, pretrained: bool = False):
    """The network used for both training and checking, so the two cannot differ."""
    from torch import nn
    from torchvision import models

    weights = "DEFAULT" if pretrained else None
    if arch == "efficientnet_b0":
        model = models.efficientnet_b0(weights=weights)
        model.classifier[1] = nn.Linear(model.classifier[1].in_features, classes)
    elif arch == "resnet50":
        model = models.resnet50(weights=weights)
        model.fc = nn.Linear(model.fc.in_features, classes)
    else:
        raise ValueError(f"Unknown CNN_ARCH: {arch}")
    return model


@lru_cache(maxsize=2)
def _load(path: str):
    import torch

    # weights_only refuses pickled code, so a swapped file cannot run anything.
    saved = torch.load(path, map_location="cpu", weights_only=True)
    model = build_model(saved["arch"], len(saved["classes"]))
    model.load_state_dict(saved["state_dict"])
    return model.eval(), saved


def classify(pixels: np.ndarray, settings: Settings) -> ClassifierResult:
    path = settings.cnn_weights_path
    if not path.is_file():
        logger.info("No CNN weights; continuing with rules only.")
        return UNAVAILABLE
    try:
        import torch
    except ImportError:
        logger.warning("CNN weights are present, but PyTorch is not installed.")
        return UNAVAILABLE
    model, saved = _load(str(path))
    size = saved["image_size"]
    resized = cv2.resize(pixels, (size, size), interpolation=cv2.INTER_AREA) / 255.0
    batch = torch.from_numpy(((resized - _MEAN) / _STD).transpose(2, 0, 1)).float()[None]
    with torch.inference_mode():
        probabilities = torch.softmax(model(batch), dim=1)[0]
    return ClassifierResult(
        available=True,
        score=round(float(probabilities[saved["classes"].index("counterfeit")]), 4),
        arch=saved["arch"],
        version=saved["version"],
    )
