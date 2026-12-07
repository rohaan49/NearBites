# NearBites final demo evidence — 6 December 2026

This sheet records local checks on the presentation laptop. All sample accounts, kitchens, dishes, orders, reviews, and dashboard values mentioned here are **fictional demo activity**. These checks show application behavior, not real sales, delivery, or model reliability.

## Clean launch and role checks

The API at `127.0.0.1:8000/api/v1/health` and website at `127.0.0.1:8080/` both returned HTTP 200 after `START-WINDOWS.bat` launched the local services. An initial browser pass loaded 11 public/buyer/seller/admin pages without JavaScript page errors. The frontend was then rebuilt to fix seller rating formatting and its server restarted so the new client assets matched the served pages. A browser pass during the build failed to load a changed asset; this was an artifact of rebuilding while the server was running, not a passing demo check.

After the interactive checks, both local service processes were stopped and `START-WINDOWS.bat` was run again. Its readiness check reported “NearBites is ready,” and the API and website each returned HTTP 200. The updated seller Insights screen displayed the rating as `3.7 / 5`.

| Check | Result | Evidence / scope |
| --- | --- | --- |
| Login and mode selection | Pass | Browser form sign-in succeeded for the prepared fictional buyer, seller analytics, and seller meal-plan accounts; buyer/seller mode reached the correct workspace. Existing admin form sign-in also succeeded. The old buyer password note was stale, so the three fictional demo passwords were refreshed locally. |
| Buyer home, plans, orders | Pass | Personalized fictional feed, Workweek Lunch Plan, and existing fictional order history visible. |
| Buyer cart → cash-on-delivery order | Pass | Added an order-flow test dish, chose the saved demo address, placed one fictional test order, and reached order history. No food or delivery occurs. |
| Buyer meal-plan schedule | Pass | Chose a weekday meal and received a one-month price and delivery-date quote. The subscription was not confirmed during this check. |
| Seller dashboard and Insights | Pass | Dashboard and charts loaded without the previously reported error. A raw long-decimal rating was found and rounded to one decimal place in `src/routes/insights.tsx`. |
| Seller lesson count | Pass | Sample seller showed 5/5 complete; order-test seller showed 4/5 with Food Safety still pending. |
| Seller plan menu | Pass | Selected a second approved Monday dish, saved it, reopened the plan, and restored the original menu. The seller also had options beyond Daal Chawal. |
| Training camera control | Pass, simulated camera only | Opened the browser camera and captured the first frame using Edge's fake video device. The real phone camera, second movement frame, upload, and model verdict were not verified by this check. |
| Admin queue | Pass | Priority queue and reviewer assignment controls visible on fictional demo cases. No admin decision was changed. |
| Camera/listing API boundary | Pass | The isolated `test_capture_flow.py` test function completed against a temporary database, covering quality rejection, paired-image handling, and listing photo rules. |

The browser videos and screenshots from these local checks are kept outside Git in the local QA folder. Browser sessions used temporary access tokens generated from existing local demo accounts; no passwords or tokens are recorded in this sheet.

## Product usability pass

A fresh production build was opened in Edge with the prepared fictional buyer and both fictional seller accounts. Buyer home, search, plans, cart, and orders loaded; seller kitchen, plan management, Insights, and training loaded for each seller. These route visits produced no error screens, JavaScript page errors, API 5xx responses, or visible alerts. This pass did not repeat checkout or an admin decision; those interactions are covered by the earlier checks above.

The pass fixed a mismatch where the meal-plan editor offered surplus dishes that the API would reject. It also made the desktop navigation a stable second row, translated mobile navigation labels in Urdu, removed repeated stock counts and repeated dish cards from the buyer home, and corrected the seller daily chart to show all 30 calendar days including days with zero orders. Buyer-facing wording now identifies the 30-day popularity period and the actual kitchen destination of reorder links. The local website was rebuilt and the current build was checked after these changes.

## Fictional activity refresh

