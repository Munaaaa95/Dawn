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
2. **Ingredient checker:** OCR on a product label, flagged against a short,
   sourced list (`flags/prohibited.csv`)
3. **Progress tracker:** measures the contrast between a dark mark and the
   surrounding skin (early prototype)

## Status
- [x] Repo created
- [x] Datasets obtained
- [x] EDA
- [x] Baseline classifier
- [x] Ingredient checker prototype
- [x] Ingredient checker tested end to end on synthetic label images
- [ ] Ingredient checker tested on real photos of labels with flagged ingredients
- [ ] Progress tracker made robust to lighting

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
- **Real labels:** 0 false alarms on 7 photos. OCR read only 2 of them well enough
  to pass the readability check, so this is weak evidence.
- **Planted ingredients:** 10 flagged names and misspellings were inserted into
  the OCR text of 6 real labels.

| Scenario | Exact and fuzzy match only | With substring match |
|---|---|---|
| Listed as a separate ingredient | 100% | 100% |
| Merged into a neighbouring ingredient | 0% | 100% |

The planted test is synthetic: the misspellings are hand-made and the names were
added after OCR, so it does not measure how well flagged names are read from a photo.

**End to end:** 40 synthetic label images, 20 with a flagged ingredient, were run
through OCR and then the matcher.

| Result | With a flagged ingredient (20) | Clean (20) |
|---|---|---|
| Flagged | 16 | 0 |
| Unreadable, retake photo | 3 | 4 |
| No flags found | 1 | 16 |

A label counts as unreadable when under 60% of the longer words in its ingredient
list resemble known ingredient words (`flags/common_ingredients.txt`). That
threshold was chosen on these same images, which use one clean font, so it still
needs testing on new photos.

### Progress tracker
In a simulated lighting test on one photo, contrast ranged from 0.28 to 0.48
with no change in the mark itself.

## Limitations
- **Classifier:** not accurate enough to use. The interval on the skin tone gap
  is too wide to rule out a real difference, and there are few examples of the
  darkest skin tones.
- **Ingredient checker:**
  - Only ingredients printed on the label can be seen, and sunscreen labels may
    list actives only.
  - The flag list covers four substances and their aliases.
  - The OCR reader is English-only.
  - EasyOCR often fails on curved, dim or small print. The app should then ask for
    a new photo, but a label that is mostly readable can still hide a garbled name.
  - Short names such as calomel are missed if OCR joins them to a neighbouring word.
- **Progress tracker:** lighting changes alone can look like fading or darkening.
