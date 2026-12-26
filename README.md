# Replication package: Understanding AI Search Recommendations in Local Service Markets

Anonymized replication package. All data are public (government registries, model
outputs, public Google Maps values). No table here pairs an individual provider with a
disclosure or a rating beyond the public registry files themselves and the public Google
Maps values for restaurants. Model responses and extracted names do contain provider names.

## Layout

- `experiments/`: main analyses. Run every script from this folder (Python 3.12+, R with ggplot2 and patchwork).
  - `*_prompts.jsonl`, `*_grid_hash.txt`: frozen prompt grids (SHA-256 hashed before any model call)
  - `results/`: raw responses for arms B and C (gpt-5.6-terra without/with native web search) and the arm-A restaurant prompts
  - `names_*.jsonl`: extracted recommendation names per arm (extractor: gpt-oss-20b)
  - `gold_sample.jsonl`, `gold_labeled.jsonl`: 150-response human-labeled extraction validation set
  - `gmaps_*_raw.jsonl`, `gmaps_sets.tsv`: Google Maps resolutions for the restaurant analysis
  - `*_out.txt`: aggregate outputs, including every cell of the full-grid tests
- `experiments/followup/`: December 2026 analyses and the generalization runs
  - `raw/`: responses from the further models, the re-run, and fixed retrieval; page text returned with citations is removed, URLs are kept. `rb_gemini_google_c.jsonl` is Gemini with Google Search (December 26, 2026), the run used in the paper; `rb_gemini_c.jsonl` is Gemini with results from Exa
  - `names_rb_*.jsonl`: names extracted from those responses
  - `*_out.txt`: aggregate output of the script with the same name
- `data/registries/`: registry snapshots small enough to ship

## Pipeline

1. `pilot_run.py` (local vLLM serving of gpt-oss-120b/20b) or `openrouter_run.py`: run a frozen grid. Arm A's main grids can be regenerated from the released weights, grids, and per-row seeds (temperature 0.7, max_tokens 3000); its raw responses are omitted for size.
2. `extract_names.py gen` / `parse`; `pr_gate.py gold_labeled.jsonl names_*.jsonl`: extraction and its precision/recall.
3. `merge.py`, `merge_restaurants.py`: match names to registries (name, city, state).
4. `analysis.py`, `audit.py`, `audit_state.py`, `firm_bands.py`: headline rates, matching audit, firm size bands.
5. `bhfdr.py`, `hetero.py`, `robustness.py`: full-grid tests, metro-size gradients, clustered bootstrap (seed 20260822).
6. `gmaps_analysis.py`: restaurant visibility and quality.
7. `figures.R`: all paper figures.

## Follow-up scripts (`python3 followup/<name>.py`)

| Script | Content |
|---|---|
| F1, F3 | size-adjusted firm disclosure ratios; ambiguous matches |
| F2, F10 | paired metro-size gap change; registry entity counts |
| F4, F5 | names existing anywhere in the registry; practice agreement |
| F6, F6v, F6d | existence check of unmatched names; facility re-audit; doctors under the matching rule used in the paper (use F6d for doctors, not F6) |
| F7, F9 | answer-rate decomposition; own-city baselines and reweighting |
| F8, F16 | citation-to-recommendation attribution; citation hosts |
| F11, F12 | extraction validation for arms B and C; dates of disclosed events |
| F13, F14, F15 | within-city restaurants; further CMS hospital measures; template exclusions |
| P_models | robustness runs on other models, over time, and with Exa |
| F17 | wording that admits doubt in doctor answers |
| F18 | effect of the hospital name rule if applied to other domains |
| F19 | government share of citations, by model |
| F20 | nursing-home ratings under looser matching |
| F21 | nursing-home ratings in answers that do and do not cite a government page |
| F22, F23 | doctor matches by metro size against shuffled names, open-weight model and gpt-5.6-terra |
| F24 | rated hospitals and nursing homes per city |
| F25 | doctor estimates net of chance matches |
| F26 | nursing homes rated at or above the local median |

F17 needs the open-weight model's raw responses, which are omitted for size. F5, F6, F6v, F6d, F8, F11, and F12 read or write name-level working files that are kept
private, so their outputs are released but some steps cannot be rerun from this package.

## Registry data not shipped (size)

- CMS Doctors and Clinicians national file (`DAC_NationalDownloadableFile.csv`), HCAHPS (`HCAHPS-Hospital.csv`), and Complications and Deaths (`Complications_and_Deaths-Hospital.csv`): https://data.cms.gov/provider-data/
- Municipal restaurant inspection rosters: portals and endpoint URLs are in `experiments/restaurant_cities.tsv` (snapshots: August 2026)

Registry snapshots change over time, so exact replication needs snapshots from the run dates in the paper.
