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