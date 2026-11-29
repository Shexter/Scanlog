# ScanLog — Non-Technical Storytelling & Presenter Script

> [!TIP]
> **How to hook someone who doesn't care about software or ultrasound:** Never open with *"I built an app called ScanLog"* or list tech tools. Open with **a 2 a.m. emergency-room decision**, drop the **"burned-in movie subtitle" catch-22**, and show how automating half a second of tedious video scrubbing fixes a real safety gap.

---

## 1. The 45-Second "Dinner Table / Coffee Chat" Hook
*Use this when someone asks "What have you been working on?"—no slides needed.*

> "Picture a junior ER doctor at 2 a.m. holding a handheld ultrasound wand to someone's chest to figure out in thirty seconds whether their lung just collapsed.
>
> Before a hospital lets a trainee make that call alone, a senior doctor is supposed to watch dozens of their recorded ultrasound clips and grade their technique—almost like a pilot logging supervised flight hours.
>
> **Here's the catch nobody outside hospitals realizes:** ultrasound machines don't just save the patient's name and birthday in hidden file properties—they **stamp them in bright white letters right onto the video image itself**, like permanent subtitles burned into a movie. Even if you strip the file's digital tags, the patient's name is still sitting at the top of every single frame.
>
> Because scrubbing videos by hand takes forever, hospitals get stuck in a bad trade-off: either clips get shared carelessly and risk exposing private patient info, or nobody shares the videos at all and trainees just log scans in an honour-system spreadsheet where no senior doctor ever watched the footage.
>
> So I built **ScanLog** to automate the bottleneck without gambling on AI perfection. When a trainee drops in a clip, in **half a second** the system strips the hidden ID tags, reads the white letters stamped onto the video, paints clean black bars over the patient's info across every frame, and **locks the video in a digital vault**. A senior doctor glances at those black bars, clicks *Confirm* to unlock it, and grades the scan right on the video timeline—and only *then* does it count toward the trainee's certification."

---

## 2. The 2-Minute Story ("Wait, how does it tell text apart from the scan?")
*Use this when someone leans in and asks how the automation works—still 100% plain English.*

> "Think about what an ultrasound video actually looks like: the middle of the screen is a grainy, moving snowstorm of black-and-white tissue—a beating heart or a sliding lung. Meanwhile, the patient's name, hospital ID, and date of birth sit frozen in the exact same pixels at the top or bottom of the screen from the first frame to the last.
>
> If you run a text reader on a single grainy frame, that ultrasound static can trick it, and reading every single frame of a long clip is slow. Instead, ScanLog grabs **five evenly spaced snapshots** across the clip and blends them together. Because the lung tissue is moving, the grainy static averages out—while the stationary white letters stay razor-sharp.
>
> From there, it blacks out those text boxes across the entire video in about **half a second**.
>
> **And here's my favourite part of the story:** when I tested it across 30 realistic clips with 90 lines of fake patient info—including super faint, low-contrast text—it caught **89 out of 90 lines**, or **98.9%**.
>
> In most tech demos, people try to brag about 100%. In healthcare, **that 1 missed line out of 90 is the whole point.** It proves why fully automatic redaction isn't safe enough on its own—and why ScanLog keeps every upload **quarantined** until a human reviewer spends three seconds checking the boxes, adjusting one if needed, and signing off. Automation does 99% of the grunt work in half a second; a human pair of eyes closes the last 1%."

---

## 3. Slide-by-Slide Presenter Script (12 Slides — Plain English)
*Matches both the **Editorial HTML/PDF Deck (`frontend-slides`)** and the **PowerPoint/PDF Deck (`pptx`)** slide-for-slide.*

