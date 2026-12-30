"""Downloads the public YOLOv8n weights (6 MB), the fallback until a package model is trained.

Safe to skip: without the file, checks use simple region detection.
"""

import hashlib
import sys
import urllib.request
from pathlib import Path

URL = "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt"
SHA256 = "f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36"
TARGET = Path(__file__).resolve().parents[1] / "model_weights" / "yolov8n.pt"
# Where they were before model_weights moved out of backend.
OLD = TARGET.parents[1] / "backend" / "model_weights" / TARGET.name


def main() -> None:
    if TARGET.is_file() and hashlib.sha256(TARGET.read_bytes()).hexdigest() == SHA256:
        print("YOLOv8n weights are already here.")
        return
    if OLD.is_file() and hashlib.sha256(OLD.read_bytes()).hexdigest() == SHA256:
        OLD.replace(TARGET)
        print("Moved the YOLOv8n weights to model_weights.")
        return
    try:
        with urllib.request.urlopen(URL, timeout=60) as response:
            data = response.read()
    except OSError as error:
        sys.exit(
            f"Could not download the YOLOv8n weights ({error}). Checks will work without them."
        )
    if hashlib.sha256(data).hexdigest() != SHA256:
        sys.exit("The downloaded weights are not the expected file, so they were not saved.")
    TARGET.write_bytes(data)
    print(f"Saved {TARGET.name}.")


if __name__ == "__main__":
    main()
