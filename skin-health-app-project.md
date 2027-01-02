# Skin Health App: Project Document

**Last updated:** 31 December 2026
**Status:** In progress (classifier baseline and ingredient checker complete; progress tracker rebuilt and tested with simulated lighting; app built and running locally; write-up not started)

> **Not medical advice.** This is a research and learning project. It does not diagnose any condition and has no clinical validation.

---

## 1. Summary

**One line (technical):** A skin health app that works across skin tones, with a classifier evaluated for bias by skin tone, an OCR-based harmful ingredient checker, and a progress tracker for hyperpigmentation (PyTorch, EasyOCR, scikit-learn, OpenCV).

**One line (plain language):** An app that helps people understand common skin concerns, check whether a product contains harmful ingredients just by photographing its label, and see whether a treatment is working over time, tested so it works well for every skin tone.

**Three questions the app answers**

1. What is my skin concern? (Classifier)
2. Is my product safe? (Ingredient checker)
3. Is my treatment working? (Progress tracker)

---

## 2. Problem and motivation

- People often cannot tell whether a skin treatment is working, or whether a product they use contains harmful ingredients.
- Skin analysis tools and image datasets are often built mostly on lighter skin, so performance can differ by skin tone. *(To be supported with one or two citations before this is stated publicly.)*
- Harmful ingredients (for example mercury compounds, hydroquinone, and potent steroids) are a documented concern in skin-lightening products in Nigeria. *(Cite NAFDAC and WHO sources; see Section 14.)*
- Fairness here means the system should work well for everyone and the project should measure it honestly. It is not a headline feature aimed at one group.

---

## 3. Goals and non-goals

### Goals

| ID | Goal |
|---|---|
| G1 | Build three connected modules: concern classifier, ingredient checker, progress tracker |
| G2 | Evaluate the classifier separately for each skin tone group and report the gap with confidence intervals |
| G3 | Validate each module with explicit test cases and report results honestly, including failures |
| G4 | Protect privacy: no skin photos in the repository, no re-identification of dataset contributors |
| G5 | Produce a working demo, a README with results tables and limitations, and a reproducible repository |

### Non-goals

- Medical diagnosis or clinical claims
- A hyperpigmentation classifier (not enough data; see Section 7.4). Hyperpigmentation is handled by the tracker, which measures darkness directly
- Redness or inflammation scoring (unreliable on darker skin)
- Keloid size or height measurement
- Cloud storage of photos (accounts are optional and keep photos only on the computer running Dawn)
- Claiming the classifier is fair. The project can only report whether a gap was detected

---

## 4. Research questions and success criteria

| ID | Question | Success criterion | Status |
|---|---|---|---|
| RQ1 | How does classifier performance differ between lighter and medium-to-darker skin tone groups, and which fixes help? | Per-group balanced accuracy with 95% intervals, gap with interval, comparison table of fixes | Done for 4 set-ups (README); newer image model raised balanced accuracy from 0.396 to 0.539 |
| RQ2 | Is the hyperpigmentation contrast score stable when lighting changes? | Score variation under changed lighting reported, compared with absolute darkness | Done with simulated lighting; real lighting still to test |
| RQ3 | How reliably does OCR plus matching flag harmful ingredients on real labels, and how often does it raise false alarms? | Catch rate on planted ingredients, false alarm rate on real labels, failure modes listed | Done on 7 real clean labels and 40 synthetic ones; real labels with a flagged ingredient still to test |

---

## 5. Users and use cases

| ID | Use case | Flow | Module |
|---|---|---|---|
| UC1 | Identify a concern | User uploads a photo, sees the most likely concern with confidence, or "unsure" when confidence is low | Classifier |
| UC2 | Check a product | User photographs the ingredient list, sees flagged ingredients with the reason and source, or "no listed flagged ingredient found" | Ingredient checker |
| UC3 | Track a mark | User taps a mark in a photo, repeats over weeks under similar conditions, sees a darkness trend | Tracker |
| UC4 | Know when to seek help | App shows "see a clinician" guidance for warning signs and when the classifier is unsure | Triage text |

---

