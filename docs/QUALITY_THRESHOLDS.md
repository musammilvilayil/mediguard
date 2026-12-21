# Photo quality score

Every photo starts with 100 points and loses some for each problem. The measures are taken on a copy of at most 1024
pixels, so that the size of the photo does not change them. The limits and points come from the addendum.

| Problem | Setting | Default | Points |
|---|---|---|---|
| Very small | `QUALITY_LOW_SIDE` | shorter side under 180 pixels | 35 |
| Blurry | `QUALITY_BLURRY` | sharpness under 25 | 30 |
| Slightly blurry | `QUALITY_SOFT` | sharpness under 60 | 10 |
| Too dark | `QUALITY_DARK` | average brightness under 45 of 255 | 20 |
| Too bright | `QUALITY_BRIGHT` | average brightness over 235 | 20 |
| Glare | `QUALITY_GLARE` | more than 28% of the photo is pure white | 15 |
| Little contrast | `QUALITY_LOW_CONTRAST` | contrast under 18 | 15 |

**Only two things stop a photo from being read**: a shorter side under 120 pixels (`QUALITY_MIN_SIDE`) or a contrast under 8
(`QUALITY_MIN_CONTRAST`). For everything else the app reads what it can, lists the problem and gives a tip.

Sharpness is the variance of the Laplacian, brightness the average and contrast the standard deviation of the grey photo.
The app also reports how much of the photo the package fills. That costs no points.

## What the score changes

- A **blurry** photo never gives "Appears genuine" or "Suspicious", because a difference may be a reading error.
- All other problems only lower the evidence number and are shown with the result.

## Do the limits fit?

Measured on drawn boxes. The full tables, with the commands that made them, are in [EVALUATION.md](EVALUATION.md).

| Photos | Batch right | Expiry right | Batch read, but wrong | Expiry read, but wrong |
|---|---|---|---|---|
| Shorter side of 240 pixels, sharp | 20 of 20 | 20 of 20 | not counted | not counted |
| Out of focus, sharpness 5 to 10 | 30 of 46 | 31 of 46 | 3 of 46 | 0 of 46 |
| Out of focus, sharpness 10 to 25 | 24 of 24 | 24 of 24 | 0 of 24 | 0 of 24 |
| Out of focus, sharpness 25 to 200 | 26 of 26 | 26 of 26 | 0 of 26 | 0 of 26 |
| Shaken, sharpness 5 to 20 | 9 of 36 | 14 of 36 | 15 of 36 | 0 of 36 |
| Shaken, sharpness 20 to 25 | 2 of 2 | 2 of 2 | 0 of 2 | 0 of 2 |
| Shaken, sharpness 25 to 100 | 10 of 10 | 10 of 10 | 0 of 10 | 0 of 10 |

- **Below 25, shaken photos are dangerous.** In 15 of 36, the app read a wrong batch number. That is why a blurry photo never
  leads to a verdict.
- **The limit is on the safe side for photos out of focus.** Between 10 and 25 they were all read correctly, and still get
  "Unable to verify".
- **A photo between 120 and 240 pixels was not measured.**

> **These are computer-drawn photos, not real ones.** Real packages, cameras and lighting vary more. When you have real
> photos, look at their scores with the Python in `~/.mediguard/venv`:
> `python scripts/measure_quality.py path/to/photos`

## A known weakness

This sharpness also falls in dim light and with a large empty background, not only with blur. A sharp photo in a dim room can
therefore be called blurry. An earlier version corrected for this. The addendum asks for the plain measure, so that is
what the app uses now. `QUALITY_BLURRY` can be lowered if this happens often.
