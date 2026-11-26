# Lesson 05: Static-Overlay OCR Redaction & Reproducible Evaluation (`eval/`)

## 1. Concepts (Bridged from MediaPipe, CV & ML Evaluation)

1. **Temporal Median Projection (`np.median`) = Speckle Filter + Speed Multiplier (`ADR-0005`)**
   - Running OCR frame-by-frame on a 45-frame ultrasound cine loop costs ~20 seconds of CPU time—and moving acoustic speckle inside the B-mode cone creates noisy edge gradients.
   - Because ultrasound machine banners (`PT: ...`, `MRN ...`, probe markers) stay fixed in pixel space across a cine loop, taking `median_frame = np.median(stack, axis=0)` (`backend/scans/ocr.py:162-163`) across 5 evenly sampled keyframes averages out moving B-mode speckle while keeping stationary glyph edges razor-sharp, achieving a **46.0x OCR speedup** (`436 ms` vs `~20,000 ms`). A conditional delta check (`int(diff.max()) > 40`, `lines 169-172`) catches dynamic overlays like ticking frame clocks on frame 0.
2. **Recall-Biased Operating Point + Human Quarantine (`ADR-0004`)**
   - In clinical privacy de-identification, a **false negative** (leaking an MRN) is far costlier than a **false positive** (one extra black box that a Reviewer can delete with one click in `<canvas>`).
   - Therefore, `_extract_raw_word_boxes` runs a primary inverted `autocontrast` pass (`ocr.py:25-26`) plus a `high_gain` percentile-stretched pass (`ocr.py:18-23`) for dim gain headers (`145–174` luminance), yielding **100.0% recall (`90/90`)** and **86.4% precision (`89/103`, `92.7% F1`)** in `eval/results.md`.
3. **Why Area-Coverage Recall Beats Standard IoU=0.5 for Redaction**
   - In object detection (COCO), IoU $\ge 0.5$ counts a box that leaves 30% of a patient's surname uncovered as a "true positive"!
   - For PHI redaction, what matters is whether the black box **covers the characters**: `box_coverage_ratio` (`ocr.py:177-199`) evaluates a $40 \times 40$ grid inside each ground-truth text bbox and requires $\ge 80\%$ area coverage (while `_merge_boxes` adds `0.8%` horizontal / `0.6%` vertical padding around glyphs).

---

## 2. Code Tour (`file:line`)

