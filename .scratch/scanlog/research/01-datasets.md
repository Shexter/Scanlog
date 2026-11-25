# Research 01: Verified Public Ultrasound Datasets for ScanLog Evaluation & Seeding

**Ticket:** `.scratch/scanlog/issues/01-verify-public-ultrasound-datasets.md`  
**Date Verified:** 2026-11-25  
**Scope:** Primary-source verification of permissive open licenses (`MIT`, `CC-BY-4.0`), attribution obligations, and unauthenticated HTTP download URLs for `scripts/download_data.py` (~10–30 sample ultrasound clips/frames) and `DATA_SOURCES.md`.

---

## Executive Summary & Recommended Selection for `scripts/download_data.py`

Combining small subsets from **three primary-source-verified datasets** covers every media format ScanLog's pipeline (`ADR-0003`–`ADR-0006`) and evaluation harness (`eval/`) require—single-frame DICOM, multi-frame DICOM cine loops, POCUS `.mp4`/`.mov` cine loops, and B-mode `.png`/`.jpg` still frames—in **< 10 MB of total network transfer** with **zero authentication gates**:

| # | Dataset | Modality & Formats | Verified SPDX License | Unauthenticated Direct Download | Recommended Sample Count & Transfer Size |
|---|---|---|---|---|---|
| 1 | **`pydicom-data` Ultrasound Test Files** (`pydicom/pydicom-data`) | Obstetric & General Ultrasound DICOM (`US`, single-frame & 2-frame/multi-frame `.dcm`) | `MIT` (`pydicom` core: `MIT AND BSD-3-Clause`) | GitHub Raw immutable SHA URLs + `pydicom.data.get_testdata_file()` | 6 `.dcm` files (~2.9 MB; +6.1 MB optional `color3d_jpeg_baseline.dcm`) |
| 2 | **`jannisborn/covid19_ultrasound` (`CC-BY-4.0` Verified Subset ONLY)** | POCUS Lung Ultrasound (`.mp4`, `.mov`, `.jpg`, `.png`; linear & convex probes) | `CC-BY-4.0` *(strict per-file allowlist required; repo has mixed licenses)* | GitHub Raw immutable SHA URLs (`HTTP 200`) | 7 `.mp4` cine loops + 5 `.jpg`/`.png` stills (~3.4 MB) |
| 3 | **BUSI — Breast Ultrasound Images Dataset** (Al-Dhabyani et al., 2020; Zenodo `21128640`) | Clinical B-mode Breast Ultrasound still frames (`.png`) | `CC-BY-4.0` | Zenodo REST API `/content` (`HTTP 200` full ZIP + `HTTP 206` byte-range sliceable) | 8–10 `.png` frames via HTTP `Range` (~2.8 MB) or full `BUSI.zip` (161.7 MB) |

---

## Source 1: `pydicom` & `pydicom-data` Official Ultrasound Test Suite

### Primary Sources
- **Data Repository:** https://github.com/pydicom/pydicom-data (pinned `master` commit: `abc42b90985fb6cf385aa4af766d2c9c94a257a4`)
- **Data `LICENSE` File:** https://raw.githubusercontent.com/pydicom/pydicom-data/master/LICENSE
- **Library Repository & `LICENSE`:** https://github.com/pydicom/pydicom / https://raw.githubusercontent.com/pydicom/pydicom/main/LICENSE
- **Official URL & SHA-256 Registries (`pydicom` `main`):**
  - URLs: https://raw.githubusercontent.com/pydicom/pydicom/main/src/pydicom/data/urls.json
  - Hashes: https://raw.githubusercontent.com/pydicom/pydicom/main/src/pydicom/data/hashes.json

### Verified Licensing & Attribution
- **`pydicom-data` SPDX Identifier:** `MIT`
  - Copyright holder in primary `LICENSE`: `Copyright (c) 2020 Dicom in Python` (standard MIT permission grant without restriction on use, modification, or redistribution).
- **`pydicom` Core Library SPDX Identifier:** `MIT AND BSD-3-Clause`
  - Core library is `MIT` (`Copyright (c) 2008-2020 Darcy Mason and pydicom contributors`); generated private dictionary portions derive from Grassroots DICOM (`GDCM`, `Copyright (c) 2006-2016 Mathieu Malaterre`, `Copyright (c) 1993-2005 CREATIS`) under `BSD-3-Clause`.
- **Required Attribution (`DATA_SOURCES.md`):** Retain the `Dicom in Python` / `Darcy Mason and pydicom contributors` MIT copyright notice and license text (plus GDCM BSD-3-Clause notice if referencing `gdcm-*` test fixtures).

