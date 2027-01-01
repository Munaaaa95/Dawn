# Skin Health App

A skin health app that aims to identify common skin concerns from a photo, flag
harmful ingredients from a photo of a product label, and track whether a
mark is fading. Results are reported separately by skin tone.

> Not medical advice. This is a research and learning project and does not
> diagnose any condition.

## Modules
1. **Concern classifier:** currently predicts eczema/dermatitis, urticaria,
   breakouts (acne and folliculitis) and healthy, evaluated separately by skin
   tone group. Hyperpigmentation and dry skin are goals, not yet covered.
2. **Ingredient checker:** reads a product label with a vision model (EasyOCR as
   backup) and flags it against a short, sourced list (`flags/prohibited.csv`).
   Also checks a personal avoid list and warns about missing packaging details
3. **Progress tracker:** measures the contrast between a dark mark and the
   surrounding skin, at a spot the user taps, and fits a trend over time

## Status
- [x] Repo created
- [x] Datasets obtained
- [x] EDA
- [x] Baseline classifier
- [x] Ingredient checker prototype
- [x] Ingredient checker tested end to end on synthetic label images
- [x] App: API and website for all three tools, with an "unsure" answer
- [ ] Ingredient checker tested on real photos of labels with flagged ingredients
- [x] Progress tracker scores a tapped mark and holds steady under simulated lighting
- [ ] Progress tracker tested on real photos under different lights and over several weeks

## Run the app
Needs Python 3.12 and Node 24, with the Python packages installed in `.venv`
(`pip install -r requirements.txt`).

```
# once, to make the classifier (needs data/scin_meta and data/scin_classes.csv from src/notebooks1.ipynb)
python src/classifier/data.py       # downloads about 4 GB of SCIN photos
python src/classifier/embed.py dinov3_s --roles core extra_photo extra_case other
python src/classifier/train.py

cd web
npm install
npm run build
npm start                           # http://localhost:3000, also starts the Python API
```
Every tool takes an uploaded photo or one from the camera (front camera first, with a
switch button). Browsers allow the camera only on `localhost` or an https address.
The website is React, served by Node (`web/`). The API is Python (`src/api/main.py`).
Photos are not stored, and tracker scores stay in the browser.

## Command line
```
python src/ingredients/checker.py list.jpg --package back.jpg --avoid "fragrance,lanolin"
python -m unittest discover tests
```
Label photos are uploaded to OpenRouter for reading; set `OPENROUTER_API_KEY` and
`VLM_MODEL` in `.env`. Add `--offline` to read them on your own computer instead.
The tracker runs locally: see the last cell of `src/notebook4.ipynb`.

## Data
This project uses the Skin Condition Image Network (SCIN) dataset from
Google Research, licensed under the SCIN Data Use License.
Source: https://github.com/google-research-datasets/scin

- Images are not included in this repository.
- No attempt has been made to re-identify any contributor.
- This project is not endorsed by Google or Stanford.
- Condition labels are dermatologist-assigned retrospectively and are not clinical diagnoses.
- The healthy class comes from the contributor's own "looks healthy" answer.

## Results

### Concern classifier
**Choosing a model.** Balanced accuracy on the same 978 photos (eczema or dermatitis,
urticaria, breakouts, healthy; chance is 0.25). Photos of one case and near-identical
photos stay together, and settings are chosen inside the training folds
(`src/classifier/experiment.py`).

| Image model and training photos | All | Light, MST 1-3 | Medium-dark, MST 4-10 |
|---|---|---|---|
| ResNet50, first version | 0.396 | 0.389 | 0.411 |
| DINOv3 small | 0.505 | 0.516 | 0.485 |
| DINOv3 small, more photos of the same cases | 0.533 | 0.541 | 0.519 |
| DINOv3 small, and 266 more cases | 0.539 | 0.545 | 0.530 |

**With other conditions included.** The table above leaves out every condition the app
does not know, which makes it look better than it is. The app's model
(`src/classifier/train.py`) therefore also learns from 1,759 cases of other conditions,
in the proportions SCIN has them, and names a condition only when it is more likely than
not. Tested on 3,003 cases, one photo each, with 95% intervals:

