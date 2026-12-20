# Evaluation

Every number on this page was measured by [scripts/evaluate.py](../scripts/evaluate.py) or by a training run, and
copied here by the script. The raw results are in [docs/results](results). Nothing is estimated or taken from
other projects.

**Read this first**

- **MediGuard has never been tested on counterfeit medicines.** No number here says how well it finds them.
- **The whole checks use drawn boxes**, not photographs. They have clean print and no folds, foil or dotted ink.
  Expect worse results in real use.
- The range after each share is its 95% confidence interval.

## Trained models

| Model | Test result | Command |
| --- | --- | --- |
| Package detector, YOLOv8n | **Not trained** | `npm run train -- yolo --install` |
| Print detector, YOLOv8n | **Not trained** | `npm run train -- yolo --task label --install` |
| Visual model, EfficientNetB0 | **Not trained** | `npm run train -- cnn --install` |
| The same, with synthetic photos | **Not trained** | `npm run train -- cnn --synthetic` |
| Visual model, ResNet50 | **Not trained** | `npm run train -- cnn --arch resnet50 --install` |
| The same, with synthetic photos | **Not trained** | `npm run train -- cnn --arch resnet50 --synthetic` |

Until a model is trained, the app finds the package with a general model or by its print, leaves the visual score empty, and says so in every result. No accuracy is claimed for real counterfeits.

## Reading the name on real product photos

**Not measured.** Run `npm run evaluate -- names`.

## Reading the project's own photos

**Not measured.** The correct values must first be filled in by eye. See [own_ocr_test](../datasets/own_ocr_test/README.md).

## Reading all fields on drawn boxes

**Not measured.** Run `npm run evaluate -- text`.

## How small a photo can be

The same clear boxes, shrunk. The box fills about 70% of the width. This decides `QUALITY_MIN_SHORT_SIDE`, below which a photo is refused.

| Shorter side | CER | Batch right | Expiry right |
| --- | --- | --- | --- |
| 240 px | 1.4% | **100.0%** (20 of 20; 84 to 100%) | **100.0%** (20 of 20; 84 to 100%) |
| 320 px | 1.4% | **100.0%** (20 of 20; 84 to 100%) | **100.0%** (20 of 20; 84 to 100%) |
| 400 px | 0.9% | **100.0%** (20 of 20; 84 to 100%) | **100.0%** (20 of 20; 84 to 100%) |
| 480 px | 0.7% | **100.0%** (20 of 20; 84 to 100%) | **100.0%** (20 of 20; 84 to 100%) |
| 640 px | 0.6% | **100.0%** (20 of 20; 84 to 100%) | **100.0%** (20 of 20; 84 to 100%) |
| 960 px | 0.6% | **100.0%** (20 of 20; 84 to 100%) | **100.0%** (20 of 20; 84 to 100%) |

Measured on 2026-12-20 at commit `6964a32` with `npm run evaluate -- size --count 20`.

## How blurry a photo can be

Drawn boxes, half of them hard, more and more out of focus or shaken in a random direction, grouped by the sharpness the app measures. This decides `QUALITY_MIN_SHARPNESS`, below which a photo is refused.

| Blur | Sharpness | Photos | CER | Batch right | Expiry right | Expiry read, but wrong |
| --- | --- | --- | --- | --- | --- | --- |
| unfocused | 0 to 0.01 | 11 | 49.3% | **45.5%** (5 of 11; 21 to 72%) | **45.5%** (5 of 11; 21 to 72%) | **0.0%** (0 of 11; 0 to 26%) |
| unfocused | 0.01 to 0.02 | 14 | 37.4% | **64.3%** (9 of 14; 39 to 84%) | **57.1%** (8 of 14; 33 to 79%) | **0.0%** (0 of 14; 0 to 22%) |
| unfocused | 0.02 to 0.03 | 10 | 29.1% | **70.0%** (7 of 10; 40 to 89%) | **70.0%** (7 of 10; 40 to 89%) | **0.0%** (0 of 10; 0 to 28%) |
| unfocused | 0.03 to 0.045 | 12 | 22.1% | **83.3%** (10 of 12; 55 to 95%) | **83.3%** (10 of 12; 55 to 95%) | **0.0%** (0 of 12; 0 to 24%) |
| unfocused | 0.045 to 0.06 | 10 | 1.2% | **100.0%** (10 of 10; 72 to 100%) | **100.0%** (10 of 10; 72 to 100%) | **0.0%** (0 of 10; 0 to 28%) |
| unfocused | 0.06 to 0.09 | 13 | 0.9% | **100.0%** (13 of 13; 77 to 100%) | **100.0%** (13 of 13; 77 to 100%) | **0.0%** (0 of 13; 0 to 23%) |
| unfocused | 0.09 to 0.15 | 14 | 0.6% | **100.0%** (14 of 14; 78 to 100%) | **100.0%** (14 of 14; 78 to 100%) | **0.0%** (0 of 14; 0 to 22%) |
| unfocused | 0.15 to 1 | 12 | 0.5% | **100.0%** (12 of 12; 76 to 100%) | **100.0%** (12 of 12; 76 to 100%) | **0.0%** (0 of 12; 0 to 24%) |
| shaken | 0 to 0.01 | 3 | 76.8% | **0.0%** (0 of 3; 0 to 56%) | **0.0%** (0 of 3; 0 to 56%) | **0.0%** (0 of 3; 0 to 56%) |
| shaken | 0.01 to 0.02 | 2 | 80.5% | **0.0%** (0 of 2; 0 to 66%) | **0.0%** (0 of 2; 0 to 66%) | **0.0%** (0 of 2; 0 to 66%) |
| shaken | 0.02 to 0.03 | 5 | 83.7% | **0.0%** (0 of 5; 0 to 43%) | **0.0%** (0 of 5; 0 to 43%) | **0.0%** (0 of 5; 0 to 43%) |
| shaken | 0.03 to 0.045 | 10 | 52.2% | **10.0%** (1 of 10; 2 to 40%) | **20.0%** (2 of 10; 6 to 51%) | **0.0%** (0 of 10; 0 to 28%) |
| shaken | 0.045 to 0.06 | 9 | 14.2% | **44.4%** (4 of 9; 19 to 73%) | **66.7%** (6 of 9; 35 to 88%) | **0.0%** (0 of 9; 0 to 30%) |
| shaken | 0.06 to 0.09 | 8 | 7.0% | **75.0%** (6 of 8; 41 to 93%) | **87.5%** (7 of 8; 53 to 98%) | **0.0%** (0 of 8; 0 to 32%) |
| shaken | 0.09 to 0.15 | 5 | 11.1% | **80.0%** (4 of 5; 38 to 96%) | **80.0%** (4 of 5; 38 to 96%) | **0.0%** (0 of 5; 0 to 43%) |
| shaken | 0.15 to 1 | 6 | 5.3% | **100.0%** (6 of 6; 61 to 100%) | **100.0%** (6 of 6; 61 to 100%) | **0.0%** (0 of 6; 0 to 39%) |

Measured on 2026-12-20 at commit `6964a32` with `npm run evaluate -- blur`.

## Whole checks

**Not measured.** Run `npm run evaluate -- decisions`.

## Time and memory

**Not measured.** Run `npm run evaluate -- speed`.
