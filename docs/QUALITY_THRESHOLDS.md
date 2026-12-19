# Image quality limits

How the limits in `.env` were chosen. Every number here was measured with:

```powershell
python scripts/measure_quality.py
```

Run it with the Python in `~/.mediguard/venv`. Measured on 2026-12-19, 296 photos, about a minute.

> **These are computer-drawn photos, not real ones.** The limits separate them well, but real packages,
> cameras and lighting vary more. Check the limits again when real photos are available:
> `python scripts/measure_quality.py path/to/photos`

## Limits

| Setting | Default | Photo is refused when |
|---|---|---|
| `QUALITY_MIN_SHORT_SIDE` | 480 | its shorter side has fewer pixels |
| `QUALITY_MIN_SHARPNESS` | 0.09 | sharpness is lower: blurry |
| `QUALITY_MIN_BRIGHTNESS` | 30 | average brightness (0 to 255) is lower: too dark |
| `QUALITY_MAX_BRIGHTNESS` with `QUALITY_MIN_CONTRAST` | 225 and 18 | it is brighter **and** has less contrast: washed out |
| `QUALITY_MAX_GLARE_RATIO` | 0.05 | never. A larger pure-white patch only gives a warning |

`QUALITY_MIN_SHORT_SIDE` is a starting value. Whether print is readable at that size can only be measured
once text reading exists (Phase 3).

## Measurements

| Photos | Count | Sharpness | Brightness | Contrast | Glare | Refused | Issues found |
|---|---|---|---|---|---|---|---|
| good | 24 | 0.224 to 0.242 | 87.8 to 178.4 | 20.3 to 51.5 | 0 to 0 | 0 | none |
| good, 12 MP phone size | 8 | 0.455 to 0.472 | 99.1 to 147.2 | 22.8 to 51.4 | 0 to 0 | 0 | none |
| good, package far away | 24 | 0.29 to 0.415 | 134.5 to 157 | 20.2 to 28.6 | 0 to 0 | 0 | none |
| slightly soft (sigma 1.5) | 24 | 0.113 to 0.125 | 87.3 to 177.9 | 19.1 to 50.5 | 0 to 0 | 0 | none |
| blurry (sigma 3) | 24 | 0.019 to 0.031 | 87.3 to 177.9 | 17.6 to 49.4 | 0 to 0 | 24 | blurry 24 |
| blurry (sigma 6) | 24 | 0.003 to 0.006 | 87.3 to 178 | 15.9 to 48 | 0 to 0 | 24 | blurry 24 |
| motion blur (35 px) | 24 | 0.061 to 0.075 | 87.8 to 178.5 | 16.6 to 48.6 | 0 to 0 | 24 | blurry 24 |
| noisy but sharp | 24 | 0.227 to 0.245 | 87.3 to 177.9 | 20.8 to 51.6 | 0 to 0 | 0 | none |
| blurry (sigma 6) and noisy | 24 | 0.009 to 0.016 | 86.8 to 177.4 | 16.5 to 48.2 | 0 to 0 | 24 | blurry 24 |
| dim room (40% light) | 24 | 0.224 to 0.243 | 34.7 to 71 | 8.1 to 20.6 | 0 to 0 | 0 | none |
| very dark (15% light) | 24 | 0.075 to 0.233 | 12.8 to 26.3 | 3.1 to 7.7 | 0 to 0 | 24 | blurry 16, too_dark 24 |
| washed out | 24 | 0 to 0.094 | 236.4 to 245.4 | 2.1 to 5.2 | 0 to 0.357 | 24 | blurry 23, glare 5, too_bright 24 |
| glare on the box | 24 | 0.072 to 0.211 | 130.6 to 193.6 | 45.4 to 65.3 | 0.108 to 0.2977 | 4 | blurry 4, glare 24 |

4 of the 24 glare photos were refused as blurry, because the reflection covered most of the print.

## Why sharpness is not the plain Laplacian variance

The plain measure falls with light and with empty background, not only with blur. With a limit of 60 it
refused 30 of 30 sharp photos taken in dim light and 25 of 30 with the package further away. Dividing by
local contrast, and measuring only where there is print, fixes both. The lowest sharp photo without
glare scores 0.113 and the highest blurry one 0.075, so the limit is between them.