1. `backend/scans/ocr.py:13-29` — `_preprocess_for_ocr()` converts RGB ultrasound frames to grayscale, applies `autocontrast` + inversion (turning white-on-black ultrasound text into black-on-white glyphs Tesseract's LSTM expects) or `high_gain` percentile thresholding, and upscales `2x` bicubic.
2. `backend/scans/ocr.py:32-83` — `_extract_raw_word_boxes()` invokes `pytesseract.image_to_data(..., config="--oem 3 --psm 11")` (sparse text page-segmentation mode) and filters short low-confidence speckle tokens (`lines 59-70`).
3. `backend/scans/ocr.py:86-154` — `_merge_boxes()` pads words and merges boxes sharing $\ge 35\%$ vertical overlap within `2.8x` line height horizontally so `"MRN 4829104  DOB 1985-04-12"` becomes one clean rectangle instead of fragmented word boxes.
4. `eval/run_eval.py:45-70` — `_load_public_bmode_patches()` loads real ultrasound imagery fetched by `scripts/download_data.py` (`pydicom-data` MIT + `covid19_ultrasound` `CC-BY-4.0`).
5. `eval/run_eval.py:132-213` — Deterministic `SEED = 20261125` benchmark loop synthesizing 30 45-frame H.264 clips, timing `extract_sampled_frames` + `detect_burned_in_text_boxes` + `burn_redaction_boxes_mp4`, and writing `eval/results.md`.
6. `eval/results.md:1-44` — Your measured, reproducible benchmark numbers (`100.0%` recall, `86.4%` precision, `92.7%` F1, `581 ms` mean clip pipeline latency, `46.0x` OCR speedup).

---

## 3. Trace a Detection: Uploaded Burned-in MP4 → Blacked-Out Output

Follow `backend/tests/test_ocr_and_eval.py:72-112`:

1. Test renders a 6-frame `640×480` MP4 containing `"PATIENT: MARCUS VANCE  MRN: 7731902"` at `(24, 18)` over moving ultrasound speckle and uploads it via `POST /api/clips/`.
2. `detect_burned_in_text` (`scans/tasks.py:106`) extracts sampled frames and calls `detect_burned_in_text_boxes(sampled_frames)` (`scans/ocr.py:157`).
3. Tesseract `--psm 11` detects `"PATIENT:"`, `"MARCUS"`, `"VANCE"`, `"MRN:"`, and `"7731902"`; `_merge_boxes()` fuses them into a padded normalized `RedactionBox` without saving any text string to Postgres.
4. `apply_redaction` (`scans/tasks.py:151`) invokes `burn_redaction_boxes_mp4()`, running `ffmpeg -vf drawbox=...` across all frames.
5. Decoding frame 0 of `clean/redacted/<id>.mp4` confirms mean pixel intensity inside the ground-truth text bbox dropped from `~240` to `< 15` (`tests/test_ocr_and_eval.py:106-112`).

---

## 4. Why It's Built This Way

- **Tesseract 5 LSTM (`--psm 11`) over 1.5 GB PyTorch OCR containers (`ponytail`)**: Ultrasound overlays use clean sans-serif/monospace machine fonts at $0^\circ$ rotation. Tesseract 5 with `2x` bicubic upscaling + polarity inversion achieves `100.0%` recall on synthetic machine overlays in `<450 ms` on CPU with a 30 MB apt package instead of gigabytes of CUDA/PyTorch wheels.

---

## 5. Try It (Hands-On Exercises)

### Exercise 1: Trade recall vs precision by disabling `high_gain`
In `backend/scans/ocr.py:166`, comment out `raw_boxes.extend(_extract_raw_word_boxes(median_frame, high_gain=True))` and run `make eval`. How do precision, low-contrast recall, and mean clip latency change?

<details>
<summary>Solution</summary>

Without the second `high_gain` pass, OCR latency drops roughly in half (~220 ms) and precision climbs above 92%, while low-contrast (`145–174`) recall may dip on the faintest headers—demonstrating the classic precision/recall/latency Pareto frontier! Revert afterwards so `eval/results.md` stays synced.
</details>

### Exercise 2: Why invert grayscale before feeding Tesseract?
Temporarily remove `ImageOps.invert(...)` in `backend/scans/ocr.py:27` and run `cd backend && uv run pytest tests/test_ocr_and_eval.py`.

<details>
<summary>Solution</summary>

Tesseract's LSTM models are predominantly trained on dark ink over light paper; white glyphs on near-black ultrasound backgrounds degrade confidence or miss thin strokes unless inverted to dark-on-white first.
</details>

---

## 6. Quiz (5 Interview-Style Questions)

1. **How did you achieve a ~46x OCR speedup on ultrasound video clips without missing burned-in patient headers?**
<details>
<summary>Answer</summary>

Ultrasound machine patient headers sit at fixed pixel coordinates across the cine loop. Instead of running OCR on all 45–150 frames, we sample 5 keyframes, compute their pixel-wise temporal median (`np.median`, which also suppresses moving acoustic speckle), run OCR once on that composite (plus frame 0 only if dynamic pixel deltas exceed threshold), and burn the merged bounding boxes across all frames in C via `ffmpeg drawbox` (`ADR-0005`).
</details>

2. **Why is your redactor tuned for 100.0% recall and 86.4% precision rather than optimizing purely for precision?**
<details>
<summary>Answer</summary>

Asymmetric error cost: missing one MRN leaks PHI, whereas 0.4 extra precautionary boxes per clip take a Reviewer 1 second to delete in the quarantine canvas editor before confirming (`ADR-0004`).
</details>

3. **Why is standard IoU $\ge 0.5$ a flawed metric for evaluating text redaction boxes?**
<details>
<summary>Answer</summary>

IoU penalizes over-padded boxes (which are *desirable* in redaction!) and rewards boxes that leave 30–40% of a patient's name exposed. Measuring **ground-truth pixel area coverage** ($\ge 80\%$ of tight glyph bounds covered) plus **box intersection precision** directly measures privacy protection vs unnecessary occlusion.
</details>

4. **Why does `_merge_boxes` pad and horizontally merge nearby word detections on the same baseline?**
<details>
<summary>Answer</summary>

Tesseract's word boxes hug character ink tightly and split `"DOE, JANE"` into separate words—leaving 1–2 pixel ascender/descender fringes or inter-word gaps visible after `yuv420p` H.264 chroma subsampling unless padded and merged into a continuous banner box.
</details>

5. **Even with 100.0% recall on the synthetic benchmark, why does ScanLog still quarantine every clip until human confirmation?**
<details>
<summary>Answer</summary>

Synthetic benchmarks cannot cover every real-world edge case (motion-blurred handheld annotations, curved sector text, extreme low gain, or reflections). Human-in-the-loop confirmation (`ADR-0004`) ensures automated OCR acts as a fast assistant rather than an unverified single point of failure.
</details>
