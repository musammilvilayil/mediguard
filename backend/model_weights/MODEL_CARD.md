# Model card

**State on 2026-12-20: no model of this project has been trained.** The training photos need a Roboflow key, and
the computer used for building has no graphics card. The app runs without them and says so in every result.

Files appear in this folder only when a training run ends with `--install`. Each `.pt` then has a `.json` with the
same name that holds its settings, the number of photos and every measured result. Weights are not kept in git.

| File | Made by | State | What the app does without it |
|---|---|---|---|
| `package_yolov8n.pt` | `npm run train -- yolo --install` | Not trained | Uses `yolov8n.pt`, then simple print detection |
| `efficientnet_b0.pt` | `npm run train -- cnn --install` | Not trained | Leaves the visual score empty |
| `resnet50.pt` | `npm run train -- cnn --arch resnet50 --install` | Not trained | Not used unless `CNN_ARCH=resnet50` |
| `label_yolov8n.pt` | `npm run train -- yolo --task label --install` | Not trained | Nothing. The app does not use this model yet |
| `yolov8n.pt` | Ultralytics, trained on COCO | Downloaded by `npm run setup` | Uses simple print detection |

## Package detector (YOLOv8n)

- **For:** finding the package in a photo, so the text is read from the right area. Only this model may say that
  a photo shows no package.
- **Trained on:** the package sources in [DATASETS.md](../../datasets/DATASETS.md), all merged into one class.
- **Not for:** telling kinds of medicine apart, or judging whether a package is real.

## Visual model (EfficientNetB0, or ResNet50)

- **For:** one extra hint. It scores how much a package looks like the counterfeit examples it learned from.
- **The score is not the probability that a medicine is counterfeit.** The decision rules use it in one way: a
  high score holds back "Appears genuine". It can never make a result "Suspicious".
- **Expect it to fail on brands it has not seen.** The public sets are small, cover few brands and were each
  photographed in one place. A good result on their test photos says little about a pharmacy shelf. Compare
  `unseen_source` with `test` in the results file: the first is closer to the truth.
- **Nobody has confirmed the labels** of the public sets in a laboratory.
- Photos are never mirrored during training, because mirrored print does not exist.

## Print detector (YOLOv8n)

- **For:** finding the name, batch number and dates. The app reads the whole package instead.
- Connect it only after measuring that it improves the exact-match results in
  [EVALUATION.md](../../docs/EVALUATION.md).

## License

YOLOv8 and its weights come from Ultralytics under **AGPL-3.0**. Offering this app to others over a network means
publishing its source code under the same license, or buying a license from Ultralytics. The training photos have
their own terms, listed in [DATASETS.md](../../datasets/DATASETS.md).
