# ScanLog Domain Context

ScanLog is a training logbook, pixel de-identification workflow, and quality-assurance review system for clinicians learning point-of-care ultrasound (POCUS).

## Roles & People

**Learner**:
A clinician-in-training who records ultrasound clips, submits them for quality review, and tracks progress toward credentialing thresholds.
_Avoid_: Student, trainee, resident, uploader

**Reviewer**:
An experienced clinician assigned to a cohort who verifies clip de-identification, scores clips against a rubric, and leaves timestamped feedback.
_Avoid_: Grader, supervisor, attending, moderator

**Program Director**:
The training leader who manages cohorts and users, defines scan types, rubrics, and credentialing thresholds, assigns reviewers, and inspects the audit log.
_Avoid_: Admin, superuser, manager, coordinator

**Cohort**:
A named training group (for example, "EM PGY-1 2026–2027") that binds a set of Learners to their assigned Reviewers under a Program Director.
_Avoid_: Class, team, workspace, organization

## Ultrasound & De-identification

**Clip**:
A single uploaded ultrasound cine loop or still image (MP4 or DICOM) tagged with one Scan Type, representing one logged scan entry in ScanLog.
_Avoid_: Study, exam, video, file, scan-session

**Scan Type**:
A clinical POCUS application category (such as FAST, Lung, Cardiac, or Ocular) carrying its own Rubric and Credentialing Threshold.
_Avoid_: Modality, category, exam-type, template

**Burned-in PHI**:
Patient-identifying text (name, MRN, date of birth, institution header) rendered directly into image pixels rather than stored solely in DICOM metadata tags.
_Avoid_: Watermark, caption, metadata-leak

**Quarantine**:
The locked lifecycle state of every newly uploaded Clip prior to human redaction confirmation, during which no learner-facing playback URL may be issued and raw pixel access is restricted to the de-identification pipeline and assigned Reviewer or Program Director.
_Avoid_: Draft, staging, hidden, pending-upload

**Redaction Box**:
A normalized rectangular region applied across clip frames to black out Burned-in PHI, originating either from automated OCR detection or manual Reviewer adjustment.
_Avoid_: Mask, blur-zone, annotation

## Quality Review & Credentialing

**Rubric**:
The ordered set of scored criteria (1–5 per criterion) and minimum passing rule configured for a Scan Type to judge whether a Clip is clinically adequate.
_Avoid_: Scorecard, form, checklist, questionnaire

**Review**:
A Reviewer's completed evaluation of an assigned Clip against its Scan Type's Rubric, yielding criterion scores, an adequacy verdict, and optional Feedback Notes.
_Avoid_: Assessment, grade, report

**Feedback Note**:
A threaded comment anchored to a specific millisecond timestamp on a Clip's timeline during QA discussion.
_Avoid_: Marker, chat-message, subtitle

**Credentialing Threshold**:
The configurable target count of redaction-confirmed, rubric-passing Clips a Learner must accumulate in a given Scan Type (stored and displayed as illustrative program examples, never official medical board rules).
_Avoid_: Quota, certification-rule, graduation-requirement

**Audit Event**:
An immutable, append-only record capturing who viewed, uploaded, redacted, scored, reassigned, or exported a resource and when.
_Avoid_: Activity-feed, changelog, history-row