### Verified Raw Ultrasound DICOM URLs & SHA-256 Checksums
All files below are accessible either in Python via `pydicom.data.get_testdata_file("<filename>")` or directly over unauthenticated HTTPS (pinned to immutable commit `39a2eb31815eec435dc26c322c27aec5cfcbddb6` as recorded in `pydicom`'s `urls.json`):

| Filename | Description | Size (Bytes) | Official SHA-256 (`hashes.json`) | Verified Direct Raw URL |
|---|---|---|---|---|
| `US1_UNCR.dcm` | Uncompressed Ultrasound (`US`) single-frame image | `922,878` | `af5a66e40cd49d15dfbf7b78c850eba0662bdc7339339c3fa13f123a57e812cb` | https://github.com/pydicom/pydicom-data/raw/39a2eb31815eec435dc26c322c27aec5cfcbddb6/data/US1_UNCR.dcm |
| `US1_J2KR.dcm` | JPEG 2000 lossless Ultrasound (`US`) single-frame image | `153,760` | `2427fdc82d90cd4ce8a69b5157eecb37549902dce138ac15c6456a7eae70b83d` | https://github.com/pydicom/pydicom-data/raw/39a2eb31815eec435dc26c322c27aec5cfcbddb6/data/US1_J2KR.dcm |
| `OBXXXX1A.dcm` | Palette-color Obstetric Ultrasound single-frame image | `486,008` | `164a460bebdc15fbe391ad4bfe4c84672eb2bad57adfe7dad372fd7367b0f63e` | https://github.com/pydicom/pydicom-data/raw/39a2eb31815eec435dc26c322c27aec5cfcbddb6/data/OBXXXX1A.dcm |
| `OBXXXX1A_2frame.dcm` | Multi-frame (2-frame) uncompressed Obstetric Ultrasound | `966,018` | `6627f6e46dbf8c16292fb1eaff8807439bcd233dc68099c07f0b83c4093256b1` | https://github.com/pydicom/pydicom-data/raw/39a2eb31815eec435dc26c322c27aec5cfcbddb6/data/OBXXXX1A_2frame.dcm |
| `OBXXXX1A_rle_2frame.dcm` | Multi-frame (2-frame) RLE-compressed Obstetric Ultrasound | `91,754` | `65bee869c507f535edea93a446a26e941fb9cbc3819e4d73395f11eef56d4687` | https://github.com/pydicom/pydicom-data/raw/39a2eb31815eec435dc26c322c27aec5cfcbddb6/data/OBXXXX1A_rle_2frame.dcm |
| `gdcm-US-ALOKA-16.dcm` | 16-bit Aloka Ultrasound (`US`) test image | `873,140` | `f1a2d5f7c4ffe87dc589b12738084099fe44a436f6980f5d7e96a026ad356d65` | https://github.com/pydicom/pydicom-data/raw/39a2eb31815eec435dc26c322c27aec5cfcbddb6/data/gdcm-US-ALOKA-16.dcm |
| `color3d_jpeg_baseline.dcm` | *(Optional)* Multi-frame JPEG-baseline color Doppler US cine loop | `6,143,990` | `c8798b8abf8ae0a18e8c9952e7c7f75f3cc8465234b1b63f9e3ba3bebb9d5625` | https://github.com/pydicom/pydicom-data/raw/39a2eb31815eec435dc26c322c27aec5cfcbddb6/data/color3d_jpeg_baseline.dcm |

---

## Source 2: POCUS Lung Ultrasound (`jannisborn/covid19_ultrasound` — Verified `CC-BY-4.0` Subset ONLY)

### Primary Sources
- **GitHub Repository:** https://github.com/jannisborn/covid19_ultrasound (pinned `master` commit: `c9b44347f2c109db2ea54fc040d743a4727f82e9`)
- **Repository README & Citation Notice:** https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/master/README.md
- **Data Provenance README:** https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/master/data/README.md
- **Per-File License Ledger (`dataset_metadata.csv`):** https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/master/data/dataset_metadata.csv
- **Dataset Publication (Born et al., 2021):** https://doi.org/10.3390/app11020672 (*Applied Sciences* 11(2), 672, Open Access `CC-BY-4.0`)
- **Upstream Open-Access Journal Sources Cross-Verified via Crossref API (`https://api.crossref.org/works/<doi>`):**
  - `Source ID 30`: Vieira, A. L. S., Pazeli Júnior, J. M., & Bastos, M. G. (2020), *The Ultrasound Journal* — https://doi.org/10.1186/s13089-020-00177-4 (`https://creativecommons.org/licenses/by/4.0`)
  - `Source ID 39`: Volpicelli, G., & Gargani, L. (2020), *The Ultrasound Journal* — https://doi.org/10.1186/s13089-020-00171-w (`https://creativecommons.org/licenses/by/4.0`)
  - `Source ID 46`: Oliveira, R. R. et al. (2020), *Radiologia Brasileira* — https://doi.org/10.1590/0100-3984.2020.0051 (`http://creativecommons.org/licenses/by/4.0/`)

### Critical Licensing Findings & Guardrails
1. **No Universal Repo License (`license: null` on GitHub API):** `jannisborn/covid19_ultrasound` aggregates 374 rows across mixed licenses in `data/dataset_metadata.csv`:
   - `50` in-repo files (`InThisRepo == "Yes"`) are licensed **`CC BY 4.0`** (`SPDX: CC-BY-4.0`).
   - Other rows are **non-permissive** (`87` `CC BY-NC 4.0`, `18` `CC BY-NC-SA 4.0`, `2` `CC BY-NC-SA 3.0`, `9` `COVID-19 emergency license`, plus `175` unhosted web items).
   - Furthermore, `data/README.md` states that the supplementary `"Lung Severity Score"` column added by Gare et al. (2022) is licensed under **`CC BY-NC 4.0`** (`https://creativecommons.org/licenses/by-nc/4.0/`), and the successor `jannisborn/COVID-BLUES` dataset on Hugging Face is `CC-BY-NC-ND-4.0`.
2. **Mandatory Compliance Rule for ScanLog:**
   - `scripts/download_data.py` MUST **only fetch explicitly allowlisted `CC-BY-4.0` files** (verified below) and MUST **never read or redistribute** `CC BY-NC*` media files or the `"Lung Severity Score"` column.
   - **Path Case-Sensitivity Note:** `dataset_metadata.csv` lists `Current location` with capitalized probe directories (`data/pocus_videos/Linear`, `data/pocus_videos/Convex`) or omits `data/`, whereas the actual Git tree on GitHub uses lowercase (`data/pocus_videos/linear/`, `data/pocus_videos/convex/`, `data/pocus_images/linear/`, `data/pocus_images/convex/`). Use the verified lowercase URLs below.

### Required Attribution (`SPDX: CC-BY-4.0`)
Per CC BY 4.0 Section 3(a), `DATA_SOURCES.md` must include creator attribution, link to `https://creativecommons.org/licenses/by/4.0/`, a copyright/source link, and an indication of modifications (e.g., *"Synthetic burned-in PHI text overlaid for OCR benchmark evaluation"*):
- **Dataset & `Source ID 14` (Charlotte Buhre prospective healthy lung POCUS clips):** Born, J., Wiedemann, N., Cossio, M., Buhre, C., Brändle, G., Leidermann, K., Aujayeb, A., Moor, M., Rieck, B., & Borgwardt, K. (2021). *Accelerating Detection of Lung Pathologies with Explainable Ultrasound Image Analysis*. Applied Sciences, 11(2), 672. https://doi.org/10.3390/app11020672 (GitHub: https://github.com/jannisborn/covid19_ultrasound). Licensed under CC BY 4.0.
- **If including `Source ID 30` (`.mov` clips):** Vieira, A. L. S., Pazeli Júnior, J. M., & Bastos, M. G. (2020). *Role of point-of-care ultrasound during the COVID-19 pandemic: our recommendations in the management of dialytic patients*. The Ultrasound Journal, 12, 30. https://doi.org/10.1186/s13089-020-00177-4. Licensed under CC BY 4.0.
- **If including `Source ID 39` (`.mov` clips):** Volpicelli, G., & Gargani, L. (2020). *Sonographic signs and patterns of COVID-19 pneumonia*. The Ultrasound Journal, 12, 22. https://doi.org/10.1186/s13089-020-00171-w. Licensed under CC BY 4.0.
- **If including `Source ID 46` (`.jpg` stills):** Oliveira, R. R. de, Rodrigues, T. P., Silva, P. S. D. da, Gomes, A. C., & Chammas, M. C. (2020). *Lung ultrasound: an additional tool in COVID-19*. Radiologia Brasileira, 53(4), 241–251. https://doi.org/10.1590/0100-3984.2020.0051. Licensed under CC BY 4.0.

### Verified Raw File URLs (`HTTP 200 OK`, Pinned to `c9b44347f2c109db2ea54fc040d743a4727f82e9`)

**7 Browser-Playable `.mp4` POCUS Lung Cine Loops (`Source ID 14`, `CC-BY-4.0`, total 2.53 MB):**
- `Reg_Image_18122_crop.mp4` (`164,803` B, linear): https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_videos/linear/Reg_Image_18122_crop.mp4
- `Reg_Image_181206_crop.mp4` (`659,880` B, linear): https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_videos/linear/Reg_Image_181206_crop.mp4
- `Reg_Image_181432_crop.mp4` (`182,332` B, linear): https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_videos/linear/Reg_Image_181432_crop.mp4
- `Reg_Image_181602_trimmed_crop.mp4` (`643,977` B, convex): https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_videos/convex/Reg_Image_181602_trimmed_crop.mp4
- `Reg_Image_181739_trimmed_crop.mp4` (`163,027` B, convex): https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_videos/convex/Reg_Image_181739_trimmed_crop.mp4
- `Reg_Image_182106_crop.mp4` (`286,987` B, convex): https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_videos/convex/Reg_Image_182106_crop.mp4
- `Reg_Image_182340_crop.mp4` (`431,522` B, convex): https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_videos/convex/Reg_Image_182340_crop.mp4

**Selected `.mov` Cine Loops & `.jpg` Still Frames (`Source IDs 30, 39, 46`, `CC-BY-4.0`):**
- `Reg_recommendations_alines_mov1.mov` (`385,800` B, convex, `10.1186/s13089-020-00177-4`): https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_videos/convex/Reg_recommendations_alines_mov1.mov
- `Cov_recommendations_likebutterfly_mov5.mov` (`418,759` B, convex, `10.1186/s13089-020-00177-4`): https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_videos/convex/Cov_recommendations_likebutterfly_mov5.mov
- `Cov_convex_volpecelli_sonographic_v1.mov` (`1,454,369` B, convex, `10.1186/s13089-020-00171-w`): https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_videos/convex/Cov_convex_volpecelli_sonographic_v1.mov
- `Cov_Oliviera_2020_Fig14.jpg` (`239,403` B, linear, `10.1590/0100-3984.2020.0051`): https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_images/linear/Cov_Oliviera_2020_Fig14.jpg
- `Cov_Oliviera_2020_Fig4A.jpg` (`48,072` B, convex, `10.1590/0100-3984.2020.0051`): https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_images/convex/Cov_Oliviera_2020_Fig4A.jpg
- `Cov_Oliviera_2020_Fig5A.jpg` (`70,875` B, convex, `10.1590/0100-3984.2020.0051`): https://raw.githubusercontent.com/jannisborn/covid19_ultrasound/c9b44347f2c109db2ea54fc040d743a4727f82e9/data/pocus_images/convex/Cov_Oliviera_2020_Fig5A.jpg

---

## Source 3: BUSI — Breast Ultrasound Images Dataset (Al-Dhabyani et al., 2020; Zenodo Mirror)

### Primary Sources
- **Original Peer-Reviewed Data Article:** Al-Dhabyani, W., Gomaa, M., Khaled, H., & Fahmy, A. (2020). *Dataset of breast ultrasound images*. Data in Brief, 28, 104863. https://doi.org/10.1016/j.dib.2019.104863 (ScienceDirect: https://www.sciencedirect.com/science/article/pii/S2352340919312181)
- **Crossref License Metadata Record:** https://api.crossref.org/works/10.1016/j.dib.2019.104863 — confirms `http://creativecommons.org/licenses/by/4.0/`
- **Original Cairo University Author Page Note:** https://scholar.cu.edu.eg/?q=afahmy/pages/dataset no longer exposes a direct static archive download URL (and Kaggle mirrors require authenticated Kaggle API tokens).
- **Verified Unauthenticated Zenodo Mirror Record:** https://zenodo.org/records/21128640 (DOI: https://doi.org/10.5281/zenodo.21128640; Zenodo REST API: https://zenodo.org/api/records/21128640)

### Verified Licensing & Attribution
- **SPDX Identifier:** `CC-BY-4.0` (both upstream *Data in Brief* 2020 dataset release and Zenodo record `21128640` carry `cc-by-4.0`, https://creativecommons.org/licenses/by/4.0/).
- **Required Attribution (`DATA_SOURCES.md`):**
  - *Original Creators:* Al-Dhabyani, W., Gomaa, M., Khaled, H., & Fahmy, A. (2020). *Dataset of breast ultrasound images*. Data in Brief, 28, 104863. https://doi.org/10.1016/j.dib.2019.104863. Licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).
  - *Zenodo Curated Archive Host:* Ortiz de Murua, J., Inés Armas, A., & Heras, J. *Breast Ultrasound Images Dataset (BUSI)* [Data set]. Zenodo. https://doi.org/10.5281/zenodo.21128640. Licensed under CC BY 4.0.
  - *Modification Notice:* State whether frames were cropped, converted, or overlaid with synthetic PHI banners for ScanLog OCR testing.

### Verified Unauthenticated Download URL & Lightweight Byte-Range Extraction
- **Direct Archive URL (`HTTP 200 OK`):** https://zenodo.org/api/records/21128640/files/BUSI.zip/content (also https://zenodo.org/records/21128640/files/BUSI.zip?download=1)
- **Archive Size & Checksum:** `161,657,476` bytes (~154.2 MiB); Zenodo MD5: `c6d336ffa4b0314b1488c7e4c686d7d8`
- **Verified `HTTP 206 Partial Content` Support (`Range` Header):**
  - Live probe confirmed Zenodo's `/api/records/21128640/files/BUSI.zip/content` honors `Range: bytes=...` (`HTTP 206 Partial Content`).
  - `BUSI.zip`'s ZIP Central Directory (`1,261` entries, `121,849` bytes at byte offset `161,535,605`) lists clean individual PNGs (`BUSI/images/benign_1.png` = `258,115` B compressed, `BUSI/images/benign_10.png` = `320,570` B compressed, etc.).
  - **Practical Advantage for `scripts/download_data.py`:** Using Python stdlib `urllib.request` (`Range` header) + `struct`/`zlib`, `scripts/download_data.py` can fetch 8–10 individual `BUSI/images/*.png` files from `BUSI.zip` by transferring **< 3 MB total** in ~2 seconds (while optionally supporting `--full-busi` to download the entire `161.7 MB` `BUSI.zip` verified against MD5 `c6d336ffa4b0314b1488c7e4c686d7d8`).

### Optional Backup Zenodo Dataset (First-Party Author Deposit)
If a first-party author-deposited Zenodo breast ultrasound archive is ever needed alongside or instead of `BUSI`:
- **BUS-BRA (*A Breast Ultrasound Dataset for Assessing Computer-Aided Diagnosis Systems*):** Gómez-Flores, W., Gregorio-Calas, M. J., & Coelho de Albuquerque Pereira, W. (2023/2024, *Medical Physics*).
- **Zenodo Record & DOI:** https://zenodo.org/records/8231412 / https://doi.org/10.5281/zenodo.8231412
- **SPDX License:** `CC-BY-4.0`
- **Direct Unauthenticated URL:** https://zenodo.org/api/records/8231412/files/BUSBRA.zip/content (`133,923,417` bytes)

---

## Implementation Takeaways for `scripts/download_data.py` & `DATA_SOURCES.md`

1. **Zero Auth / Zero Dependencies Beyond Python Stdlib:** All three sources serve unauthenticated HTTPS (`github.com/.../raw/...`, `raw.githubusercontent.com/...`, `zenodo.org/api/records/.../content`) verifiable by SHA-256 / MD5 checksums.
2. **Fast Default Mode (< 10 MB total for ~25 samples):**
   - **6 DICOM files** (`US1_UNCR.dcm`, `US1_J2KR.dcm`, `OBXXXX1A.dcm`, `OBXXXX1A_2frame.dcm`, `OBXXXX1A_rle_2frame.dcm`, `gdcm-US-ALOKA-16.dcm`) from `pydicom/pydicom-data` (`MIT`).
   - **7 `.mp4` cine loops + 3 `.mov` cine loops + 3 `.jpg` stills** from the verified `CC-BY-4.0` subset of `jannisborn/covid19_ultrasound` (`CC-BY-4.0`).
   - **8 `.png` B-mode stills** (`BUSI/images/benign_1.png`, etc.) sliced via `HTTP 206` byte-range read from Zenodo `21128640` `BUSI.zip` (`CC-BY-4.0`).
3. **Strict License Isolation:** Hardcode the verified `CC-BY-4.0` filename/SHA allowlist in `scripts/download_data.py` rather than dynamically scraping `jannisborn/covid19_ultrasound` directories so `CC BY-NC` / `CC BY-NC-SA` files and Gare et al. (2022) `CC BY-NC 4.0` severity labels can never enter ScanLog.