## 6. Requirements

### 6.1 Functional requirements

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-C1 | Classify an image into one of four classes (eczema/dermatitis, urticaria, breakouts, healthy) | Must | Baseline built |
| FR-C2 | Report per-skin-tone group metrics with bootstrap confidence intervals | Must | Done |
| FR-C3 | Return a confidence value and an "unsure" outcome below a threshold | Should | Done (names a condition only when more likely than not) |
| FR-C4 | Show which parts of the photo counted most (exact patch shares, which suit this model better than Grad-CAM) | Should | Done; a rough guide |
| FR-C5 | Calibration check per skin tone group | Could | Planned |
| FR-C6 | Fine-tune the last layers of the pretrained network and compare | Could | Planned |
| FR-I1 | Read an ingredient list from a photo (OCR) | Must | Done (vision model, EasyOCR as backup) |
| FR-I2 | Parse the list into items, including names inside brackets | Must | Done |
| FR-I3 | Match items against a sourced flag list with exact, fuzzy, and substring matching | Must | Done |
| FR-I4 | Show tier (prohibited or advisory), reason, and source for each flag | Must | Done in the matcher output |
| FR-I5 | Packaging red flags: no NAFDAC registration number, missing precautionary statement on skin-lightening products | Should | Built; not tested on real packs |
| FR-I6 | Personal avoid list (user-entered allergens) | Could | Done |
| FR-T1 | User selects a mark (tap) and a surrounding skin reference is taken automatically | Must | Done |
| FR-T2 | Compute a lighting-robust darkness contrast score (linear light, from LAB lightness) | Must | Done; real lighting untested |
| FR-T3 | Store scores with dates and fit a linear trend | Must | Done; not tested on real photos over time |
| FR-T6 | Optional accounts that keep mark photos, with before and after photos side by side and a progress bar | Should | Done; tested with drawn photos only |
| FR-T7 | Back up and restore scores | Should | Done |
| FR-R1 | Care routines for each concern, suggesting kinds of product (never brands), with sources and the user's avoid list applied | Should | Done; not yet reviewed by a dermatologist |
| FR-T4 | Capture guidance: same distance, same spot, similar lighting, optional white reference card | Should | Guidance shown in the app; white card in code only |
| FR-T5 | Say "no distinct mark detected" when contrast is below a threshold | Should | Done (threshold 0.15 is a choice) |
| FR-A1 | API with one endpoint per module | Must | Done (FastAPI) |
| FR-A2 | Simple front end with three areas: Analyse, Check a Product, Track | Must | Done (React, Node) |
| FR-A4 | Take a photo with the camera (front camera first) or upload one, in all three tools | Must | Done; secure phone address added, not yet tried on a real phone |
| FR-A3 | Visible "not medical advice" notice | Must | Done (on every page) |

### 6.2 Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-1 Privacy | No photos, datasets, or model files in the repository. Notebook outputs containing images are cleared before committing. Process images on-device or delete after analysis, except mark photos a signed-in person chooses to keep. Check Nigeria Data Protection Act requirements before storing any user data |
| NFR-2 Consent | Test photos of skin come only from the developer or people who have given consent. No photos scraped from social media |
| NFR-3 Safety | A clean ingredient result never means "safe." The wording must be "no listed flagged ingredient found." A missed warning is worse than no warning, so state the source and confidence |
| NFR-4 Fairness | Every classifier result is reported per skin tone group with intervals. Differences are described as "detected" or "not detected," never as "equal" |
| NFR-5 Reproducibility | Fixed random seeds, documented data download steps, and saved result tables |
| NFR-6 Legal | Follow the SCIN data use license (Section 7.5). Cite the source and date of every flagged ingredient |

---

## 7. Data

### 7.1 Sources considered

