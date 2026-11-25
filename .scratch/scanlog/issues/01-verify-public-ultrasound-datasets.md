# Verify permissively licensed public ultrasound datasets for evaluation and demos

Type: research
Label: wayfinder:research
Status: resolved
Parent: ../map.md
Blocked by: none

## Question

Which publicly accessible point-of-care or clinical ultrasound image/video datasets have verified permissive open licenses (e.g. CC0, CC-BY 4.0, MIT, Apache-2.0) and stable, unauthenticated download URLs suitable for `scripts/download_data.py` and `DATA_SOURCES.md` without registration walls or redistribution restrictions?

## Resolution

25 November 2026: Verified three primary-source open datasets (detailed notes in [`../research/01-datasets.md`](../research/01-datasets.md) and codified in [`../../../DATA_SOURCES.md`](../../../DATA_SOURCES.md)):
1. **`pydicom-data` (`MIT`):** Unauthenticated pinned GitHub Raw URLs + SHA-256 hashes for single-frame and multi-frame Ultrasound DICOMs (`US1_UNCR.dcm`, `US1_J2KR.dcm`, `OBXXXX1A.dcm`, `OBXXXX1A_2frame.dcm`, `OBXXXX1A_rle_2frame.dcm`, `gdcm-US-ALOKA-16.dcm`).
2. **`jannisborn/covid19_ultrasound` (`CC-BY-4.0` strict 50-file subset):** Upstream CSV mixes `CC BY-NC` and `CC BY 4.0`; `scripts/download_data.py` must enforce a strict `CC BY 4.0` allowlist (including 7 `.mp4` lung POCUS cine loops `163–660 KB` under lowercase `data/pocus_videos/{convex,linear}/`) and exclude `NC`/`SA` rows.
3. **`BUSI` (`CC-BY-4.0`, Zenodo `10.5281/zenodo.21128640`):** Supports HTTP `206 Partial Content` range-slicing of individual `.png` ultrasound frames in `< 3 MB`.
