"""NEMA DICOM PS3.15 Annex E Basic Confidentiality Profile scrubber & frame extractor."""

from __future__ import annotations

import io

import numpy as np
import pydicom
from pydicom.dataelem import DataElement
from pydicom.dataset import Dataset
from pydicom.sequence import Sequence
from pydicom.tag import BaseTag, Tag
from pydicom.uid import generate_uid

# Type 2 mandatory attributes that MUST be blanked ("Z"), not deleted, to keep DICOM valid.
_TYPE_2_BLANK_TAGS: set[tuple[int, int]] = {
    (0x0010, 0x0010),  # PatientName
    (0x0010, 0x0020),  # PatientID
    (0x0010, 0x0030),  # PatientBirthDate
    (0x0010, 0x0040),  # PatientSex
    (0x0008, 0x0020),  # StudyDate
    (0x0008, 0x0030),  # StudyTime
    (0x0008, 0x0050),  # AccessionNumber
    (0x0008, 0x0090),  # ReferringPhysicianName
    (0x0020, 0x0010),  # StudyID
    (0x0008, 0x0023),  # ContentDate
    (0x0008, 0x0033),  # ContentTime
}

# Type 3 / Institution / Operator / Equipment PHI tags deleted outright ("X").
_DELETE_TAGS: set[tuple[int, int]] = {
    (0x0008, 0x0080),  # InstitutionName
    (0x0008, 0x0081),  # InstitutionAddress
    (0x0008, 0x1010),  # StationName
    (0x0008, 0x1030),  # StudyDescription
    (0x0008, 0x103E),  # SeriesDescription
    (0x0008, 0x1040),  # InstitutionalDepartmentName
    (0x0008, 0x1048),  # PhysiciansOfRecord
    (0x0008, 0x1050),  # PerformingPhysicianName
    (0x0008, 0x1070),  # OperatorsName
    (0x0008, 0x1140),  # ReferencedImageSequence
    (0x0008, 0x2112),  # SourceImageSequence
    (0x0010, 0x0032),  # PatientBirthTime
    (0x0010, 0x1000),  # OtherPatientIDs
    (0x0010, 0x1001),  # OtherPatientNames
    (0x0010, 0x1010),  # PatientAge
    (0x0010, 0x1040),  # PatientAddress
    (0x0010, 0x2154),  # PatientTelephoneNumbers
    (0x0010, 0x4000),  # PatientComments
    (0x0018, 0x1000),  # DeviceSerialNumber
    (0x0018, 0x1002),  # DeviceUID
    (0x0018, 0x1030),  # ProtocolName
    (0x0040, 0x0275),  # RequestAttributesSequence
}

# Preserve non-PHI technical & code-sequence tags during VR-based sweep.
_PRESERVE_TAGS: set[tuple[int, int]] = {
    (0x0008, 0x0060),  # Modality
    (0x0008, 0x0070),  # Manufacturer
    (0x0008, 0x0100),  # CodeValue
    (0x0008, 0x0102),  # CodingSchemeDesignator
    (0x0008, 0x0103),  # CodingSchemeVersion
    (0x0008, 0x0104),  # CodeMeaning
    (0x0028, 0x0004),  # PhotometricInterpretation
}


