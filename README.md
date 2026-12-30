# Skin Health App

A skin health app that identifies common skin concerns from a photo, flags
harmful ingredients from a photo of a product label, and tracks whether a
mark is fading. Tested to work well across all skin tones.

> Not medical advice. This is a research and learning project and does not
> diagnose any condition.

## Modules
1. **Concern classifier:** acne, hyperpigmentation, dry/irritated, clear,
   evaluated separately for each skin tone
2. **Ingredient checker:** OCR on a product label, flagged against cited
   regulatory lists
3. **Progress tracker:** measures changes in a dark mark over time

## Status
- [x] Repo created
- [ ] Datasets obtained
- [ ] EDA
- [ ] Baseline classifier

## Data
Datasets are not included in this repo. See each source for access and
license terms. (Notes to be added.)

## Limitations
To be completed as the project progresses.

## Data
This project uses the Skin Condition Image Network (SCIN) dataset from
Google Research, licensed under the SCIN Data Use License.
Source: https://github.com/google-research-datasets/scin

- Images are not included in this repository.
- No attempt has been made to re-identify any contributor.
- This project is not endorsed by Google or Stanford.
- Labels are dermatologist-assigned retrospectively and are not clinical diagnoses.

Method	Light	Medium-dark	Gap
Frozen ResNet50 + logistic regression	0.374 [0.336, 0.416]	0.374 [0.312, 0.439]	0 (interval to add)

Method	Light, MST 1-3 (n=693)	Medium-dark, MST 4-10 (n=281)	Gap (light − medium-dark)
Frozen ResNet50 + logistic regression	0.374 [0.336, 0.416]	0.374 [0.312, 0.439]	0.002 [−0.071, 0.070]

Add one line saying chance level is 0.25, and one line saying the healthy class is weak. Commit this, because it's your baseline row.

Model	Light (n=693)	Medium-dark (n=281)	Gap, light minus medium-dark
Baseline, C=1	0.374 [0.336, 0.416]	0.374 [0.312, 0.439]	0.002 [-0.071, 0.070]
C=0.002	0.410 [0.368, 0.451]	0.446 [0.380, 0.511]	-0.037 [-0.113, 0.040]

Overall balanced accuracy is 0.421.

0 false alarms on 7 real product labels

7 real labels, 0 false alarms (6 with a readable panel; one excluded as not a panel for the planted tests).
Planted-ingredient test: separate and merged catch rates, noting the typos were hand-made.
Known limits: only ingredients printed on the label can be seen, sunscreen labels list actives only, and the OCR reader is English-only.


The test is synthetic: the typos are hand-made, and the planted ingredients were inserted into real OCR text.
One failure mode is untested. If OCR glues a short flagged name onto a neighbor with no space at all, the whole-word rule for short names (like calomel) would miss it. Longer names use fuzzy matching and should survive.