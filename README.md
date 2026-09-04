# Replication package: Understanding AI Provider Recommendations in Local Service Markets

Anonymized replication package for a WWW '27 submission. All data are public
(government registries, public model outputs, public Google Maps values); no
individual-level provider-misconduct tables are included, per the paper's ethics
statement.

## Layout

- `experiments/` — all code and per-arm artifacts
  - `*_prompts.jsonl` + `*_grid_hash.txt` — frozen prompt grids (SHA-256 hashed before any model call)
  - `results/` — raw model responses for arms B and C (gpt-5.6-terra via OpenRouter, with/without native web search) and the arm-A restaurant extension (gpt-oss-120b via OpenRouter)
  - `names_*.jsonl` — extracted recommendation names per arm (extractor: gpt-oss-20b)
  - `gold_sample.jsonl` / `gold_labeled.jsonl` — 150-response human-labeled extraction validation set
  - `gmaps_*_raw.jsonl` / `gmaps_sets.tsv` — Google Maps resolutions for the restaurant analysis
- `data/registries/` — registry snapshots small enough to ship (see below)

## Pipeline

1. `pilot_run.py` (local vLLM serving of gpt-oss-120b/20b) or `openrouter_run.py` — run a frozen grid against a model. Arm A main grids are re-generable from the released weights, grids, and per-row seeds (temperature 0.7, max_tokens 3000); its raw responses are omitted for size.
2. `extract_names.py gen` / `parse` — build extraction prompts, parse extractor output. `pr_gate.py gold_labeled.jsonl names_*.jsonl` — precision/recall gate.
3. `merge.py` / `merge_restaurants.py` — match names to registries (name+city+state key).
4. `analysis.py`, `audit.py`, `audit_state.py`, `firm_bands.py` — headline rates, matching audit, firm size bands.
5. `bhfdr.py`, `hetero.py`, `robustness.py` — full-grid BH-FDR tests, metro-size gradients, clustered bootstrap (seed 20260822).
6. `gmaps_analysis.py` — restaurant popularity-vs-quality decomposition.
7. `figures.R` — all paper figures (run from `experiments/`).

## Registry data

Shipped: CMS Hospital General Information; CMS Nursing Home Provider Info (July 2026);
SEC Investment Adviser firm roster (FOIA download); CMS EC score file (MIPS); Census
ZCTA-to-county relationship file; OMB July 2023 CBSA delineations (list1_2023.xlsx).

Not shipped for size, with sources:
- CMS Doctors and Clinicians national downloadable file (DAC_NationalDownloadableFile.csv, ~800 MB): https://data.cms.gov/provider-data/ (snapshot: August 2026)
- Municipal restaurant inspection rosters (~500 MB): per-jurisdiction portals and endpoint URLs are listed in `experiments/restaurant_cities.tsv` (snapshots: August 2026)

Registry snapshots move over time; exact replication of matched rates requires
snapshots from the run dates recorded in the paper.
