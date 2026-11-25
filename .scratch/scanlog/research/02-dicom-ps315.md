# Research 02 — DICOM PS3.15 Basic Application Level Confidentiality Profile & `pydicom` Scrubbing Reference

- **Ticket:** `.scratch/scanlog/issues/02-verify-dicom-ps315-phi-tags.md`
- **Parent Map:** `.scratch/scanlog/map.md`
- **Applies to:** `ADR-0003` (`scrub_dicom_tags` Celery task), `ADR-0004` (`quarantine/raw/` vs `clean/redacted/`), and Ultrasound Secondary Capture / Multi-frame Cine ingest.

---

## 1. Normative Primary Sources

1. **NEMA DICOM PS3.15 — Security and System Management Profiles, Annex E (Attribute Confidentiality Profiles):**
   - Annex E overview & Section E.1.1 (*De-identifier* conformance rules): https://dicom.nema.org/medical/dicom/current/output/chtml/part15/chapter_E.html and https://dicom.nema.org/medical/dicom/current/output/chtml/part15/sect_E.1.html
   - Table E.1-1a (*De-identification Action Codes*) & Table E.1-1 (*Application Level Confidentiality Profile Attributes*): https://dicom.nema.org/medical/dicom/current/output/chtml/part15/sect_E.1.html#table_E.1-1
2. **NEMA DICOM PS3.16 — Content Mapping Resource, CID 7050 (*De-identification Method*):**
   - Standardized coded values (`113100` Basic Application Confidentiality Profile, `113101` Clean Pixel Data Option, etc.): https://dicom.nema.org/medical/dicom/current/output/chtml/part16/sect_CID_7050.html
3. **NEMA DICOM PS3.3 — Information Object Definitions (Ultrasound & Secondary Capture IODs, General Image & Patient Modules):**
   - Ultrasound Image IOD (`1.2.840.10008.5.1.4.1.1.6.1`, Section A.6), Ultrasound Multi-frame Image IOD (`1.2.840.10008.5.1.4.1.1.3.1`, Section A.7), Secondary Capture Image IODs (`1.2.840.10008.5.1.4.1.1.7*`, Section A.8): https://dicom.nema.org/medical/dicom/current/output/chtml/part03/chapter_A.html
   - `(0028,0301) BurnedInAnnotation` in General Image / US Image Modules & `(0012,0062)`–`(0012,0064)` in Patient Module: https://dicom.nema.org/medical/dicom/current/output/chtml/part03/sect_C.7.html
4. **NEMA DICOM PS3.5 & PS3.10 — Data Structures/VR Limits & File Meta Information:**
   - VR definitions (`PN`, `DA`, `TM`, `DT`, `SH`, `LO` 64-char limit, `UI` 64-char limit, Table 6.2-1): https://dicom.nema.org/medical/dicom/current/output/chtml/part05/sect_6.2.html
   - File Meta Information (`(0002,0002) MediaStorageSOPClassUID`, `(0002,0003) MediaStorageSOPInstanceUID`, Section 7.1): https://dicom.nema.org/medical/dicom/current/output/chtml/part10/chapter_7.html
5. **`pydicom` Official Documentation (v2.4+ / v3.0+):**
   - Anonymize DICOM Data guide: https://pydicom.github.io/pydicom/stable/auto_examples/metadata_processing/plot_anonymize.html
   - `Dataset.remove_private_tags()`: https://pydicom.github.io/pydicom/stable/reference/generated/pydicom.dataset.Dataset.html#pydicom.dataset.Dataset.remove_private_tags
   - `Dataset.walk()`: https://pydicom.github.io/pydicom/stable/reference/generated/pydicom.dataset.Dataset.html#pydicom.dataset.Dataset.walk
   - `pydicom.uid.generate_uid()`: https://pydicom.github.io/pydicom/stable/reference/generated/pydicom.uid.generate_uid.html
   - `Dataset.save_as()` / `dcmwrite(..., enforce_file_format=True)`: https://pydicom.github.io/pydicom/stable/reference/generated/pydicom.filereader.dcmwrite.html

---

## 2. PS3.15 Table E.1-1a Action Codes & Ultrasound IOD Conformance