| Source | Decision | Reason |
|---|---|---|
| SCIN (Google Research) | **Used** | 5,033 crowdsourced cases of common conditions with dermatologist labels and skin tone estimates; license permits reuse with attribution |
| DDI (Stanford AIMI) | Not used for the classifier | 656 images of pathology-confirmed lesions, mostly not everyday concerns; non-commercial research terms and a clause against derivative works. Possible skin-tone-balanced test set only after reading the agreement |
| Fitzpatrick17k | Not yet checked | May add acne and darker-skin cases; image links are partly dead |
| Open Beauty Facts | Planned | Ingredient and product data for later product suggestions |
| Own product label photos | Used | OCR testing (8 files, 7 distinct labels) |
| Own skin photos | Planned | Tracker validation |

### 7.2 SCIN facts (from the project's own exploration)

- 5,033 cases. Cases table has 57 columns, labels table has 17.
- About 1,925 cases are marked as image quality insufficient and have no condition label; 3,061 cases have a usable condition label, and 925 of those have tied top labels.
- Self-reported skin type is missing for 2,530 cases (and 328 more say none identified), so it is too patchy to use.
- Dermatologist-estimated Monk skin tone (US scale) is missing for only 28 cases, so it is used for grouping.
- Contributors were US adults, so the skin tone mix reflects the US. Labels are retrospective and are not clinical diagnoses.

### 7.3 Skin tone groups

Monk tone counts across all 5,033 cases: 1 → 577, 2 → 1,660, 3 → 1,265, 4 → 687, 5 → 361, 6 → 248, 7 → 137, 8 → 57, 9 → 11, 10 → 2, missing → 28.

Groups used for the classifier: **light (Monk 1 to 3)** and **medium-dark (Monk 4 to 10)**. Three groups (1 to 3, 4 to 5, 6 to 10) left the darkest group too small. Group boundaries are the developer's choice, not a standard.

### 7.4 Class design and counts

Labels used only when the top condition has no tie and a top weight of at least 0.5 (the 0.5 cutoff is a choice, not a standard).

| Class | Built from | Light | Medium-dark | Total |
|---|---|---|---|---|
| eczema_dermatitis | Eczema, Allergic Contact Dermatitis, Irritant Contact Dermatitis | 408 | 146 | 554 |
| urticaria | Urticaria | 109 | 59 | 168 |
| breakouts | Folliculitis, Acne | 90 | 39 | 129 |
| healthy | Contributor-marked "looks healthy", excluding images rated unusable | 86 | 37 | 123 |
| **Total with a tone label** | | **693** | **281** | **974** |

978 images were embedded in total (4 have no tone label and are excluded from per-group results).

**Why hyperpigmentation is not a class:** SCIN has only about 37 pigmentary cases in the contributors' own categories, and pigmentary disorders are under 1% of labelled cases. The tracker measures darkness directly and needs no classifier.

**Known weak point:** the "healthy" class uses the contributors' own opinion and may differ in photo style from condition photos.

### 7.5 License and attribution

The SCIN Data Use License allows reproducing, sharing, and adapting the data (including commercially, as far as the text shows) provided that you:

- give attribution and link to the license when sharing the data or adapted material,
- do not imply endorsement by the licensor,
- never attempt to re-identify or re-link any contributor (breach ends all rights immediately).

Privacy and personality rights are not covered by the license. The material is provided as-is. *(This is a plain reading, not legal advice.)*

**Text for the README:**

```markdown
## Data
This project uses the Skin Condition Image Network (SCIN) dataset from
Google Research, under the SCIN Data Use License.
Source: https://github.com/google-research-datasets/scin

- Images are not included in this repository.
- No attempt has been made to re-identify any contributor.
- This project is not endorsed by Google or Stanford.
- Labels are dermatologist-assigned retrospectively and are not clinical diagnoses.
```

---

## 8. Methods

### 8.1 Classifier

