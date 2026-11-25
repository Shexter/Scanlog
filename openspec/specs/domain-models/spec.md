# domain-models Specification

## Purpose
Define ScanLog's relational domain schema, quarantine and credentialing invariants, rubric evaluation semantics, and append-only audit log immutability across the five Django apps.

## Requirements

### Requirement: Custom User and Cohort associations
The system SHALL represent users with UUID primary keys and canonical roles (`learner`, `reviewer`, `program_director`) synchronized with corresponding Django `Group` memberships, and SHALL group learners and reviewers into `Cohort` records overseen by a program director.

#### Scenario: Assigning user role synchronizes Django Group
- **WHEN** a `User` is saved with role `reviewer`
- **THEN** the user MUST carry `role == "reviewer"` and belong to the `reviewer` Django `Group`

### Requirement: Quarantine-by-default Clip lifecycle and PHI-free RedactionBox storage
Every newly created `Clip` MUST initialize in `redaction_status == "quarantined"` and `pipeline_status == "queued"`, and associated `RedactionBox` records MUST store normalized `[0.0, 1.0]` bounding coordinates without persisting raw OCR-detected patient text strings in the database.

#### Scenario: New clip starts quarantined
- **WHEN** a Learner creates a `Clip`
- **THEN** `clip.is_quarantined` MUST be `True` and `clip.counts_toward_credentialing` MUST be `False`

#### Scenario: Out-of-bounds redaction box coordinates are rejected
- **WHEN** a `RedactionBox` is validated with negative coordinates or coordinates exceeding `1.0`
- **THEN** model validation MUST raise a `ValidationError`

### Requirement: Rubric evaluation and Credentialing eligibility
A `Review` MUST compute its `average_score` and `is_passing` verdict against its `Clip`'s `ScanType` `Rubric`, and a `Clip` SHALL count toward a Learner's `CredentialingThreshold` if and only if `redaction_status == "confirmed"` AND its `Review` has `is_passing == True`.

#### Scenario: Quarantined clip with passing review does not count toward credentialing
- **WHEN** a `Clip` has a passing `Review` (`is_passing == True`) while `redaction_status == "quarantined"`
- **THEN** `clip.counts_toward_credentialing` MUST evaluate to `False`

#### Scenario: Confirmed clip with passing review counts toward credentialing
- **WHEN** a `Clip` has `redaction_status == "confirmed"` and a `Review` meeting `rubric.min_passing_score`
- **THEN** `clip.counts_toward_credentialing` MUST evaluate to `True`

### Requirement: Threaded timestamp-pinned Feedback Notes
The system SHALL support `FeedbackNote` comments anchored to a non-negative `timestamp_ms` on a `Clip`, with optional `parent` self-referential replies on the same `Clip`.

#### Scenario: Reply note inherits clip discussion context
- **WHEN** a user creates a reply `FeedbackNote` referencing a `parent` note on the same `Clip`
- **THEN** `parent.replies` MUST include the reply ordered chronologically

### Requirement: Append-only immutable Audit Events
`AuditEvent` records MUST be append-only: attempting to modify or delete an already persisted `AuditEvent` via the ORM or Django Admin MUST be rejected.

#### Scenario: Mutating or deleting an existing AuditEvent fails
- **WHEN** code calls `.save()` to update an existing `AuditEvent` or calls `.delete()` on an `AuditEvent`
- **THEN** the model MUST raise a `ValidationError` and preserve the original row unchanged