DICOM PS3.15 Table E.1-1a defines how a conforming **De-identifier** (Section E.1.1) resolves action codes without breaking Information Object Definition (IOD) Type 1 / Type 2 / Type 3 rules in Ultrasound (`US`) and Secondary Capture (`SC`) files [PS3.15 §E.1.1, Table E.1-1a]:

| Action Code | Normative Meaning (PS3.15 Table E.1-1a) | Concrete `scrub_dicom_tags` Resolution for US / Multi-frame US / SC |
| :--- | :--- | :--- |
| **`D`** | Replace with non-zero length dummy value consistent with VR. | Non-empty VR-valid placeholder (e.g., `"ANONYMOUS"` for `PN`/`LO`/`SH`, `"19000101"` for `DA` if Type 1). |
| **`Z`** | Replace with zero-length value (`""`) or dummy value consistent with VR. | Empty value `""` (valid for all Type 2 attributes). |
| **`X`** | Remove attribute completely (including nested items if `SQ`). | Delete element (`del ds[tag]`). |
| **`K`** | Keep unchanged (for sequences, clean contained items recursively). | Retain structural/pixel geometry tags (`Rows`, `Columns`, `NumberOfFrames`, `PhotometricInterpretation`, `UltrasoundRegionSequence` physics). |
| **`U`** | Replace with non-zero length internally consistent UID. | Regenerate via `pydicom.uid.generate_uid()` (never touch standard class/syntax UIDs `1.2.840.10008.*`). |
| **`Z/D`** | `Z` unless `D` is required for Type 1 IOD conformance. | Empty `""` where Type 2; non-empty dummy where Type 1. |
| **`X/Z`** | `X` unless `Z` is required for Type 2 IOD conformance. | Empty `""` if Type 2 in US/SC IOD; otherwise delete. |
| **`X/D`** | `X` unless `D` is required for Type 1 IOD conformance. | Delete if Type 3; non-empty dummy if Type 1. |
| **`X/Z/D`** | `X` unless `Z` (Type 2) or `D` (Type 1) is required for IOD conformance. | Delete Type 3 tags; set `""` for Type 2; set dummy for Type 1. |
| **`X/Z/U*`** | `X` unless `Z` or UID remapping (`U`) of contained references is required. | Delete optional reference sequences (e.g., `ReferencedImageSequence`, `SourceImageSequence`) in single-clip ScanLog workflow (`ADR-0008`). |

---

## 3. Required DICOM Tag Groups Under PS3.15 Basic Profile (Table E.1-1)

ScanLog invokes the **Basic Application Level Confidentiality Profile** (`113100`) **without** Retain Patient Characteristics, Retain Device Identity, Retain Institution Identity, or Retain Longitudinal Temporal Information options (`CONTEXT.md`, `ADR-0004`). Every tag below is governed by PS3.15 Table E.1-1 [PS3.15 Table E.1-1; PS3.3 §A.6, §A.7, §A.8]:

### 3.1 Patient Module & Demographic Identifiers (`0010,xxxx`)

| Tag | Keyword | VR | US/SC IOD Type | PS3.15 Basic Action | `scrub_dicom_tags` Action |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `(0010,0010)` | `PatientName` | `PN` | Type 2 | `Z` | Set `""` (or `"ANONYMOUS"`). |
| `(0010,0020)` | `PatientID` | `LO` | Type 2 | `Z` (or `D` in trials) | Set `""` (or synthetic clip-scoped `"ANON"`). |
| `(0010,0021)` | `IssuerOfPatientID` | `LO` | Type 3 | `X` | Delete. |
| `(0010,0030)` | `PatientBirthDate` | `DA` | Type 2 | `Z` | Set `""`. |
| `(0010,0032)` | `PatientBirthTime` | `TM` | Type 3 | `X` | Delete. |
| `(0010,0040)` | `PatientSex` | `CS` | Type 2 | `Z` | Set `""`. |
| `(0010,1000)` | `OtherPatientIDs` | `LO` | Type 3 | `X` | Delete. |
| `(0010,1001)` | `OtherPatientNames` | `PN` | Type 3 | `X` | Delete. |
| `(0010,1002)` | `OtherPatientIDsSequence` | `SQ` | Type 3 | `X` | Delete. |
| `(0010,1010)` | `PatientAge` | `AS` | Type 3 | `X` | Delete (contains exact age / >89 HIPAA identifier). |
| `(0010,1020)` | `PatientSize` | `DS` | Type 3 | `X` | Delete. |
| `(0010,1030)` | `PatientWeight` | `DS` | Type 3 | `X` | Delete. |
| `(0010,1040)` | `PatientAddress` | `LO` | Type 3 | `X` | Delete. |
| `(0010,2154)` | `PatientTelephoneNumbers` | `SH` | Type 3 | `X` | Delete. |
| `(0010,2160)` | `EthnicGroup` | `SH` | Type 3 | `X` | Delete. |
| `(0010,21B0)` | `AdditionalPatientHistory` | `LT` | Type 3 | `X` | Delete. |
| `(0010,4000)` | `PatientComments` | `LT` | Type 3 | `X` | Delete. |

