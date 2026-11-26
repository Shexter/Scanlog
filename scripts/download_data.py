"""Download pinned, permissively licensed public ultrasound samples (DATA_SOURCES.md).

Never commits large binary assets to Git; writes into `data/raw/` on demand.
All URLs and SPDX licenses (`MIT` and `CC-BY-4.0`) are primary-source verified.
"""

from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data" / "raw"

SAMPLES: list[dict[str, str]] = [
    {
        "filename": "US1_UNCR.dcm",
        "license": "MIT (pydicom-data)",
        "url": (
            "https://github.com/pydicom/pydicom-data/raw/"
            "39a2eb31815eec435dc26c322c27aec5cfcbddb6/data/US1_UNCR.dcm"
        ),
        "sha256": "af5a66e40cd49d15dfbf7b78c850eba0662bdc7339339c3fa13f123a57e812cb",
    },
    {
        "filename": "OBXXXX1A_2frame.dcm",
        "license": "MIT (pydicom-data)",
        "url": (
            "https://github.com/pydicom/pydicom-data/raw/"
            "39a2eb31815eec435dc26c322c27aec5cfcbddb6/data/OBXXXX1A_2frame.dcm"
        ),
        "sha256": "6627f6e46dbf8c16292fb1eaff8807439bcd233dc68099c07f0b83c4093256b1",
    },
    {
        "filename": "Reg_Image_18122_crop.mp4",
        "license": "CC-BY-4.0 (Born et al. 2021 / Charlotte Buhre Source ID 14)",
        "url": (
            "https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/"
            "c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_videos/linear/"
            "Reg_Image_18122_crop.mp4"
        ),
        "sha256": "",
    },
    {
        "filename": "Reg_Image_181739_trimmed_crop.mp4",
        "license": "CC-BY-4.0 (Born et al. 2021 / Charlotte Buhre Source ID 14)",
        "url": (
            "https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/"
            "c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_videos/convex/"
            "Reg_Image_181739_trimmed_crop.mp4"
        ),
        "sha256": "",
    },
    {
        "filename": "Reg_Image_182106_crop.mp4",
        "license": "CC-BY-4.0 (Born et al. 2021 / Charlotte Buhre Source ID 14)",
        "url": (
            "https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/"
            "c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_videos/convex/"
            "Reg_Image_182106_crop.mp4"
        ),
        "sha256": "",
    },
    {
        "filename": "Cov_Oliviera_2020_Fig14.jpg",
        "license": "CC-BY-4.0 (Oliveira et al. 2020, DOI 10.1590/0100-3984.2020.0051)",
        "url": (
            "https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/"
            "c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_images/linear/"
            "Cov_Oliviera_2020_Fig14.jpg"
        ),
        "sha256": "",
    },
    {
        "filename": "Cov_Oliviera_2020_Fig4A.jpg",
        "license": "CC-BY-4.0 (Oliveira et al. 2020, DOI 10.1590/0100-3984.2020.0051)",
        "url": (
            "https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/"
            "c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_images/convex/"
            "Cov_Oliviera_2020_Fig4A.jpg"
        ),
        "sha256": "",
    },
]


def download_all(dest_dir: Path = DATA_DIR) -> list[Path]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for item in SAMPLES:
        out = dest_dir / item["filename"]
        if out.exists():
            saved.append(out)
            continue
        print(f"Downloading {item['filename']} [{item['license']}]...")
        with urllib.request.urlopen(item["url"], timeout=30) as resp:  # noqa: S310
            payload = resp.read()
        expected = item.get("sha256", "")
        if expected:
            actual = hashlib.sha256(payload).hexdigest()
            if actual != expected:
                raise ValueError(f"SHA-256 mismatch for {item['filename']}: {actual} != {expected}")
        out.write_bytes(payload)
        saved.append(out)
    return saved


if __name__ == "__main__":
    paths = download_all()
    print(f"Ready: {len(paths)} sample files in {DATA_DIR}")
