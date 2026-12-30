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
| Package detector, YOLOv8n | precision 0.9502, recall 0.9261, map50 0.9669, map50 95 0.8346 on 817 test photos | `npm run train -- yolo --task package --batch 32 --install` |
| Print detector, YOLOv8n | precision 0.5114, recall 0.3438, map50 0.2629, map50 95 0.1002 on 17 test photos | `npm run train -- yolo --task label --batch 32 --install` |
| Visual model, EfficientNetB0 | precision 0.8442, recall 0.9282, f1 0.8842, false alarm rate 0.1092, roc auc 0.97, confusion tp 168, fp 31, fn 13, tn 253 on 465 test photos | `npm run train -- cnn --arch efficientnet_b0 --workers 2 --leave-one-source-out --install` |
| The same, with synthetic photos | precision 0.7889, recall 0.8674, f1 0.8263, false alarm rate 0.1479, roc auc 0.9332, confusion tp 157, fp 42, fn 24, tn 242 on 465 test photos | `npm run train -- cnn --arch efficientnet_b0 --workers 2 --synthetic` |
| Visual model, ResNet50 | precision 0.8615, recall 0.9282, f1 0.8936, false alarm rate 0.0951, roc auc 0.9611, confusion tp 168, fp 27, fn 13, tn 257 on 465 test photos | `npm run train -- cnn --arch resnet50 --workers 2 --install` |
| The same, with synthetic photos | precision 0.8291, recall 0.7238, f1 0.7729, false alarm rate 0.0951, roc auc 0.894, confusion tp 131, fp 27, fn 50, tn 257 on 465 test photos | `npm run train -- cnn --arch resnet50 --workers 2 --synthetic` |

Trained without one source and then tested on it, which is closer to real use:

| Model | Source never seen | Photos | Precision | Recall |
| --- | --- | --- | --- | --- |
| Visual model, EfficientNetB0 | drkehowler-prototype | 863 | 0.6806 | 0.6952 |
| Visual model, EfficientNetB0 | harshini-counterfeit | 1984 | 0.2927 | 0.6897 |
| Visual model, EfficientNetB0 | kpf72-authenticity | 256 | 0.8333 | 0.5128 |

A trained model is used by the app only if its file is in `model_weights`. The [model card](../model_weights/MODEL_CARD.md) says which ones are, and why the others are left out. Without a model the app does that step in a simpler way or skips it, and says so in every result. No accuracy is claimed for real counterfeits.

## Reading the name on real product photos

Real product photos from an Italian online shop: one clean package on white, 450 × 450 pixels. The shop's list gives each name. The brand is the part before the star, such as `BUSCOPAN` in `BUSCOPAN*6SUPP 10MG`. The records held all 487 brands of the list, so each photo could be mistaken for any other.

| Of 713 photos | Share |
| --- | --- |
| The brand is in the text that was read | **85.5%** (610 of 713; 83 to 88%) |
| The same, allowing a small misreading | **92.2%** (657 of 713; 90 to 94%) |
| Matched to the right record | **68.0%** (485 of 713; 65 to 71%) |
| Matched to a record of the same family | **9.4%** (67 of 713; 7 to 12%) |
| Matched to a different brand | **6.3%** (45 of 713; 5 to 8%) |
| Not matched to any record | **16.3%** (116 of 713; 14 to 19%) |

5 more files of the set are web pages saved as `.jpg` and were left out. Same family means the first five letters are the same, such as `ACTIGRIP` for `ACTIGRIP GIORNO NOTTE`. These photos show no batch number or dates, so they measure the name only. The image-quality checks complained about some of these photos. This is how often the brand could be read anyway, allowing a small misreading:

| Complaint | Brand read anyway |
| --- | --- |
| blurry | **0.0%** (0 of 1; 0 to 79%) |
| glare | **91.9%** (511 of 556; 89 to 94%) |
| low_contrast | **76.5%** (13 of 17; 53 to 90%) |
| slightly_blurry | **100.0%** (4 of 4; 51 to 100%) |
| too_bright | **90.2%** (222 of 246; 86 to 93%) |
| too_dark | **87.0%** (40 of 46; 74 to 94%) |

Measured on 2026-12-20 at commit `face669` with `npm run evaluate -- names`.

## Reading the project's own photos

**Not measured.** The correct values must first be filled in by eye. See [annotated_ocr](../datasets/annotated_ocr/README.md).

## Reading all fields on drawn boxes

Drawn boxes with random names, batch numbers, dates, label styles and font sizes. *Hard* photos are smaller, more tilted, dimmer, softer, noisier and have paler print. CER and WER are the share of characters and words that were read wrong. A field counts only when it is exactly right.

