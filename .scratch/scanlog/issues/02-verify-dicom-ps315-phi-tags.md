# Verify DICOM PS3.15 Basic Confidentiality Profile tags and ultrasound pixel-burn metadata

Type: research
Label: wayfinder:research
Status: claimed
Parent: ../map.md
Blocked by: none

## Question

Which exact DICOM tags must `scrub_dicom_tags` strip or replace under NEMA DICOM PS3.15 Basic Application Level Confidentiality Profile for ultrasound secondary capture / multi-frame cine files (`pydicom`), including `BurnedInAnnotation` `(0028,0301)` and UID regeneration rules?
