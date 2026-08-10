"""Central configuration for the aviation entry-effects pipeline.

Design decisions locked per aviation_entry_effects_build_plan.md:
- Time window: 2015 Q1 through the most recent available quarter.
- COVID quarters (2020 Q1 - 2021 Q2) are landed and flagged, never dropped at
  ingestion; the causal sample excludes 2020 Q1 - 2021 Q4 downstream (dbt/estimation).
"""
from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_RAW_DIR = REPO_ROOT / "data" / "raw"
DATA_CACHE_DIR = REPO_ROOT / "data" / "cache"

START_YEAR = 2015
START_QUARTER = 1

# COVID window excluded from causal estimation downstream, NOT from ingestion.
COVID_EXCLUDED_QUARTERS = {
    (2020, 1), (2020, 2), (2020, 3), (2020, 4),
    (2021, 1), (2021, 2), (2021, 3), (2021, 4),
}

DESIGNATED_ENTRANTS = ["WN", "NK", "F9", "G4", "SY", "MX", "B6"]

# Metro-area airport collapsing groups (origin/destination aggregation rule).
METRO_GROUPS = {
    "NYC": {"EWR", "JFK", "LGA"},
    "CHI": {"ORD", "MDW"},
    "WAS": {"DCA", "IAD", "BWI"},
    "SFO_METRO": {"SFO", "OAK", "SJC"},
    "LAX_METRO": {"LAX", "BUR", "SNA", "LGB", "ONT"},
    "MIA_METRO": {"MIA", "FLL", "PBI"},
    "DFW_METRO": {"DAL", "DFW"},
    "HOU_METRO": {"HOU", "IAH"},
}

GCP_PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "")
GCS_BUCKET_NAME = os.environ.get("GCS_BUCKET_NAME", "")
BQ_RAW_DATASET = os.environ.get("BQ_RAW_DATASET", "aviation_raw")

BTS_PREZIP_BASE = "https://transtats.bts.gov/PREZIP"
BTS_DL_SELECT_FIELDS_URL = "https://www.transtats.bts.gov/DL_SelectFields.aspx"

# T-100 Domestic Segment (US Carriers Only) table code, confirmed by
# Content-Disposition filename T_T100D_SEGMENT_US_CARRIER_ONLY on a live
# test download (2026-08-05). This code is not documented anywhere public;
# it was found by testing candidate gnoyr_VQ values against Table_ID=236
# (T-100 Domestic Segment) referenced in community download scripts.
T100_SEGMENT_GNOYR_VQ = "FIM"
T100_SEGMENT_QO_FU146_ANZR = "Nv4+Pn44vr45"

USER_AGENT = "Mozilla/5.0 (research script; aviation-entry-effect project; contact: pjeel5410@gmail.com)"

# T-100 'CLASS' (Service Class) codes, per 14 CFR 291.45(c)(1) — the FAA/DOT
# regulation defining Schedule T-100 reporting, retrieved via Cornell LII's
# mirror of the CFR (law.cornell.edu/cfr/text/14/291.45) on 2026-08-06.
# This study is about competitive entry on scheduled PASSENGER routes, so
# only F is in scope: G and P are cargo-only and never carry a fare-paying
# passenger; L is charter/nonscheduled and doesn't compete on posted fares
# the way scheduled service does. See PROGRESS.md for the measured row
# impact of this filter on the 2015 Q1 smoke-test sample.
T100_SERVICE_CLASS_CODES = {
    "F": "Scheduled Passenger/Cargo",
    "G": "Scheduled All-Cargo",
    "L": "Nonscheduled Civilian Passenger/Cargo",
    "P": "Nonscheduled Civilian Cargo",
    "N": "Nonscheduled Military Passenger/Cargo",
    "R": "Nonscheduled Military Cargo",
}
T100_SCHEDULED_PASSENGER_CLASS = "F"