1. Take one image per case (`image_1`) to avoid near-duplicate photos across splits.
2. Extract 2,048-number embeddings with a frozen, pretrained ResNet50 (`timm`, final layer removed, matching the model's own resize and normalization).
3. Train `StandardScaler` plus `LogisticRegression(class_weight="balanced")`.
4. 5-fold stratified cross-validation (seed 42), predictions collected with `cross_val_predict`.
5. Metrics: balanced accuracy (average of per-class recall), per-class recall, and a bootstrap 95% interval (1,000 resamples within each tone group; 2,000 for the gap).
6. Regularization strength `C` chosen by a sweep on the same folds (slightly optimistic; nested cross-validation is future work).

### 8.2 Ingredient checker

1. **Reading:** a vision model on OpenRouter transcribes the list; if it is unavailable, EasyOCR (English, CPU) is used. Images are rotated by EXIF orientation and resized to a maximum side of 1,600 px.
2. **Parsing:** keep the text after "INGREDIENTS" and before "CAUTIONS", "WARNINGS", "DIRECTIONS", or "STORAGE". Split on commas, semicolons, and bullets. Names inside brackets become separate items.
3. **Normalization:** lowercase; keep letters, digits, spaces, hyphens.
4. **Matching (three passes):**
   - exact match on name or alias,
   - fuzzy match (`rapidfuzz` ratio of at least 90, items of 6 or more characters),
   - substring pass over the whole text: exact match for 7-letter names, whole-word match for shorter ones, partial fuzzy match of at least 90 for longer names (catches ingredients that OCR merged into a neighbour).
5. **Unreadable text:** if part of the list is marked unreadable, or too few words are recognised, the result is "retake the photo", never "no flags".
6. **Flag list** (`flags/prohibited.csv`): ingredient, aliases (semicolon separated), tier, reason, source URL, date the source was last checked.

| Ingredient | Tier | Source type |
|---|---|---|
| Mercury and mercury compounds | prohibited | NAFDAC |
| Hydroquinone | prohibited in skincare cosmetics (check the current rule) | NAFDAC |
| Clobetasol propionate | prohibited (a drug) | UK product safety report |
| Betamethasone | prohibited (a drug) | UK product safety report |
| 17 other steroids, such as mometasone, fluocinonide and dexamethasone | prohibited (EU bans all corticosteroids) | EU Regulation 1223/2009, Annex II entry 300 |
| Tretinoin | prohibited in the EU | Annex II entry 375 |
| Monobenzone | prohibited in the EU | Annex II entry 178 |
| Lead compounds | prohibited in the EU | Annex II entry 289 |

### 8.3 Progress tracker (rebuilt after the first attempt failed)

- **First attempt:** automatic Otsu segmentation of the darkest blob in the central region. It traced the area around the eye on a whole-face photo, because eyes, brows, lashes, and shadows are darker and larger than the marks. Automatic detection on whole-face photos with many marks is not reliable.
- **Current design:** the user taps the mark (passed as coordinates). A small disc around the tap is split with Otsu into mark and skin; the surrounding ring supplies the skin reference.
- **Score:** `contrast = 1 − mark_Y / skin_Y`, where Y is linear light computed from the LAB lightness medians. Brighter or dimmer light scales both values, so it cancels. This replaced `(skin_L − mark_L) / skin_L`, which varied slightly more.
- **Trend:** linear regression of contrast against date, reported as relative change with a 95% interval. A direction is given only with 4 or more dates, a change of at least 20%, and an interval that excludes zero.
- **Capture protocol:** same distance and spot, similar lighting, optional white reference card.

---

## 9. Test cases

### 9.1 Classifier

| ID | Case | Expected | Status / result |
|---|---|---|---|
| TC-C1 | Per-group balanced accuracy with 95% interval | Reported for both tone groups | Done |
| TC-C2 | Compare with majority-class guessing | Beat about 0.57 plain accuracy (554 of 974 are eczema); judged on balanced accuracy | Balanced accuracy is the reported metric |
| TC-C3 | Compare with chance (0.25 for four classes) | Above 0.25 in both groups | Pass (baseline 0.374; improved 0.421) |
| TC-C4 | Gap interval contains zero? | Report whether a gap was detected | Not detected; interval about ±7 to 11 points |
| TC-C5 | Per-class recall by group | No class far below chance | Fail for "healthy" (0.16 and 0.22) |
| TC-C6 | Photo-style shortcut (shot type by class) | No class dominated by one shot type | Pass: close-ups are 59% to 64% of every class |
| TC-C7 | Hide the 20% of squares the heatmap rates highest, compared with a random 20% (40 SCIN photos) | Hiding the top squares weakens the answer more | Pass on average (log probability −0.23 against −0.05), and for 75% of photos. Skin against background not checked |
| TC-C8 | Calibration curve and "unsure" threshold | Confidence matches accuracy per group | Overall: pass, confidence is close to accuracy. When named, right 60% (light) and 48% (medium-dark), intervals overlap |

### 9.2 Ingredient checker

| ID | Case | Expected | Status / result |
|---|---|---|---|
| TC-I1 | List containing hydroquinone | Flagged (exact) | Pass |
| TC-I2 | List containing mercurous chloride | Flagged as mercury (alias) | Pass |
| TC-I3 | OCR-style typo (hydroqinone) | Flagged (fuzzy, score 96) | Pass |
| TC-I4 | Clean typed list | No flags | Pass |
| TC-I5 | 7 real label photos (raw OCR text) | No flags | Pass (0 of 7). All 7 have an ingredient panel; the vision model read all 7, EasyOCR 2 |
| TC-I6 | Planted flagged names, own item | Caught | Pass (60 of 60) |
| TC-I7 | Planted flagged names merged into a neighbour | Caught | 0 of 60 before the substring pass; 60 of 60 after |
| TC-I8 | Look-alike ordinary names (8-hydroxyquinoline, quinoline yellow, bethanechol) and 35 common ingredients | No flags | Pass |
| TC-I9 | Sideways ingredient panel (IMG_1293; earlier recorded as having no panel) | Read, no flags | Vision model: pass. EasyOCR: unreadable |
| TC-I10 | Sunscreen label listing only active ingredients | No flags; note limited coverage | Pass; limitation recorded |
| TC-I11 | Non-English text (Arabic) on the same label | Ignored, no crash | OCR reads it as noise; harmless so far |
| TC-I12 | Flagged short name glued to a neighbour with no space | Caught | Pass for mercury and calomel; "quinol" is still missed |
| TC-I13 | Missing NAFDAC registration or precautionary statement | Warn | Pass on typed text; not tested on real packs |

The planted-ingredient typos were written by hand and the planted names were inserted into real OCR text, so these are synthetic tests.

### 9.3 Progress tracker

| ID | Case | Expected | Status / result |
|---|---|---|---|
| TC-T1 | Automatic segmentation on a whole-face photo with several marks | Outline on a mark | Fail (traced the eye region); replaced by tapping |
| TC-T2 | User-selected spot, overlay on the chosen mark | Outline sits on the mark | Pass (12 of 12 marks in one SCIN photo, checked by eye); loose edges on shiny skin |
| TC-T3 | Simulated lighting changes (gamma, gain, colour warmth) on one photo | Contrast varies less than absolute darkness | Lighting: pass (3.0% against 24.7%). Camera tone processing: fail (17.7% against 12.9%) |
| TC-T4 | Same spot, 3 real lighting conditions | Score variation small relative to the change being detected | Planned |
| TC-T5 | Photos over several weeks | Trend direction matches what is visible | Planned |
| TC-T6 | Photo with no distinct mark | "No distinct mark detected" | Pass on drawn skin in three tones |

---

## 10. Results so far

### 10.1 Classifier (balanced accuracy, chance = 0.25)

| Model | Light (n=693) | Medium-dark (n=281) | Gap (light − medium-dark) |
|---|---|---|---|
| Frozen ResNet50 + logistic regression, C=1 | 0.374 [0.336, 0.416] | 0.374 [0.312, 0.439] | 0.002 [−0.071, 0.070] |
| Same, C=0.002 | 0.410 [0.368, 0.451] | 0.446 [0.380, 0.511] | −0.037 [−0.113, 0.040] |

Overall balanced accuracy at C=0.002: **0.421**.

**Regularization sweep (overall balanced accuracy):** C=0.0005: 0.418, 0.002: 0.421, 0.01: 0.400, 0.05: 0.383, 0.25: 0.384, 1: 0.375.

**Per-class recall at C=0.002**

| Group | Breakouts | Eczema/dermatitis | Healthy | Urticaria |
|---|---|---|---|---|
| Light | 0.41 | 0.69 | 0.16 | 0.38 |
| Medium-dark | 0.59 | 0.59 | 0.22 | 0.39 |

**Reading:** both groups are above chance but the model is weak. No gap was detected, and the sign of the estimated gap flipped between the two models, which indicates noise. The data cannot rule out a gap of roughly 7 to 11 points either way. The "healthy" class is the weakest. Per-class differences between groups are within noise (about ±0.08 for the smaller classes, an estimate).

### 10.2 Ingredient checker

- 7 real label photos: 0 flags with either reader. The vision model read all 7, EasyOCR 2. EasyOCR read the first full label almost perfectly; errors seen: letter/digit confusions (`PEG-IOO`, `CI3-14`), missing commas, trailing caution text, Arabic read as noise.
- Planted test (6 photos × 10 variants per scenario): own-item 60/60, merged 0/60 before the substring pass and 60/60 after.
- 0 false alarms on 38 common ingredient names, including three look-alikes.

### 10.3 Tracker

The first segmentation attempt failed on a whole-face photo. The rebuilt version outlined all 12 tapped marks in one SCIN photo and varied by 3.0% under simulated lighting, but 17.7% under simulated camera tone processing. Use the same phone each time.

---

## 11. Decisions log

| Decision | Reason |
|---|---|
| Start with the skin app before the book recommender | Public datasets exist and the evaluation is clear |
| Frame fairness as "works for all skin tones," not a headline angle | Users do not choose a tool for its fairness audit; the audit is the quality check |
| Use SCIN, not DDI, for the classifier | DDI is small, pathology-focused, and has restrictive terms |
| Group skin tone by dermatologist-estimated Monk tone, two groups | Self-reported type missing for half the cases; three groups too small |
| Four classes including "healthy" | Chosen from data counts; revisit "healthy" because of weak recall |
| Drop hyperpigmentation as a classifier class | About 37 pigmentary cases in SCIN |
| Use frozen embeddings plus logistic regression first | Works on small data and runs on a laptop; fine-tuning later |
| Build all three modules end to end before polishing the classifier | Reduces the risk of an unfinished project |
| Add a substring matching pass | Merged-ingredient failures scored 0% before it |
| Vision model as the main label reader | Read 7 of 7 real labels against 2 of 7 for EasyOCR; it only transcribes, the matcher decides |
| Remove the web photo from the tracker tests | It broke NFR-2 (consent); SCIN photos are used instead |
| DINOv3 small instead of ResNet50 | 0.505 against 0.396 on the same photos, and light enough for a laptop. MONET was too large |
| Train and test with other conditions included | Without them, named answers looked right about 70% of the time; with them, about 25% before retraining |
| User-selected spot for the tracker | Automatic detection traced the eye on a face photo |

---

## 12. Limitations and risks

| Limitation or risk | Effect | Mitigation |
|---|---|---|
| Small darker-skin groups (281 images, fewer per class) | Wide intervals, cannot detect small gaps | Report intervals; consider a second dataset |
| Noisy, retrospective labels; 30% of usable labels tied | Caps achievable accuracy | Confident-label filter; report it |
| No patient ID in SCIN | Possible leakage across cross-validation folds | State in the README |
| `C` tuned on the same folds | Slightly optimistic score | State it; nested cross-validation as future work |
| "Healthy" class weak and possibly style-confounded | Low recall | Shot-type check, Grad-CAM, or replace with an "unsure" threshold |
| Labels can omit ingredients; actives-only labels | A clean result is not proof of safety | Wording "no listed flagged ingredient found" |
| Rules for ingredients change (hydroquinone limits changed over time) | Out-of-date flags | Record source and date; re-check |
| Vision model busy, or fills in unseen words; backup OCR is English-only | Missed or garbled ingredients | Preprocessing, report failure cases |
| Tracker depends on capture conditions | Unstable scores | Capture guidance, stability tests |
| No clinical validation | Cannot support health decisions | Not-medical-advice notice, triage text reviewed by a professional |
| Photos of real people | Privacy and consent | Own or consented photos only; never commit images; clear notebook outputs |

---

## 13. Roadmap and remaining work

**Immediate**

1. Tracker: consented photos of one mark under three real lighting conditions (TC-T4), then over several weeks (TC-T5).
2. Ingredient checker: real photos of labels that list a flagged ingredient, and of full packs.

**Next**

3. Grad-CAM.
4. Classifier improvements: a dermatology image model such as Derm Foundation, or fine-tuning on a GPU.
5. Optionally check Fitzpatrick17k for more darker-skin cases.

**Then**

6. Triage guidance reviewed by a dermatologist or medical student.
7. README, demo recording, mentor update.

**Protect if time runs short:** per-tone evaluation, ingredient checker validation, tracker stability test, honest limitations.

---

## 14. Sources used

- SCIN dataset and license: https://github.com/google-research-datasets/scin
- NAFDAC page on hydroquinone and mercury in cosmetics: https://nafdac.gov.ng/?p=8368
- NAFDAC page on the Minamata Convention: https://nafdac.gov.ng/?p=8409
- NAFDAC Cosmetics Products Registration Regulations 2023: https://www.nafdac.gov.ng/wp-content/uploads/2024/02/Cosmetics-Products-Registration-Regulations-2023.pdf
- UK product safety report (clobetasol propionate prohibited): https://www.gov.uk/product-safety-alerts-reports-recalls/product-safety-report-skin-nourish-body-lotion-2508-0200c
- EU Regulation 1223/2009, consolidated 24 April 2024 (Annex II, prohibited substances): https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02009R1223-20240424
- UK product safety report (betamethasone and corticosteroids prohibited): https://www.gov.uk/product-safety-alerts-reports-recalls/product-safety-report-swp-plus-skin-whitening-body-lotion-2301-0118
- UK product safety report (clobetasol and hydroquinone): https://www.gov.uk/product-safety-alerts-reports-recalls/product-safety-report-irodis-bb-clear-skin-lightening-cream-2312-0035
- Pulse Nigeria (advisory on betamethasone, hydroquinone, mercury; secondary source, no longer used by the flag list): https://www.pulse.ng/story/popular-soaps-and-lotions-banned-in-nigeria-2024072623465685114
- DDI dataset page: https://aimi.stanford.edu/datasets/ddi-diverse-dermatology-images
- SCIN paper: https://arxiv.org/pdf/2402.18545

---

## 15. Repository layout and reproduction

```
skin-health-app/
  README.md
  .gitignore            (data, images, model files, secrets excluded)
  requirements.txt
  flags/prohibited.csv
  src/ingredients/            checker.py (main), matcher.py, vlm_reader.py, comparison scripts
  src/tracker/                tracker.py, stability_test.py
  src/*.ipynb                 exploration notebooks (planned: rename 01 to 04 and move to notebooks/)
  src/classifier/             train.py, classifier.py
  src/api/main.py             API
  web/                        website (React) and its Node server
  tests/                      unit tests
  results/                    small CSV result tables
  skin-health-app-project.md  this document
```

**Reproduce**

1. Create a virtual environment and install `requirements.txt` plus `easyocr`, `rapidfuzz`, `opencv-python-headless`, `google-cloud-storage`.
2. `src/notebooks1.ipynb`: download the four SCIN CSVs from the public bucket, build `data/scin_classes.csv`, download one image per chosen case.
3. `src/notebook2.ipynb`: extract embeddings, run cross-validation, produce the per-tone tables.
4. `src/notebook3.ipynb`: set the path to `src/ingredients`, load the flag list, run the OCR and tests.

On Windows, install packages from a terminal before opening notebooks that import them. Always run a notebook's setup cell first after any restart.

---

## 16. Open questions for the mentor

1. With a darker-skin group this small, is it better to find a second dataset or to keep SCIN and state the limit clearly?
2. Is dropping hyperpigmentation from the classifier (and keeping it only in the tracker) a reasonable call?
3. How much time should go into improving a weak baseline before all three modules are connected?
4. Is a user-selected spot an acceptable design for the tracker, given that automatic detection on face photos failed?