| Group | Photos given a name | Right when named |
|---|---|---|
| All | 7.5% | 55% [49, 61] |
| Light, MST 1-3 | 8.4% | 58% [51, 64] |
| Medium-dark, MST 4-10 | 5.4% | 45% [32, 58] |

- It finds 11% of eczema, urticaria and breakouts cases, and wrongly names 4% of other
  conditions. Everything else is "not sure".
- Nearly all named answers are eczema or dermatitis. Urticaria and breakouts were named
  too rarely to measure, so the app shows the overall rate for them.
- Its confidence is close to the truth (`results/classifier_calibration.csv`): answers
  given 40% to 50% confidence were right 47% of the time.
- Results are lower for medium-dark skin. The intervals overlap, so a real gap is
  possible but not shown.
- Photos very unlike the training photos are turned away: all 47 label images tried were.

### Ingredient checker
- **Real labels:** 0 false alarms on 7 photos with either reader. The vision model
  read all 7 well enough to pass the readability check; EasyOCR read 2. None of
  these labels lists a flagged ingredient.
- **Planted ingredients:** 10 flagged names and misspellings were inserted into
  the OCR text of 6 real labels.

| Scenario | Exact and fuzzy match only | With substring match |
|---|---|---|
| Listed as a separate ingredient | 100% | 100% |
| Merged into a neighbouring ingredient | 0% | 100% |

The planted test is synthetic: the misspellings are hand-made and the names were
added after OCR, so it does not measure how well flagged names are read from a photo.

**End to end:** 40 synthetic label images, 20 with a flagged ingredient, were run
through EasyOCR and then the matcher.

| Result | With a flagged ingredient (20) | Clean (20) |
|---|---|---|
| Flagged | 16 | 0 |
| Unreadable, retake photo | 3 | 4 |
| No flags found | 1 | 16 |

With the vision model (`particle-ai/particle-1:free`), all 20 labels with a flagged
ingredient were flagged and all 20 clean ones came back with no flags. Reproduce with
`src/ingredients/score_synthetic.py`. These are clean, computer-drawn labels, so real
photos will be harder.

A label counts as unreadable when under 60% of the longer words in its ingredient
list resemble known ingredient words (`flags/common_ingredients.txt`). That
threshold was chosen on these same images, which use one clean font, so it still
needs testing on new photos.

### Progress tracker
The score is the share of light a mark takes away compared with nearby skin. It was
tested on 12 marks in one SCIN photo (`src/tracker/stability_test.py`).

| Simulated change | Score | Earlier LAB formula | Absolute darkness |
|---|---|---|---|
| Brightness, colour and side light | 3.0% | 3.9% | 24.7% |
| Camera tone processing | 17.7% | 22.1% | 12.9% |

Values are the median variation (standard deviation / mean). The mark did not change.
Because of the second row, changes under 20% are not reported as fading or darkening.

An earlier version reported contrast from 0.28 to 0.48. It had measured the eye area
rather than a mark, so that result is withdrawn.

## Limitations
- **Classifier:** not accurate enough to rely on. It says "not sure" for most photos, and is wrong
  almost half the time when it does name something. Real photos may also differ from SCIN. The interval on the skin tone gap
  is too wide to rule out a real difference, and there are few examples of the
  darkest skin tones.
- **Ingredient checker:**
  - Only ingredients printed on the label can be seen, and sunscreen labels may
    list actives only.
  - The flag list covers four substances and their aliases.
  - The free vision model is often busy. The app then falls back to EasyOCR, which is
    English-only and weaker.
  - A vision model can fill in words it did not see, although it is told not to.
  - Packaging warnings only cover the photos supplied and are not proof of a problem.
  - EasyOCR often fails on curved, dim or small print. The app should then ask for
    a new photo, but a label that is mostly readable can still hide a garbled name.
  - "Quinol" is missed if it is joined to a neighbouring word.
- **Progress tracker:** tested only with simulated lighting on one photo, not with real
  lights or real fading. Use the same phone each time, as camera processing alone can
  shift the score. Outlines are rough on shiny or blotchy skin.