### 3.2 Study, Series, Accession, Physician/Operator & Institution Tags (`0008,xxxx`, `0020,xxxx`, `0032,xxxx`, `0040,xxxx`)

| Tag | Keyword | VR | US/SC IOD Type | PS3.15 Basic Action | `scrub_dicom_tags` Action |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `(0008,0050)` | `AccessionNumber` | `SH` | Type 2 | `Z` | Set `""`. |
| `(0020,0010)` | `StudyID` | `SH` | Type 2 | `Z` | Set `""`. |
| `(0008,0080)` | `InstitutionName` | `LO` | Type 3 | `X/Z/D` | Delete. |
| `(0008,0081)` | `InstitutionAddress` | `ST` | Type 3 | `X` | Delete. |
| `(0008,0082)` | `InstitutionCodeSequence` | `SQ` | Type 3 | `X/Z/D` | Delete. |
| `(0008,1040)` | `InstitutionalDepartmentName` | `LO` | Type 3 | `X` | Delete. |
| `(0008,0090)` | `ReferringPhysicianName` | `PN` | Type 2 | `Z` | Set `""`. |
| `(0008,0092)` | `ReferringPhysicianAddress` | `ST` | Type 3 | `X` | Delete. |
| `(0008,0094)` | `ReferringPhysicianTelephoneNumbers` | `SH` | Type 3 | `X` | Delete. |
| `(0008,1048)` | `PhysiciansOfRecord` | `PN` | Type 3 | `X` | Delete. |
| `(0008,1050)` | `PerformingPhysicianName` | `PN` | Type 3 | `X` | Delete. |
| `(0008,1060)` | `NameOfPhysiciansReadingStudy` | `PN` | Type 3 | `X` | Delete. |
| `(0008,1070)` | `OperatorsName` | `PN` | Type 3 | `X` | Delete (note: Learner ownership lives in ScanLog Postgres `Clip.learner`, never in DICOM PHI). |
| `(0008,1030)` | `StudyDescription` | `LO` | Type 3 | `X` | Delete (free-text field prone to embedded patient names/MRNs). |
| `(0008,103E)` | `SeriesDescription` | `LO` | Type 3 | `X` | Delete. |
| `(0008,2111)` | `DerivationDescription` | `ST` | Type 3 | `X` | Delete. |
| `(0020,4000)` | `ImageComments` | `LT` | Type 3 | `X` | Delete. |
| `(0032,1032)` | `RequestingPhysician` | `PN` | Type 3 | `X` | Delete. |
| `(0032,1060)` | `RequestedProcedureDescription` | `LO` | Type 3 | `X/Z` | Delete. |
| `(0040,0254)` | `PerformedProcedureStepDescription` | `LO` | Type 3 | `X` | Delete. |
| `(0040,0275)` | `RequestAttributesSequence` | `SQ` | Type 3 | `X` | Delete (often nests `AccessionNumber`, `ScheduledProcedureStepDescription`, and operator names on POCUS carts). |

### 3.3 Dates & Times (`0008,0012`–`0008,0035`, `0040,0244`–`0040,0251`)