def scrub_dicom_bytes(raw_bytes: bytes) -> bytes:
    """Strip PHI metadata, private tags, and 50xx/60xx overlays per DICOM PS3.15 Annex E."""
    ds = pydicom.dcmread(io.BytesIO(raw_bytes))
    uid_map: dict[str, str] = {}

    ds.remove_private_tags()

    def _remap_uid(val: str) -> str:
        # Never alter standard DICOM UIDs (SOPClassUID, TransferSyntaxUID, etc.)
        if val.startswith("1.2.840.10008."):
            return val
        if val not in uid_map:
            uid_map[val] = str(generate_uid())
        return uid_map[val]

    def _scrub_dataset(target: Dataset) -> None:
        to_delete: list[BaseTag] = []
        for elem in list(target.iterall() if False else target):
            key = (elem.tag.group, elem.tag.element)
            # Strip legacy 50xx Curve and 60xx Overlay planes (can hide bitmap PHI banners!)
            if (0x5000 <= elem.tag.group <= 0x50FF) or (0x6000 <= elem.tag.group <= 0x60FF):
                to_delete.append(elem.tag)
                continue
            if key in _DELETE_TAGS:
                to_delete.append(elem.tag)
                continue
            if key in _TYPE_2_BLANK_TAGS:
                elem.value = ""
                continue
            if key in _PRESERVE_TAGS:
                continue
            if elem.VR == "SQ":
                for item in elem.value:
                    _scrub_dataset(item)
            elif elem.VR == "UI" and elem.value:
                if elem.VM > 1:
                    elem.value = [_remap_uid(str(v)) for v in elem.value]
                else:
                    elem.value = _remap_uid(str(elem.value))
            elif elem.VR in {"PN", "DA", "TM", "DT"}:
                elem.value = ""

        for t in to_delete:
            if t in target:
                del target[t]

    _scrub_dataset(ds)

    # Ensure mandatory Type 2 tags exist as empty if needed & sync File Meta UID
    if hasattr(ds, "file_meta") and "SOPInstanceUID" in ds:
        ds.file_meta.MediaStorageSOPInstanceUID = ds.SOPInstanceUID

    # Stage 1 quarantine markers (PS3.15 §E.1.1: pixel PHI not yet confirmed clean)
    ds.BurnedInAnnotation = "YES"
    ds.PatientIdentityRemoved = "NO"

    out = io.BytesIO()
    ds.save_as(out, enforce_file_format=True)
    return out.getvalue()


def mark_dicom_pixel_clean(dicom_bytes: bytes) -> bytes:
    """Update DICOM PS3.15 attributes after pixel redaction + human confirmation (Stage 2)."""
    ds = pydicom.dcmread(io.BytesIO(dicom_bytes))
    ds.BurnedInAnnotation = "NO"
    ds.PatientIdentityRemoved = "YES"
    ds.DeidentificationMethod = "ScanLog PS3.15 Basic Profile + OCR + Human Review"

    def _cid7050_item(code: str, meaning: str) -> Dataset:
        item = Dataset()
        item.CodeValue = code
        item.CodingSchemeDesignator = "DCM"
        item.CodeMeaning = meaning
        return item

    ds[Tag(0x0012, 0x0064)] = DataElement(
        Tag(0x0012, 0x0064),
        "SQ",
        Sequence(
            [
                _cid7050_item("113100", "Basic Application Confidentiality Profile"),
                _cid7050_item("113101", "Clean Pixel Data Option"),
            ]
        ),
    )

    out = io.BytesIO()
    ds.save_as(out, enforce_file_format=True)
    return out.getvalue()


def extract_dicom_frames(dicom_bytes: bytes) -> list[np.ndarray]:
    """Extract normalized 8-bit RGB `(H, W, 3)` frames from single- or multi-frame DICOM."""
    ds = pydicom.dcmread(io.BytesIO(dicom_bytes))
    arr = ds.pixel_array

    # Convert YBR / palette if needed via pydicom.pixels (pydicom 3.x+)
    from pydicom.pixels import convert_color_space

    photometric = str(getattr(ds, "PhotometricInterpretation", "MONOCHROME2"))
    if "YBR" in photometric:
        arr = convert_color_space(arr, photometric, "RGB")

    # Normalize bit depth to uint8 [0..255]
    if arr.dtype != np.uint8:
        arr_f = arr.astype(np.float32)
        lo, hi = float(arr_f.min()), float(arr_f.max())
        if hi > lo:
            arr = ((arr_f - lo) / (hi - lo) * 255.0).astype(np.uint8)
        else:
            arr = np.zeros_like(arr, dtype=np.uint8)
        if photometric == "MONOCHROME1":
            arr = 255 - arr

    # Shapes: (H, W), (H, W, 3), (N, H, W), or (N, H, W, 3)
    if arr.ndim == 2:
        return [np.stack([arr, arr, arr], axis=-1)]
    if arr.ndim == 3:
        if arr.shape[-1] in (3, 4):
            return [arr[..., :3]]
        return [np.stack([frame, frame, frame], axis=-1) for frame in arr]
    if arr.ndim == 4:
        return [frame[..., :3] for frame in arr]
    raise ValueError(f"Unsupported DICOM pixel_array shape: {arr.shape}")
