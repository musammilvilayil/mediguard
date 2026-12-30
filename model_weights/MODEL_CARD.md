# Model card

**State on 2026-12-30: the package detector is trained and in use. The visual model is trained too, but it is not
in use, because it fails on packages from sources it has never seen.** Training runs on
Google Colab ([colab.ipynb](../backend/training/colab.ipynb)), because the computer used for building has no
graphics card. The app runs without the missing models and says so in every result.

Files appear in this folder only when a training run ends with `--install`. Each `.pt` then has a `.json` with the
same name that holds its settings, the number of photos and every measured result. Of the weights, only the package
detector is kept in git, so that every copy of the project has it.

| File | Made by | State | What the app does without it |
|---|---|---|---|
| `package_yolov8n.pt` | `npm run train -- yolo --install` | Trained 2026-12-30 | Uses `yolov8n.pt`, then simple print detection |
| `efficientnet_b0.pt` | `npm run train -- cnn --install` | Trained 2026-12-30, left out on purpose | Leaves the visual score empty |
| `resnet50.pt` | `npm run train -- cnn --arch resnet50 --install` | Trained 2026-12-30, left out on purpose | Not used unless `CNN_ARCH=resnet50` |
| `label_yolov8n.pt` | `npm run train -- yolo --task label --install` | Trained 2026-12-30 on 81 photos, too weak (mAP50 0.263) | Nothing. The app does not use this model yet |
| `yolov8n.pt` | Ultralytics, trained on COCO | Downloaded by `npm run setup` | Uses simple print detection |

## Package detector (YOLOv8n)

- **For:** finding the package in a photo, so the text is read from the right area. Only this model may say that
  a photo shows no package.
- **Trained on:** the package sources in [DATASETS.md](../datasets/DATASETS.md), all merged into one class.
- **Not for:** telling kinds of medicine apart, or judging whether a package is real.
- **Measured** on 817 test photos from the same three sources: precision 0.950, recall 0.926, mAP50 0.967,
  mAP50-95 0.835. Everything is in `package_yolov8n.json`.
- **Known miss:** one of eight real photos, the front of a large box (`datasets/medicine_images/real/amoxicillin-box.jpg`,
  confidence 0.04). The check then ends with "No medicine package was found".

## Visual model (EfficientNetB0, or ResNet50)

- **For:** one extra hint. It scores how much a package looks like the counterfeit examples it learned from.
- **The score is not the probability that a medicine is counterfeit.** The decision rules use it in one way: a
  high score holds back "Appears genuine". It can never make a result "Suspicious".
- **Expect it to fail on brands it has not seen.** The public sets are small, cover few brands and were each
  photographed in one place. A good result on their test photos says little about a pharmacy shelf. Compare
  `unseen_source` with `test` in the results file: the first is closer to the truth.
- **Why it is left out:** on test photos from its own three sources EfficientNetB0 is right on 90.5% and ResNet50 on
  91.4%. Trained without one source and tested on it, EfficientNetB0 separates the classes no better than chance on
  the two larger sources:

  | Source never seen | Photos | ROC AUC (0.5 is chance) | Counterfeits found | Authentic called counterfeit |
  |---|---|---|---|---|
  | drkehowler-prototype | 863 | 0.490 | 69.5% | 77.3% |
  | harshini-counterfeit | 1,984 | 0.557 | 69.0% | 59.5% |
  | kpf72-authenticity | 256 | 0.808 | 51.3% | 8.6% |

  In the app it would hold back "Appears genuine" for packages that match the records, and a low score would add the
  sentence "does not look similar to the known counterfeit examples", which it cannot support. ResNet50 was not
  tested on an unseen source.
- **Nobody has confirmed the labels** of the public sets in a laboratory.
- Photos are never mirrored during training, because mirrored print does not exist.

## Print detector (YOLOv8n)

- **For:** finding the name, batch number and dates. The app reads the whole package instead.
- Connect it only after measuring that it improves the exact-match results in
  [EVALUATION.md](../docs/EVALUATION.md).

## License

YOLOv8 and its weights come from Ultralytics under **AGPL-3.0**. Offering this app to others over a network means
publishing its source code under the same license, or buying a license from Ultralytics. The training photos have
their own terms, listed in [DATASETS.md](../datasets/DATASETS.md).
