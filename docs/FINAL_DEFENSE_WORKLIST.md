# Final defense worklist (deployment excluded)

Updated 6 December 2026. Check a box only when the evidence named beside it exists. Demo accounts, orders, reviews, and analytics are fictional.

## Highest priority: what the panel can challenge

- [ ] **Physical ChefCam challenge.** Collect consented phone-camera cases of a real person wearing both items, a physical doll wearing both, missing gear, and dim/blurred/glare conditions. Label before prediction; record quality gate, detections, and human two-frame decision. Five internet stills were screened separately: one of two fully dressed people was missed, and a mannequin wearing both items triggered both YOLO classes but was rejected for overexposure. Current physical count: **0 new phone-camera sessions**.
- [ ] **Recount the exact training dataset.** The original source projects and merge rules are available in `chefcheck/sources.yaml` and `chefcheck/prepare_dataset.py`; the recorded split counts are in `chefcheck/HANDOFF.md`. The prepared `chefcheck/dataset/` images, labels, and `train.txt`, `val.txt`, `test.txt` from the recorded run are absent from this checkout and the nearby NearBites archives. Recover those exact run files before independently checking split counts, source membership, and duplicate isolation. Rebuilding all eight declared sources would create a different dataset from the six-source recorded run.
- [x] **Model artifact and metrics audit.** The bundled `best.pt` and integrated NearBites checkpoint are byte-identical. Its classes are `0=hairnet`, `1=glove`. The checkpoint's zero-based epoch 35 matches row **36** in `results.csv`; the run ends at row 37 of a planned 120. `reports/metrics.json` and `reports/report.md` agree on held-out test metrics. See `YOLO_DEFENSE_EVIDENCE.md`.
- [x] **Surplus listing and ordering window.** Sellers can now mark extra prepared portions, enter preparation time and an order deadline, and send the photo for admin review. Discovery and checkout exclude expired surplus listings, including an atomic deadline check while stock is decremented; weekly meal plans cannot select surplus dishes. The new migration and deadline tests pass. These are seller declarations and a commercial order cutoff, not verified food safety or measured food waste avoided. See `SURPLUS_FLOW.md`.
- [x] **Admin queue software load.** Priority, assignment, case grouping, and audit trail are implemented. Tier and application-readiness N+1 reads were batched; the admin now views 25 cases per page with totals preserved, stable order, and SQL-level demo/live separation. A synthetic 1,143-item pending queue used 11 SQL queries and 0.174 seconds for page one on this laptop. Page traversal and scope tests pass. See `REVIEW_SCALING.md`.
- [ ] **Human admin capacity evidence.** Time real reviewers handling cases and observe sustained arrivals, disagreements, overdue work, and queue growth. Do not claim a staffing ratio or safe automatic approval from the synthetic software check. The API still builds the full queue in memory; database-level priority pagination remains future scale work.
- [x] **Competitive positioning statement.** `PLATFORM_POSITIONING.md` compares the prototype with Foodpanda Homechefs, Too Good To Go, and Olio using their own descriptions, and separates scheduled meals from seller-declared surplus portions. The surplus listing flow is implemented; it does not establish food safety or measured waste reduction.

## Final packaging after the above

- [ ] Rehearse the live buyer, seller, and admin demo and verify the private local backup and recordings.
- [ ] Align presentation and final report with the verified claims, limits, and labeled fictional demo data.

## Already checked locally

- [x] Login forms for buyer, two seller demos, and admin; role selection.
- [x] Buyer checkout and meal-plan quote; seller plan editing, training count and camera control; seller Insights and admin queue. The camera control used a simulated browser video device, not a physical test.
- [x] Normal Windows launcher restarted both services; API and website returned HTTP 200. See `FINAL_DEMO_EVIDENCE_2026-12-06.md`.
