# Declared surplus listings

Updated 6 December 2026. A seller with an approved kitchen can mark a new dish listing as extra portions already prepared. The form asks when it was prepared and the latest time a buyer may order. The server requires preparation within the previous 24 hours and a future order deadline no more than 24 hours after preparation. It sends the listing through the existing camera photo and admin review process.

Approved surplus listings disappear from public dish discovery after their deadline. The buyer cannot add them to a cart card after expiry, and the server checks the deadline again when quoting and placing an order. The atomic stock decrement also checks the deadline so a race at the cutoff cannot create an order. Updating stock cannot reopen an expired surplus listing. Weekly subscription menus accept only approved non-surplus dishes.

This is a **seller-declared availability window**, not a food-safety rule. It does not establish the actual preparation time, temperature control, suitability for eating, or how many portions would have been discarded. NearBites has no measured food-waste reduction result. The food photo and admin decision are separate evidence with their own limits.

Local verification: a fresh SQLite database migrated to the new Alembic head; unit checks covered valid and invalid windows, available surplus checkout, and checkout rejection after expiry. The frontend production build passed. `START-WINDOWS.bat` runs the migrations at backend startup.