| Photos | CER | WER | Name | Batch | Made | Expiry | All four |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Clear | 0.4% | 4.2% | **100.0%** (60 of 60; 94 to 100%) | **100.0%** (60 of 60; 94 to 100%) | **100.0%** (60 of 60; 94 to 100%) | **100.0%** (60 of 60; 94 to 100%) | **100.0%** (60 of 60; 94 to 100%) |
| Hard | 0.4% | 4.5% | **100.0%** (60 of 60; 94 to 100%) | **100.0%** (60 of 60; 94 to 100%) | **100.0%** (60 of 60; 94 to 100%) | **100.0%** (60 of 60; 94 to 100%) | **100.0%** (60 of 60; 94 to 100%) |

A value that is read wrong matters more than one that is not read, because it can cause a false alert. Read, but wrong: clear: batch **0.0%** (0 of 60; 0 to 6%), expiry date **0.0%** (0 of 60; 0 to 6%); hard: batch **0.0%** (0 of 60; 0 to 6%), expiry date **0.0%** (0 of 60; 0 to 6%).

Measured on 2026-12-20 at commit `face669` with `npm run evaluate -- text`.

## How small a photo can be

The same clear boxes, shrunk. The box fills about 70% of the width. Photos with a shorter side below `QUALITY_LOW_SIDE` lose points, and those below `QUALITY_MIN_SIDE` are refused.

| Shorter side | CER | Batch right | Expiry right |
| --- | --- | --- | --- |
| 240 px | 2.0% | **100.0%** (20 of 20; 84 to 100%) | **100.0%** (20 of 20; 84 to 100%) |
| 320 px | 0.9% | **100.0%** (20 of 20; 84 to 100%) | **100.0%** (20 of 20; 84 to 100%) |
| 400 px | 0.7% | **100.0%** (20 of 20; 84 to 100%) | **100.0%** (20 of 20; 84 to 100%) |
| 480 px | 0.7% | **100.0%** (20 of 20; 84 to 100%) | **100.0%** (20 of 20; 84 to 100%) |
| 640 px | 0.6% | **100.0%** (20 of 20; 84 to 100%) | **100.0%** (20 of 20; 84 to 100%) |
| 960 px | 0.6% | **100.0%** (20 of 20; 84 to 100%) | **100.0%** (20 of 20; 84 to 100%) |

Measured on 2026-12-20 at commit `face669` with `npm run evaluate -- size --count 20`.

## How blurry a photo can be

Drawn boxes, half of them hard, more and more out of focus or shaken in a random direction, grouped by the sharpness the app measures. A photo below `QUALITY_BLURRY` loses 30 points, and one below `QUALITY_SOFT` 10. A difference from the records in a blurry photo is never called suspicious, because it may be a reading error.

