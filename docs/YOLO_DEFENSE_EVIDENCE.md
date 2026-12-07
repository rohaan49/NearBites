# ChefCam model evidence for the final defense

This is a repository audit, not a new run on the missing raw test images.

## Dataset and training

`chefcheck/sources.yaml` declares **eight** public Roboflow projects, maps their classes to `0=hairnet` and `1=glove`, retains selected negative images, and specifies a grouped 70/20/10 split and 15% background cap. The historical `chefcheck/HANDOFF.md` says **six** of those sources entered the recorded run; `hygiene_check` and `sabina_hairnet` were downloaded but not merged. Do not say all eight trained the checkpoint.

The handoff reports **50,067 prepared images on disk** and split-list counts of **17,714 training**, **4,878 validation**, and **2,535 held-out test** images, totaling **25,127 selected images**. The raw images and split files are absent from this checkout, so these numbers cannot currently be recounted independently. “25,127 training images” would be wrong.

The model starts from COCO-pretrained `yolo11s.pt` and fine-tunes for the two classes at image size 640. The planned run was 120 epochs; `results.csv` ends at **epoch 37**. The integrated best checkpoint records epoch index 35, which is **epoch 36** in the one-based CSV. Its recorded validation mAP@0.5:0.95 there is **0.56137**. A SHA-256 byte comparison confirmed that this `best.pt` is the exact file loaded by NearBites as `backend/models/chefcam-gloves-hairnet.pt`.

## Results that can be stated

| Stage | What was measured | Precision | Recall | mAP@0.5 | mAP@0.5:0.95 |
| --- | --- | ---: | ---: | ---: | ---: |
| Training | Losses in `results.csv`; there is no single meaningful “training accuracy” for this detector | — | — | — | — |
| Validation at best checkpoint, epoch 36 | Validation row in `results.csv` | 0.88755 | 0.84811 | 0.90130 | 0.56137 |
| Held-out test | `reports/metrics.json`, aggregate Ultralytics validation defaults | 0.88736 | 0.85808 | 0.90274 | 0.55716 |

| Held-out test class | Precision | Recall | mAP@0.5 | mAP@0.5:0.95 |
| --- | ---: | ---: | ---: | ---: |
| Hairnet | 0.90726 | 0.92747 | 0.94492 | 0.57295 |
| Glove | 0.86745 | 0.78868 | 0.86056 | 0.54137 |

**Answer to “accuracy across all stages”:** object detection is reported with precision, recall, and mAP on validation and held-out test data; training is monitored with losses and validation metrics each epoch. mAP is not ordinary classification accuracy. The lower glove recall means some real gloves were missed in the recorded test split. The live app screens detections at **0.40**, while the reported aggregate test metrics come from the validator's default low threshold, so those numbers cannot be presented as measured performance of the live two-frame approval rule. The evaluation script's **0.25** argument controls only its saved error examples, not the aggregate metrics.

## What the app does with the model

The browser takes two prompted camera frames. The API checks image quality, screens the first frame for hairnet and glove and the second for glove, stores the paired image and detections, then leaves the decision to an admin. Detection confidence is a score for a predicted object box, not proof that a human is wearing it or that food is safe. A doll, gear placed on a table, replayed footage, and poor lighting need a separate adversarial challenge; the recorded object test does not answer those cases.

## Exact remaining evidence

1. The source projects and merge procedure are documented in `sources.yaml` and `prepare_dataset.py`. Restore the prepared images, labels, and split manifests from the recorded six-source run, then run `chefcheck/validate_dataset.py` to independently verify counts, source membership, and cross-split duplicates. Downloading and merging all eight declared projects would not reproduce that run.
2. Run the physical phone-camera scenario protocol in `CHEFCAM_ADVERSARIAL_TEST.md`, keeping images and the results file private unless contributors consent to sharing.
3. Report the scenario sample size and per-case outcomes, without extrapolating from a few photos to “works in all conditions.”