| Tag | Keyword | VR | US/SC IOD Type | PS3.15 Basic Action | `scrub_dicom_tags` Action |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `(0008,0020)` | `StudyDate` | `DA` | Type 2 | `Z` | Set `""`. |
| `(0008,0030)` | `StudyTime` | `TM` | Type 2 | `Z` | Set `""`. |
| `(0008,0021)` | `SeriesDate` | `DA` | Type 3 | `X/D` | Delete. |
| `(0008,0031)` | `SeriesTime` | `TM` | Type 3 | `X/D` | Delete. |
| `(0008,0022)` | `AcquisitionDate` | `DA` | Type 3 | `X/Z` | Delete. |
| `(0008,0032)` | `AcquisitionTime` | `TM` | Type 3 | `X/Z` | Delete. |
| `(0008,0023)` | `ContentDate` | `DA` | Type 2C | `Z/D` | Set `""` if present (Type 2C in US/SC Image Module when temporally related). |
| `(0008,0033)` | `ContentTime` | `TM` | Type 2C | `Z/D` | Set `""` if present. |
| `(0008,002A)` | `AcquisitionDateTime` | `DT` | Type 3 | `X/D` | Delete. |
| `(0008,0012)` | `InstanceCreationDate` | `DA` | Type 3 | `X/D` | Delete. |
| `(0008,0013)` | `InstanceCreationTime` | `TM` | Type 3 | `X/D` | Delete. |
| `(0040,0244)` | `PerformedProcedureStepStartDate` | `DA` | Type 3 | `X` | Delete. |
| `(0040,0245)` | `PerformedProcedureStepStartTime` | `TM` | Type 3 | `X` | Delete. |

### 3.4 General Equipment & Device Identifiers (`0008,1010`, `0018,xxxx`)

| Tag | Keyword | VR | US/SC IOD Type | PS3.15 Basic Action | `scrub_dicom_tags` Action |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `(0008,0070)` | `Manufacturer` | `LO` | Type 2 | *(Not PHI; Keep/`Z`)* | Keep if present, or `""` if absent (Type 2 in General Equipment Module). |
| `(0008,1010)` | `StationName` | `SH` | Type 3 | `X/Z/D` | Delete (often encodes hospital room/cart ID like `ED-US-BAY3`). |
| `(0018,1000)` | `DeviceSerialNumber` | `LO` | Type 3 | `X/Z/D` | Delete. |
| `(0018,1002)` | `DeviceUID` | `UI` | Type 3 | `U` (or `X`) | Delete. |
| `(0018,1030)` | `ProtocolName` | `LO` | Type 3 | `X/D` | Delete. |
| `(0040,0241)` | `PerformedStationAETitle` | `AE` | Type 3 | `X` | Delete. |
| `(0040,0242)` | `PerformedStationName` | `SH` | Type 3 | `X` | Delete. |

### 3.5 Unique Identifiers (`UI`) & File Meta Synchronization (`0002,xxxx`, `0008,xxxx`, `0020,xxxx`)

| Tag | Keyword | VR | US/SC IOD Type | PS3.15 Basic Action | `scrub_dicom_tags` Action |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `(0008,0016)` | `SOPClassUID` | `UI` | Type 1 | **`K` (MUST KEEP)** | **Never modify** — defines the DICOM IOD (`1.2.840.10008.5.1.4.1.1.3.1` Multi-frame US, `.6.1` US, `.7` SC). |
| `(0002,0002)` | `MediaStorageSOPClassUID` | `UI` | File Meta Type 1 | **`K` (MUST KEEP)** | Must equal `ds.SOPClassUID`. |
| `(0002,0010)` | `TransferSyntaxUID` | `UI` | File Meta Type 1 | **`K` (MUST KEEP)** | **Never modify** unless transcoding pixel compression; specifies byte/pixel encoding. |
| `(0008,0018)` | `SOPInstanceUID` | `UI` | Type 1 | `U` | Replace with fresh `generate_uid()`. |
| `(0002,0003)` | `MediaStorageSOPInstanceUID` | `UI` | File Meta Type 1 | `U` (Sync) | **Must be set equal to the new `ds.SOPInstanceUID`** [PS3.10 §7.1]. |
| `(0020,000D)` | `StudyInstanceUID` | `UI` | Type 1 | `U` | Replace with fresh `generate_uid()`. |
| `(0020,000E)` | `SeriesInstanceUID` | `UI` | Type 1 | `U` | Replace with fresh `generate_uid()`. |
| `(0020,0052)` | `FrameOfReferenceUID` | `UI` | Type 1C/3 | `U` | If present, replace with fresh `generate_uid()`. |
| `(0020,0200)` | `SynchronizationFrameOfReferenceUID` | `UI` | Type 1C/3 | `U` | If present, replace with fresh `generate_uid()`. |
| `(0008,1140)` / `(0008,2112)` | `ReferencedImageSequence` / `SourceImageSequence` | `SQ` | Type 3 | `X/Z/U*` | Delete (prevents leaking original `ReferencedSOPInstanceUID` `(0008,1155)`). |

