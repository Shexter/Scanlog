# Public Ultrasound Data Sources & License Verification (`DATA_SOURCES.md`)

> **Portfolio project. Synthetic and public data only. Not for clinical use.**

Every sample ultrasound image, cine loop, and DICOM file used by ScanLog's demo seeders and burned-in PHI redaction benchmark (`eval/run_eval.py`) comes from **verified permissively licensed public datasets** containing **zero real patient identifiers**. Synthetic names, MRNs, and dates of birth used in `eval/` are generated at runtime with Python `Faker`.

Large media files are **never committed to Git**; run `uv run --project backend python scripts/download_data.py` (added in `M4`/`M5`) to fetch pinned, checksummed sample files on demand.

---

## 1. `pydicom-data` Official Ultrasound DICOM Test Suite

- **Primary Source:** <https://github.com/pydicom/pydicom-data> (pinned commit `39a2eb31815eec435dc26c322c27aec5cfcbddb6`)
- **SPDX License:** `MIT` (`Copyright (c) 2020 Dicom in Python`; `pydicom` core library `MIT AND BSD-3-Clause`)
- **Files Used (Single-Frame & Multi-Frame Ultrasound DICOMs):**
  - `US1_UNCR.dcm` — Uncompressed Ultrasound image
  - `US1_J2KR.dcm` — JPEG 2000 Ultrasound image
  - `OBXXXX1A.dcm` & `OBXXXX1A_2frame.dcm` — Single-frame and 2-frame cine Ultrasound (`8-bit` paletted / multi-frame)
  - `OBXXXX1A_rle_2frame.dcm` — RLE lossless 2-frame cine Ultrasound
  - `gdcm-US-ALOKA-16.dcm` — 16-bit Ultrasound frame
- **How ScanLog Uses It:** Validates DICOM PS3.15 tag scrubbing (`scrub_dicom_tags`), multi-frame extraction (`extract_frames`), and private/overlay plane stripping in `M4`.

---

## 2. COVID-19 POCUS Lung Ultrasound Dataset (`CC-BY-4.0` Allowlisted Subset Only)

- **Primary Source:** Born et al., <https://github.com/jannisborn/covid19_ultrasound> (pinned commit `c9b44347f2c109db2ea54fc040d743a4727f82e9`)
- **Reference Publication:** Born, J. et al. (2021). * Accelerating Detection of Lung Pathologies with Explainable Ultrasound Image Analysis.* Applied Sciences, 11(2), 672. DOI: `10.3390/app11020672`.
- **SPDX License:** **`CC-BY-4.0` (Strict Per-File Allowlist)**
- **License Verification Note:** The upstream repository mixes per-file licenses in `data/dataset_metadata.csv` (including `CC BY-NC 4.0` and `CC BY-NC-SA 4.0` entries). ScanLog's downloader enforces a **strict hardcoded allowlist** selecting **only** files verified in `dataset_metadata.csv` with `InThisRepo == "Yes"` and `License == "CC BY 4.0"` (such as the Charlotte Buhre / Born et al. `Source ID 14` `.mp4` lung ultrasound cine loops under `data/pocus_videos/convex/` and `data/pocus_videos/linear/`), excluding all `NC`/`SA` assets and `Lung Severity Score` annotations.
- **Attribution:** Contains public POCUS lung ultrasound cine loops curated by Born et al. (2021) and respective `CC BY 4.0` clinical contributors documented in `dataset_metadata.csv`, licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).

---

## 3. BUSI — Breast Ultrasound Images Dataset

- **Primary Source:** Al-Dhabyani et al. (2020), *Dataset of breast ultrasound images*, Data in Brief, 28, 104863 (`10.1016/j.dib.2019.104863`); archived on Zenodo at `10.5281/zenodo.21128640` (`https://zenodo.org/records/21128640`).
- **SPDX License:** `CC-BY-4.0`
- **Download Strategy:** `scripts/download_data.py` uses HTTP `Range` (`206 Partial Content`) against Zenodo's archive central directory (`< 3 MB` transfer) to fetch a small deterministic sample of ultrasound frames without downloading the full 161 MB zip.
- **Attribution:** Al-Dhabyani W, Gomaa M, Khaled H, Fahmy A. *Dataset of breast ultrasound images.* Data in Brief. 2020 Feb;28:104863, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
