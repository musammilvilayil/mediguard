# Your own photos, for measuring text reading

Put the photos next to this file or keep them anywhere else, and describe each one in `labels.csv`:

| Column | What to write |
|---|---|
| `file` | The file name, such as `box-01.png` |
| `name` | The medicine name as printed |
| `batch` | The batch number as printed |
| `mfg` | The manufacturing date as printed, such as `03/2025` |
| `expiry` | The expiry date as printed, such as `02/2028` |

Read the values from the package with your own eyes. **Do not copy them from the app's results**, because then
the test would only show that the app agrees with itself. Leave a column empty when it is not printed on that
side of the package.

Then run:

```powershell
npm run evaluate -- ocr --own path/to/photos
```

These photos are only for testing. They are never used to train anything, and they stay out of git.