### 3.6 Private Tags, Curves (`50xx,xxxx`), and Overlays (`60xx,xxxx`)

- **Odd-group Private Tags (`gggg` odd, e.g., `0009,xxxx`, `7FE1,xxxx`):** PS3.15 Section E.1.1 & Table E.1-1 mandate action **`X`** (remove all private attributes unless the *Retain Safe Private Option* is claimed, which ScanLog does not use). Ultrasound vendors frequently store raw patient demographics, sonographer login IDs, or proprietary exam XML inside odd groups.
- **Repeating Curve (`50xx,xxxx`) & Overlay (`60xx,xxxx`) Groups:** PS3.15 Table E.1-1 assigns **`X`** to Curve Data `(50xx,xxxx)`, Overlay Comments `(60xx,4000)`, and Overlay Data `(60xx,3000)` because legacy ultrasound carts sometimes store patient banners or calipers in 1-bit bitmap overlays (`6000,3000`) separate from `PixelData` `(7FE0,0010)`. Stripping `50xx` and `60xx` prevents hidden bitmap-plane PHI leaks.

---

## 4. Exact Lifecycle Handling of `(0028,0301)`, `(0012,0062)`, `(0012,0063)`, and `(0012,0064)`

Ultrasound clips almost universally embed patient names, MRNs, dates, and institution headers directly into `PixelData` `(7FE0,0010)` while leaving `(0028,0301) BurnedInAnnotation` absent or inaccurate [PS3.3 §C.7.6.1; PS3.15 §E.1.1].

Under **PS3.15 Section E.1.1 (*De-identifier*)** and ScanLog's dual-prefix architecture (`ADR-0004`), header scrubbing and pixel redaction happen at **two distinct trust boundaries**:

### Stage A — Ingest into `quarantine/raw/` (`scrub_dicom_tags` task, BEFORE human pixel confirmation)

Per `ADR-0004`, `quarantine/raw/` strips DICOM metadata tags immediately on ingest while retaining unredacted pixel frames so the assigned Reviewer/Program Director can adjust `RedactionBox` coordinates without destructive loss. Because burned-in pixel PHI has **not yet** been confirmed removed:

1. **`(0028,0301) BurnedInAnnotation` (`CS`):** Set explicitly to **`"YES"`**. Never trust an incoming `"NO"` or absent tag on unconfirmed ultrasound clips.
2. **`(0012,0062) PatientIdentityRemoved` (`CS`):** Set to **`"NO"`** (or omit). PS3.15 §E.1.1 forbids asserting `PatientIdentityRemoved = "YES"` while identifying burned-in pixel annotations remain in the dataset.
3. **`(0012,0063)` / `(0012,0064)`:** Omit in `quarantine/raw/` until pixel redaction is confirmed.

### Stage B — Post-Redaction + Human Confirmation (`redaction_status == "confirmed"`)

In ScanLog (`ADR-0004`), confirmed clips are served from `clean/redacted/` as browser-playable H.264 MP4s and `quarantine/raw/` is purged by Celery Beat. Whenever ScanLog writes or exports a **pixel-redacted, human-confirmed DICOM dataset** (or in unit tests verifying full PS3.15 + Clean Pixel Data conformance), PS3.15 §E.1.1 mandates setting all four audit/pixel-safety attributes [PS3.15 §E.1.1; PS3.16 CID 7050]:

