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
- [ ] Ingredient checker tested on real photos of labels with flagged ingredients
- [x] Progress tracker scores a tapped mark and holds steady under simulated lighting
- [ ] Progress tracker tested on real photos under different lights and over several weeks

## Usage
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
Frozen ResNet50 features with logistic regression, 5-fold cross-validation.
Values are balanced accuracy with 95% bootstrap intervals.

| Model | Light, MST 1-3 (n=693) | Medium-dark, MST 4-10 (n=281) | Gap (light − medium-dark) |
|---|---|---|---|
| Baseline, C=1 | 0.374 [0.336, 0.416] | 0.374 [0.312, 0.439] | 0.002 [-0.071, 0.070] |
| C=0.002 | 0.410 [0.368, 0.451] | 0.446 [0.380, 0.511] | -0.037 [-0.113, 0.040] |

- Overall balanced accuracy is 0.375 for the baseline and 0.421 with C=0.002.
- Chance level is 0.25.
- The healthy class is weak: with C=0.002, recall is 0.16 (light) and 0.22 (medium-dark).
- C was chosen on the same folds reported here, so 0.421 is slightly optimistic.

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
- **Classifier:** not accurate enough to use. The interval on the skin tone gap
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