### Slide 1 — Cover: *ScanLog*
**[Cue: Pause 2 seconds before speaking. Don't read the bullet stats yet.]**
> "Every time a new emergency doctor learns bedside ultrasound, someone has to verify they actually know what they're looking at—without leaking the identity of the patients they practiced on. Today I'm walking you through **ScanLog**: how this hospital training bottleneck happens, how we automated the hardest part down to half a second, and why we still keep a human in the driver's seat."

### Slide 2 — *Two Workflow Gaps in Ultrasound Training*
**[Cue: Gesture left for Problem 1, right for Problem 2.]**
> "Right now, ultrasound training programs run into two headaches that feed off each other.
>
> **First, on the left—spreadsheet drift.** Before a doctor is cleared to scan patients solo, they need, say, 25 reviewed lung scans and 30 heart scans. In a lot of programs, trainees still log those in spreadsheets—meaning unreviewed clips get mixed up with scans a senior doctor actually checked, with zero feedback tied to the moment in the video where their hand slipped.
>
> **Second, on the right—burned-in patient info.** Ultrasound carts stamp the patient's name, medical record number, and birthday **straight into the video pixels**. Deleting the file's metadata doesn't touch the picture. So sharing clips for teaching risks privacy leaks, and avoiding clips altogether ruins feedback."

### Slide 3 — *Three Strict Role-Isolated Personas*
> "To fix both problems in one place, ScanLog separates everyone into three clear roles—just like a real hospital program:
> - **Learners** upload their ultrasound clips, read feedback pinned to exact moments in the video, and export an official PDF logbook—but they are **completely locked out** from replaying any clip until its privacy blackout is verified.
> - **Reviewers**—the senior clinicians—automatically receive clips from their training group, check the blacked-out boxes, and score the scan's quality.
> - **Program Directors** set the target scan counts for each exam type and have a tamper-proof log of every view, edit, and sign-off."

### Slide 4 — *5-Stage De-Identification Chain*
**[Cue: Walk left-to-right across Steps 1 → 5 like an assembly line.]**
> "Here is what happens automatically the instant a trainee uploads a scan:
> 1. **Extract:** We unpack the hospital file into standard video frames.
> 2. **Header Scrub:** We wipe the hidden digital ID tags inside the file.
> 3. **Smart Text Detection:** Instead of reading all 45 frames one by one, we sample **5 snapshots** across the clip. Because patient text stays still while ultrasound static moves, blending those 5 frames makes the text pop out cleanly.
> 4. **Blackout Render:** We burn solid black bars over those regions across the whole video—while keeping a temporary raw copy in a private vault just in case the computer blacked out a piece of anatomy by mistake.
> 5. **Quarantine:** The clip stops right at a locked gate until a Reviewer signs off. Once confirmed, a background cleanup job permanently deletes the raw copy."

### Slide 5 — *Visual Proof: Burned-In Pixel PHI Redaction*
**[Cue: Point directly to the 3 ultrasound panels—Left → Middle → Right.]**
> "Let's look at real proof on an actual lung ultrasound clip—using synthetic patient text, of course.
> - **On the left** is what comes off the ultrasound cart: you can clearly read `PATIENT: CHEN, ALEXANDRA`, her ID number, birthday, and hospital header burned right above and below the lung tissue.
> - **In the middle**, our 5-frame detector draws three amber boxes around every single line of text—and notice it completely ignores the moving grey lung static in the middle.
> - **On the right** is the finished video half a second later: every piece of identifying text is blacked out, and 100% of the diagnostic lung image is untouched."

### Slide 6 — *Visual Proof: DICOM Header Scrubbing*
**[Cue: Point to the Doppler scan on the left, then the red-to-green table on the right.]**
> "Hospitals also use a specialized medical file format called **DICOM**—think of it like a photo envelope stuffed with dozens of hidden patient labels. Here's an actual Doppler ultrasound run through ScanLog: the colour scan on the left stays intact, while on the right you can see every hidden patient name, ID, birthday, and hospital tag wiped clean in red-to-green—and marked 'human-verified' only after a Reviewer confirms."

### Slide 7 — *Step 1: Learner Uploads Clip into Quarantine*
> "Now let's walk through how three real people use the app in under a minute.
>
> **Step 1:** Maya, a trainee, selects *Lung Ultrasound* and uploads her clip. Look at the bottom row of her table: the automated blackout finished in **531 milliseconds**—half a second—and the clip immediately sits in an amber **Quarantined** state. Even though Maya uploaded it herself, the app won't stream the video back to a shared hospital computer until her supervisor checks it."

### Slide 8 — *Steps 2–3: Reviewer Canvas QA, Sign-Off & Rubric*
**[Cue: Contrast the amber boxes on the left screenshot with the solid black bars + green badge on the right.]**
> "**Steps 2 and 3:** Her supervisor opens his Review Queue.
> - **On the left**, he sees the three amber boxes sitting over the patient text. If a box ever missed a letter—or covered part of a rib—he can drag, resize, or draw a new box right on top of the video, just like cropping a photo.
> - **On the right**, the moment he clicks **Confirm Redaction**, those black bars are locked in permanently, the status flips to green **Confirmed**, and he grades her scan on a 1-to-5 checklist while pinning coaching notes to the exact millisecond on the timeline."

### Slide 9 — *Step 4: PDF Logbook Export & Director Audit Trail*
> "**Step 4:** Now—and *only* now—does that scan count toward Maya's target of 25 lung scans. On the left, she exports a clean, one-click PDF logbook she can hand to her residency board showing **only** privacy-confirmed, passing scans. And on the right, her Program Director can adjust program targets and search an uneditable audit trail showing exactly who viewed, redacted, graded, or exported every file."

### Slide 10 — *Measured Redactor Benchmark*
**[Cue: Point to the bar chart on the left, then the bottom-right dark callout.]**
> "To make sure we weren't guessing, we tested the automated detector on 30 clips containing 90 lines of synthetic patient info—from bright white letters down to dim, washed-out grey overlays.
>
> Across 1,350 video frames, it caught **98.9% of patient-info lines** in under **half a second per clip**. And look at the bottom-right box: missing **1 faint line out of 90** isn't a flaw we hide—it's the exact real-world proof for why our human quarantine gate exists."

### Slide 11 — *Architecture, Rigor & Built-In Textbook*
> "Behind the scenes, we built this with two goals: hospital-grade privacy boundaries—where every video link expires after 10 minutes and every test was written before the code—and an **11-chapter built-in guide** inside the repository that explains every design trade-off in plain language alongside six realistic troubleshooting exercises."

### Slide 12 — *Closing: Run, Evaluate & Audit in One Command*
> "Everything you just saw—the live three-role hospital workflow, the half-second benchmark, and all 41 automated tests—runs reproducibly from a single command on synthetic and open-licensed ultrasound data.
>
> **Bottom line:** Ultrasound training shouldn't force hospitals to choose between leaking patient privacy and rubber-stamping spreadsheets. Automating the first 99% in half a second—and giving senior doctors a three-second sign-off for the last 1%—solves both. Happy to take any questions!"

---

## 4. Quick Jargon → Plain-English Pocket Translator
*If someone points to a technical term on a slide, use these one-liners:*

| Term on Slide | Plain-English Translation |
|---|---|
| **POCUS** | Handheld bedside ultrasound—like a visual stethoscope doctors use right at the stretcher instead of sending you to radiology. |
| **Burned-In PHI** | Private patient details (name, ID, birthday) stamped permanently into the video picture itself, like movie subtitles. |
| **DICOM (`PS3.15`)** | The standard hospital image envelope—and the official medical rulebook for wiping all hidden patient labels off that envelope. |
| **5-Keyframe Temporal Median** | Blending 5 snapshots across the video so moving ultrasound static fades out and stationary white text stands out clearly. |
| **Quarantine** | A digital holding vault: nobody—not even the trainee who uploaded the scan—can play the video until a supervisor confirms the blackout bars. |
| **Rubric & Threshold** | A standardized 1–5 grading scorecard and the target number of passing scans needed before a doctor is cleared to scan solo. |
| **Append-Only Audit Log** | A permanent security receipt book where new actions can be logged, but past entries can never be edited or erased. |