1. **`(0028,0301) BurnedInAnnotation` (`CS`, VM 1):** Set to **`"NO"`** (certifying burned-in PHI has been masked out of `PixelData` and `60xx` overlays are stripped).
2. **`(0012,0062) PatientIdentityRemoved` (`CS`, VM 1):** Set to **`"YES"`**.
3. **`(0012,0063) DeidentificationMethod` (`LO`, VM 1-n, ≤ 64 chars per value):**
   - Note PS3.5 Table 6.2-1: `LO` strings are strictly capped at **64 characters per value** (`pydicom` emits validation warnings/errors if exceeded).
   - Set to e.g. `"DICOM PS3.15 Basic + Clean Pixel Data (OCR + Human QA)"` (54 chars) or multi-valued `["DICOM PS3.15 Basic Profile", "Clean Pixel Data (ScanLog Human QA)"]`.
4. **`(0012,0064) DeidentificationMethodCodeSequence` (`SQ`):** Populate with `Dataset` items using PS3.16 **CID 7050** (`CodingSchemeDesignator = "DCM"`):
   - `(113100, "DCM", "Basic Application Confidentiality Profile")`
   - `(113101, "DCM", "Clean Pixel Data Option")`

---

## 5. Safe `pydicom` Patterns & Subtle Pitfalls to Avoid

### 5.1 Critical Pitfalls in Naive `ds.walk(...)` VR Clearing

A naive `ds.walk()` that blanks **every** element with `VR in {"SH", "LO", "UI"}` corrupts valid DICOM datasets:

1. **Never remap well-known DICOM UIDs (`1.2.840.10008.*`):** `(0008,0016) SOPClassUID`, `(0002,0002) MediaStorageSOPClassUID`, `(0002,0010) TransferSyntaxUID`, and standard Color/Coding UIDs all have `VR == "UI"`. Overwriting `SOPClassUID` or `TransferSyntaxUID` makes `PixelData` unreadable. Guard `UI` remapping with `not str(elem.value).startswith("1.2.840.10008.")`.
2. **Never wipe Code Sequence Macro attributes (`0008,0100`–`0008,0104`):** Inside coded sequences (e.g., `AnatomicRegionSequence`, `ViewCodeSequence`, `DeidentificationMethodCodeSequence`), `(0008,0100) CodeValue` (`SH`), `(0008,0102) CodingSchemeDesignator` (`SH`), `(0008,0103) CodingSchemeVersion` (`SH`), and `(0008,0104) CodeMeaning` (`LO`) are **Type 1/1C** structural codes, not free-text PHI [PS3.3 Table 8.8-1]. Clearing them breaks sequence validity.
3. **Preserve mandatory Type 2 tags as `""` instead of `del`:** Deleting Type 2 attributes (`PatientName`, `PatientID`, `PatientBirthDate`, `PatientSex`, `StudyDate`, `StudyTime`, `AccessionNumber`, `StudyID`, `ReferringPhysicianName`, `Manufacturer`) violates US/SC IOD conformance; set them to `""` after (or protected from) deletion passes.
4. **Set `(0012,0062)`–`(0012,0064)` and `(0028,0301)` AFTER `ds.walk()`:** Because `DeidentificationMethod` `(0012,0063)` has `VR == "LO"`, setting it before a VR-clearing walk erases the audit string.
5. **Sync `ds.file_meta.MediaStorageSOPInstanceUID` and save with `enforce_file_format=True`:** In `pydicom >= 3.0`, `write_like_original` is deprecated/replaced by `enforce_file_format=True` on `ds.save_as()` / `dcmwrite()` [pydicom `dcmwrite` docs]. If `ds.file_meta.MediaStorageSOPInstanceUID != ds.SOPInstanceUID`, compliant DICOM writers/validators raise a mismatch error.

### 5.2 Reference Implementation Pattern for `scrub_dicom_tags` (`pydicom` 3.x)