The demo seeder was rerun against a private database copy, then against this laptop's local database after a private backup. It now keeps its fixed record IDs while refreshing seed-owned dates, varying order hours and basket sizes with a stable random seed, and distributing marketplace orders across 40 additional background-only fictional buyers. The checkout kitchen has varied daily orders and written reviews. Each sign-in demo buyer retains a current-weekday reorder example, with other repeat purchases spread over different weekdays.

After refresh, the local database had **56 fictional buyer accounts**, **2,095 fictional delivered orders** across the demo kitchens, and recent delivered orders for all ten sample kitchens. The checkout kitchen had delivered orders on **29 distinct days in the last 30 days**. A second run on the private copy did not increase user, order, item, or review counts. Database checks found zero mismatched review buyers and zero broken order totals; non-demo users, kitchens, dishes, and orders were unchanged from the pre-refresh backup. A browser pass loaded 13 buyer/seller routes without error screens, JavaScript page errors, API 5xx responses, or visible alerts. These records are simulated to show the interface and calculations; they do not measure real demand, forecasting accuracy, or business performance.

## ChefCam evidence boundary

The integrated model is based on **YOLO11s** and screens for `hairnet` and `glove` at confidence **0.40**. Passing proof is stored for **human admin review**. The recorded held-out aggregate metrics in `EVALUATION_EVIDENCE.md` use Ultralytics validation defaults; they are not a direct test of the live 0.40 two-frame screen. The separate saved error examples use confidence 0.25.

The physical challenge requested for the evaluation has **not been completed**: 0 consented real-person phone sessions, 0 physical-doll phone sessions, and 0 new real-phone dim/blur sessions. Internet photos can be used for exploratory object-detection examples, but they cannot establish the two-frame movement check, liveness, or performance on this app's phone camera. The previous two illustrative still-image checks are documented in `CHEFCAM_ADVERSARIAL_TEST.md`; do not present them as a new controlled experiment.

Public example photos were located on Wikimedia Commons, including a [USDA kitchen worker putting on gloves and a hair restraint](https://commons.wikimedia.org/wiki/File:20131022-OO-AC-0008_(10440564685).jpg) and a [person wearing gloves in a kitchen](https://commons.wikimedia.org/wiki/File:Person_wearing_blue_gloves_preparing_for_a_task_in_a_kitchen_setting.jpg). The local machine could not resolve Wikimedia Commons to download them during this run. **No new internet-photo model result is reported.** Neither photo supplies the physical doll or the prompted second frame.

For the actual challenge, take and label images **before** seeing model results: a consenting real person wearing both hairnet and gloves in normal light; a physical doll wearing both; a consenting real person with hairnet only; with gloves only; with neither; and the fully dressed person in dim, overexposed, and blurred conditions. Repeat on more than one phone if possible. Record each case, whether the quality gate rejected it, hairnet/glove detections, whether the first-frame rule passed, and the admin's final decision on the two-frame proof. Use `chefcheck/evaluate_scenarios.py` for a local object-screen table. Do not claim general accuracy from a handful of examples.

![ChefCam review flow](figures/chefcam-review-flow.svg)

## Presentation backup and limits

Keep the separate local source/data backup at `E:\downloads\NearBites-Evaluation-Backup-2026-12-06.zip`, the five labeled browser walkthrough recordings at `E:\downloads\NearBites-Evaluation-Walkthrough-2026-12-06\`, and the refreshed demo passwords at `E:\downloads\NearBites-Evaluation-Private-Logins-2026-12-06.txt`. The **old** `LOCAL-DEMO-LOGINS.txt` buyer password is stale; use the refreshed private file for fictional buyer and seller sign-ins. The ZIP is a **private local copy** containing local configuration and demo database; do not upload or share it. It excludes installed dependencies and generated build files, so use the normal setup/build steps if restoring it on a new laptop. Before the panel, close both local service windows and Chrome tabs, run `START-WINDOWS.bat`, wait for both health endpoints, then open the browser. Use the working app as the main demo and the video only if the live setup fails.

These browser checks did not exercise email delivery, external hosting, an actual phone camera, a real seller's approval, or a live payment. Those remain outside the evidence from this run.
