# Verify DICOM PS3.15 Basic Confidentiality Profile tags and ultrasound pixel-burn metadata

Type: research
Label: wayfinder:research
Status: resolved
Parent: ../map.md
Blocked by: none

## Question

Which exact DICOM tags must `scrub_dicom_tags` strip or replace under NEMA DICOM PS3.15 Basic Application Level Confidentiality Profile for ultrasound secondary capture / multi-frame cine files (`pydicom`), including `BurnedInAnnotation` `(0028,0301)` and UID regeneration rules?

## Resolution

25 November 2026: Compiled full NEMA DICOM PS3.15 Annex E Table E.1-1 specification in [`../research/02-dicom-ps315.md`](../research/02-dicom-ps315.md):
- **Type 2 (`Z` blanked to `""`):** `PatientName (0010,0010)`, `PatientID (0010,0020)`, `PatientBirthDate (0010,0030)`, `PatientSex (0010,0040)`, `StudyDate (0008,0020)`, `StudyTime (0008,0030)`, `AccessionNumber (0008,0050)`, `ReferringPhysicianName (0008,0090)`, `StudyID (0020,0010)`.
- **Type 3 & Private/Overlay (`X` deleted):** Institution, station, operator, performing physician, device serial/UID, study/series descriptions, private tags (`ds.remove_private_tags()`), and `50xx`/`60xx` curve/overlay bitmap planes (`(6000,3000)`).
- **UIDs (`U`):** Regenerate `StudyInstanceUID`, `SeriesInstanceUID`, `SOPInstanceUID`, `FrameOfReferenceUID` via `pydicom.uid.generate_uid()` and sync `ds.file_meta.MediaStorageSOPInstanceUID`, preserving standard `1.2.840.10008.*` UIDs (`SOPClassUID`, `TransferSyntaxUID`).
- **Two-stage `(0028,0301)` & `(0012,0062)`:** Set `BurnedInAnnotation="YES"` + `PatientIdentityRemoved="NO"` while in `quarantine/raw/`; flip to `BurnedInAnnotation="NO"` + `PatientIdentityRemoved="YES"` + CID 7050 (`113100`, `113101`) only upon human redaction confirmation (`ADR-0004`).