```python
from pathlib import Path
import pydicom
from pydicom.dataset import Dataset
from pydicom.sequence import Sequence
from pydicom.tag import Tag
from pydicom.uid import generate_uid

DICOM_STANDARD_UID_ROOT = "1.2.840.10008."

# Code Sequence Macro tags (PS3.3 Table 8.8-1) + non-PHI equipment make that use SH/LO
PROTECTED_SH_LO_TAGS = {
    Tag(0x0008, 0x0070),  # Manufacturer (LO, Type 2)
    Tag(0x0008, 0x0100),  # CodeValue (SH, Type 1C in Code Sequence Macro)
    Tag(0x0008, 0x0102),  # CodingSchemeDesignator (SH, Type 1C)
    Tag(0x0008, 0x0103),  # CodingSchemeVersion (SH, Type 1C)
    Tag(0x0008, 0x0104),  # CodeMeaning (LO, Type 1)
}

# Mandatory Type 2 attributes in Ultrasound / Multi-frame US / Secondary Capture IODs -> empty ""
TYPE2_BLANK_KEYWORDS = (
    "PatientName",
    "PatientID",
    "PatientBirthDate",
    "PatientSex",
    "StudyDate",
    "StudyTime",
    "AccessionNumber",
    "ReferringPhysicianName",
    "StudyID",
)

# Explicit high-risk PHI & free-text Type 3 attributes to remove if present
EXPLICIT_REMOVE_KEYWORDS = (
    "OtherPatientIDs",
    "OtherPatientNames",
    "OtherPatientIDsSequence",
    "IssuerOfPatientID",
    "PatientBirthTime",
    "PatientAge",
    "PatientSize",
    "PatientWeight",
    "PatientAddress",
    "PatientTelephoneNumbers",
    "EthnicGroup",
    "AdditionalPatientHistory",
    "PatientComments",
    "InstitutionName",
    "InstitutionAddress",
    "InstitutionCodeSequence",
    "InstitutionalDepartmentName",
    "StationName",
    "DeviceSerialNumber",
    "DeviceUID",
    "ProtocolName",
    "StudyDescription",
    "SeriesDescription",
    "DerivationDescription",
    "ImageComments",
    "RequestAttributesSequence",
    "PerformedProcedureStepDescription",
    "PerformedStationAETitle",
    "PerformedStationName",
    "ReferencedImageSequence",
    "SourceImageSequence",
)


def _code_item(value: str, meaning: str, scheme: str = "DCM") -> Dataset:
    item = Dataset()
    item.CodeValue = value
    item.CodingSchemeDesignator = scheme
    item.CodeMeaning = meaning
    return item


def scrub_dicom_dataset(
    ds: pydicom.Dataset,
    *,
    pixel_redaction_confirmed: bool = False,
) -> pydicom.Dataset:
    """Scrub DICOM PHI per PS3.15 Annex E Basic Profile (+ Clean Pixel Data when confirmed)."""
    # 1. Strip all odd-group vendor private tags recursively (PS3.15 §E.1.1)
    ds.remove_private_tags()

    # 2. Consistent per-dataset UID remapping table (preserves internal consistency within ds)
    uid_map: dict[str, str] = {}

    def _remap_uid(raw_uid: str) -> str:
        if raw_uid.startswith(DICOM_STANDARD_UID_ROOT):
            return raw_uid
        if raw_uid not in uid_map:
            uid_map[raw_uid] = generate_uid()
        return uid_map[raw_uid]

    # 3. Recursive walk: drop 50xx/60xx curves & overlays, scrub VRs safely
    def _walk_scrub(block: Dataset, elem: pydicom.DataElement) -> None:
        group = elem.tag.group
        # Strip legacy Curve (50xx) and Overlay (60xx) planes/comments
        if (group & 0xFF00) in (0x5000, 0x6000):
            del block[elem.tag]
            return

        if elem.VR == "PN":
            elem.value = ""
        elif elem.VR in {"DA", "TM", "DT"}:
            elem.value = ""
        elif elem.VR in {"SH", "LO", "LT", "ST", "UT"} and elem.tag not in PROTECTED_SH_LO_TAGS:
            elem.value = ""
        elif elem.VR == "UI" and elem.value:
            if elem.VM > 1:
                elem.value = [_remap_uid(str(v)) for v in elem.value]
            else:
                elem.value = _remap_uid(str(elem.value))

    ds.walk(_walk_scrub)

    # 4. Delete explicit Type 3 PHI & reference sequences; restore Type 2 empty strings
    for kw in EXPLICIT_REMOVE_KEYWORDS:
        if kw in ds:
            delattr(ds, kw)

    for kw in TYPE2_BLANK_KEYWORDS:
        setattr(ds, kw, "")

    if "ContentDate" in ds:
        ds.ContentDate = ""
    if "ContentTime" in ds:
        ds.ContentTime = ""

    # Ensure core Type 1 Instance UIDs exist and are freshly remapped
    for uid_kw in ("StudyInstanceUID", "SeriesInstanceUID", "SOPInstanceUID"):
        current = str(getattr(ds, uid_kw, ""))
        setattr(ds, uid_kw, _remap_uid(current) if current else generate_uid())

    # 5. Synchronize File Meta Information (PS3.10 §7.1)
    if not hasattr(ds, "file_meta") or ds.file_meta is None:
        ds.file_meta = pydicom.dataset.FileMetaDataset()
    ds.file_meta.MediaStorageSOPInstanceUID = ds.SOPInstanceUID
    if "SOPClassUID" in ds:
        ds.file_meta.MediaStorageSOPClassUID = ds.SOPClassUID

    # 6. Set BurnedInAnnotation & De-identification audit tags per lifecycle stage
    if pixel_redaction_confirmed:
        ds.BurnedInAnnotation = "NO"
        ds.PatientIdentityRemoved = "YES"
        ds.DeidentificationMethod = "DICOM PS3.15 Basic + Clean Pixel Data (OCR + Human QA)"
        ds.DeidentificationMethodCodeSequence = Sequence(
            [
                _code_item("113100", "Basic Application Confidentiality Profile"),
                _code_item("113101", "Clean Pixel Data Option"),
            ]
        )
    else:
        # Quarantine stage: header tags are scrubbed, but pixel PHI awaits OCR + human sign-off
        ds.BurnedInAnnotation = "YES"
        ds.PatientIdentityRemoved = "NO"
        for audit_kw in ("DeidentificationMethod", "DeidentificationMethodCodeSequence"):
            if audit_kw in ds:
                delattr(ds, audit_kw)

    return ds


def save_scrubbed_dicom(ds: pydicom.Dataset, out_path: Path) -> None:
    """Write compliant Part 10 DICOM file (compatible across pydicom 2.4+ and 3.0+)."""
    try:
        ds.save_as(out_path, enforce_file_format=True)
    except TypeError:  # ponytail: pydicom <3.0 fallback before enforce_file_format landed
        ds.save_as(out_path, write_like_original=False)
```