| Blur | Sharpness | Photos | CER | Batch right | Expiry right | Expiry read, but wrong |
| --- | --- | --- | --- | --- | --- | --- |
| unfocused | 5 to 10 | 46 | 35.6% | **65.2%** (30 of 46; 51 to 77%) | **67.4%** (31 of 46; 53 to 79%) | **0.0%** (0 of 46; 0 to 8%) |
| unfocused | 10 to 15 | 12 | 1.0% | **100.0%** (12 of 12; 76 to 100%) | **100.0%** (12 of 12; 76 to 100%) | **0.0%** (0 of 12; 0 to 24%) |
| unfocused | 15 to 20 | 8 | 1.1% | **100.0%** (8 of 8; 68 to 100%) | **100.0%** (8 of 8; 68 to 100%) | **0.0%** (0 of 8; 0 to 32%) |
| unfocused | 20 to 25 | 4 | 0.7% | **100.0%** (4 of 4; 51 to 100%) | **100.0%** (4 of 4; 51 to 100%) | **0.0%** (0 of 4; 0 to 49%) |
| unfocused | 25 to 40 | 6 | 0.4% | **100.0%** (6 of 6; 61 to 100%) | **100.0%** (6 of 6; 61 to 100%) | **0.0%** (0 of 6; 0 to 39%) |
| unfocused | 40 to 60 | 6 | 0.2% | **100.0%** (6 of 6; 61 to 100%) | **100.0%** (6 of 6; 61 to 100%) | **0.0%** (0 of 6; 0 to 39%) |
| unfocused | 60 to 100 | 6 | 0.2% | **100.0%** (6 of 6; 61 to 100%) | **100.0%** (6 of 6; 61 to 100%) | **0.0%** (0 of 6; 0 to 39%) |
| unfocused | 100 to 200 | 8 | 1.0% | **100.0%** (8 of 8; 68 to 100%) | **100.0%** (8 of 8; 68 to 100%) | **0.0%** (0 of 8; 0 to 32%) |
| shaken | 5 to 10 | 14 | 72.3% | **7.1%** (1 of 14; 1 to 31%) | **7.1%** (1 of 14; 1 to 31%) | **0.0%** (0 of 14; 0 to 22%) |
| shaken | 10 to 15 | 15 | 29.7% | **33.3%** (5 of 15; 15 to 58%) | **53.3%** (8 of 15; 30 to 75%) | **0.0%** (0 of 15; 0 to 20%) |
| shaken | 15 to 20 | 7 | 16.0% | **42.9%** (3 of 7; 16 to 75%) | **71.4%** (5 of 7; 36 to 92%) | **0.0%** (0 of 7; 0 to 35%) |
| shaken | 20 to 25 | 2 | 0.7% | **100.0%** (2 of 2; 34 to 100%) | **100.0%** (2 of 2; 34 to 100%) | **0.0%** (0 of 2; 0 to 66%) |
| shaken | 25 to 40 | 4 | 7.9% | **100.0%** (4 of 4; 51 to 100%) | **100.0%** (4 of 4; 51 to 100%) | **0.0%** (0 of 4; 0 to 49%) |
| shaken | 40 to 60 | 5 | 0.8% | **100.0%** (5 of 5; 57 to 100%) | **100.0%** (5 of 5; 57 to 100%) | **0.0%** (0 of 5; 0 to 43%) |
| shaken | 60 to 100 | 1 | 0.0% | **100.0%** (1 of 1; 21 to 100%) | **100.0%** (1 of 1; 21 to 100%) | **0.0%** (0 of 1; 0 to 79%) |

Measured on 2026-12-20 at commit `face669` with `npm run evaluate -- blur`.

## Whole checks

Complete checks, from the uploaded file to the answer, against 60 made-up records. Half the photos are clear and half are hard. No trained detector, visual model or Gemini took part.

| What the photo shows | Right answer | Genuine | Suspicious | Unable |
| --- | --- | --- | --- | --- |
| matches the record | APPEARS_GENUINE | 40 | 0 | 0 |
| wrong expiry date | SUSPICIOUS | 0 | 40 | 0 |
| wrong manufacturing date | SUSPICIOUS | 0 | 40 | 0 |
| batch of another medicine | SUSPICIOUS | 0 | 40 | 0 |
| misspelled name | SUSPICIOUS | 0 | 36 | 4 |
| expired, matches the record | APPEARS_GENUINE | 40 | 0 | 0 |
| batch not in the records | UNABLE_TO_VERIFY | 0 | 0 | 40 |
| medicine not in the records | UNABLE_TO_VERIFY | 0 | 0 | 40 |
| blurry photo | UNABLE_TO_VERIFY | 0 | 0 | 40 |
| no package | UNABLE_TO_VERIFY | 0 | 0 | 40 |

|  | Clear photos | Hard photos |
| --- | --- | --- |
| The right record was found, when there is one | **100.0%** (60 of 60; 94 to 100%) | **100.0%** (60 of 60; 94 to 100%) |
| Sensitivity: a box that differs from its record is called suspicious | **97.5%** (78 of 80; 91 to 99%) | **97.5%** (78 of 80; 91 to 99%) |
| A box that differs from its record appears genuine | **0.0%** (0 of 80; 0 to 5%) | **0.0%** (0 of 80; 0 to 5%) |
| False alerts: any other photo is called suspicious | **0.0%** (0 of 120; 0 to 3%) | **0.0%** (0 of 120; 0 to 3%) |
| False alerts on boxes that match their record | **0.0%** (0 of 40; 0 to 9%) | **0.0%** (0 of 40; 0 to 9%) |
| Appears genuine without a matching record | **0.0%** (0 of 80; 0 to 5%) | **0.0%** (0 of 80; 0 to 5%) |
| An expired box is reported as expired | **100.0%** (20 of 20; 84 to 100%) | **100.0%** (20 of 20; 84 to 100%) |
| Inconclusive, although the photo shows a recorded batch | **1.7%** (2 of 120; 0 to 6%) | **1.7%** (2 of 120; 0 to 6%) |

A suspicious box here is one whose printed batch, dates or name differ from its record. That is all the app can notice. **A copy with the right batch number and dates would pass.**

Measured on 2026-12-20 at commit `face669` with `npm run evaluate -- decisions`.

## Time and memory

**Not measured.** Run `npm run evaluate -- speed`.
