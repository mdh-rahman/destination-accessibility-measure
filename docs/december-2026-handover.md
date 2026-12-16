# December 2026 accessibility handover

This update provides 12 new AM series across 13,189 H3 resolution-8 origins:
nine 15-minute transit/walk access indicators, one count across the nine current
destination types, and third-nearest urgent care/clinics times for driving and
transit/walk. The complete snapshot preserves the 61 earlier series (73 total).

## Reproduction

The nearest times already support the 15-minute threshold, inclusive. No new
routing or facility classification is needed. Calculate the missing clinic
measures from the existing matrices:

```sh
Rscript workflows/03_accessibility/run_accessibility.R --scenario urgent_care_clinic_third_nearest --mode drive --period am_peak --reuse-matrix case-studies/austin/outputs/working/urgent_care_clinic_nearest/drive/am_peak/travel_matrix_subset.csv
Rscript workflows/03_accessibility/run_accessibility.R --scenario urgent_care_clinic_third_nearest --mode walk_transit --period am_peak --reuse-matrix case-studies/austin/outputs/working/urgent_care_clinic_nearest/walk_transit/am_peak/travel_matrix_subset.csv
python3 workflows/04_shared_data/build_december_access_update.py --root DAM_ROOT --baseline NOVEMBER_SNAPSHOT --output NEW_SNAPSHOT
```

The builder verifies baseline file hashes and source inventory hashes, checks all
origin keys, and independently reconstructs the clinic third-order statistic
from retained OD times. Build from committed source for a matched handover.

## Integrating into the Austin team repository

1. Set `DAM_DATA_DIR` to the new complete shared snapshot.
2. Copy `snapshot` and `source_commit` from
   `accessibility/december_update/integration_settings.json` into
   `config/benefits.yml`. The snapshot date follows UTC creation time because
   the team importer validates it.
3. Add `15` to `budgets.walk_transit`; existing nearest-time inputs support it.
4. Keep current center and clinic mappings. Use
   `urgent_care_clinic_third_nearest` with `facility_count__3` for clinic variety;
   `grocery_third_nearest` with the same measure ID supplies grocery variety.
   The older `urgent_care_third_nearest` uses the historical inventory.
5. Rebuild the relevant benefit outputs and dashboard through the team's pipeline.

`origin_access_review.csv` supplies nearest transit times, 15-minute flags,
current type counts, third-nearest times, and choice flags at 5/10/15 minutes
driving and 15/30/45 minutes transit. These flags do not award bonus points.
Profile changes, bonus weights, and dashboard controls remain downstream settings.

Join by H3 ID to the team's current 1,029-cell geography. The inherited DAM
`in_austin` flag represents 887 full-purpose origins and should not define the
team dashboard boundary. Historical equity summaries remain historical.

The routing inputs remain July 13, 2026 AM, archived CapMetro/OSM transit, p50
travel time, 20-minute walking limit, and 90-minute total trip cap. Driving uses
the existing ArcGIS AM matrix capped at 60 minutes. Modeled non-reach is zero
for a shorter-threshold indicator while its continuous time remains unavailable.
This update does not refresh transit schedules or publish new dashboard scores.

Data remain in the controlled shared folder; GitHub holds code and documentation.