---

## 6. Key Design Takeaways for ScanLog (`M2` / `M3`)

1. **Immediate Ingest Header Scrub (`quarantine/raw/`):** Running `scrub_dicom_dataset(ds, pixel_redaction_confirmed=False)` on upload guarantees zero DICOM header/private-tag/overlay PHI is ever persisted in MinIO `quarantine/raw/`, while honestly flagging `BurnedInAnnotation = "YES"` and `PatientIdentityRemoved = "NO"` until Reviewer/Director confirmation (`ADR-0004`).
2. **Strip `60xx` Bitmap Overlays Before Frame Extraction:** Ultrasound machines occasionally render patient headers in DICOM `OverlayData` `(6000,3000)` instead of `PixelData` `(7FE0,0010)`. Deleting `60xx` during `scrub_dicom_tags` eliminates overlay-plane PHI completely without touching diagnostic ultrasound pixels.
3. **Never Trust Incoming `BurnedInAnnotation`:** Always run keyframe Tesseract OCR (`ADR-0005`) + mandatory human confirmation (`ADR-0004`) regardless of whether the uploaded DICOM claims `BurnedInAnnotation == "NO"` or omits `(0028,0301)`.
4. **Assert Part 10 File Meta & UID Integrity in TDD (`pytest`):** Unit tests for `scrub_dicom_tags` should re-read the saved output with `pydicom.dcmread()` and assert:
   - Zero private tags remain (`not any(elem.tag.is_private for elem in out)` recursively),
   - `out.SOPInstanceUID != orig_sop_uid` and `out.file_meta.MediaStorageSOPInstanceUID == out.SOPInstanceUID`,
   - `out.SOPClassUID == orig_sop_class_uid` and `out.file_meta.TransferSyntaxUID == orig_ts_uid`,
   - Pixel array shape/dtype (`out.pixel_array.shape`) is preserved intact,
   - Stage A sets `BurnedInAnnotation == "YES"` & `PatientIdentityRemoved == "NO"`, while Stage B sets `BurnedInAnnotation == "NO"`, `PatientIdentityRemoved == "YES"`, `DeidentificationMethod` (≤64 chars), and `DeidentificationMethodCodeSequence` codes `113100` + `113101`.
