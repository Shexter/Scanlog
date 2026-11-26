# clip-viewer-canvas Specification

## Purpose
Provide a custom Vue 3 ultrasound cine loop viewer combining frame-accurate scrubbing, play/pause controls, an interactive `<canvas>` redaction box editor (draw, move, delete), and clickable timestamped feedback markers.

## Requirements

### Requirement: Frame scrubber, play/pause, and timestamped markers
`ClipViewer` SHALL render playback controls (play/pause, previous/next frame step, timeline range input) and clickable timeline markers that jump playback to `marker.timestamp_ms` and emit `selectMarker` and `timeChange`.

#### Scenario: Clicking a timestamped feedback marker seeks to that millisecond
- **WHEN** a user clicks a timeline marker anchored at `1500` ms on a `3000` ms clip
- **THEN** `ClipViewer` MUST update the current playback position to `1500` ms and emit `selectMarker` and `timeChange` with `1500`

### Requirement: Interactive canvas redaction box draw, move, and delete
When `editable` is `true`, `ClipViewer` SHALL allow Reviewers to draw new normalized `[0, 1]` `manual` redaction boxes by dragging on empty canvas space, move an existing box by dragging inside it, and delete a selected box, emitting `update:boxes` with clamped `[0, 1]` coordinates; when `editable` is `false`, pointer mutations MUST be disabled.

#### Scenario: Drawing, moving, and deleting redaction boxes on canvas
- **WHEN** a Reviewer drags from `(20%, 10%)` to `(60%, 25%)` on an editable `ClipViewer` canvas, then drags the box by `(+10%, +5%)`, and then clicks Delete Selected Box
- **THEN** `ClipViewer` MUST emit `update:boxes` with `{x: 0.2, y: 0.1, width: 0.4, height: 0.15, source: "manual"}`, then `{x: 0.3, y: 0.15, width: 0.4, height: 0.15, source: "manual"}`, and finally `[]`
