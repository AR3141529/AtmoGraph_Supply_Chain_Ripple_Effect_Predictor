# Sectivia supply-chain relations - Data Quality & Preparation Report
*(generated automatically by `sectivia_pipeline.py`; reference date 2026-11-16)*

## 1. What the data is
A **directed edge list**: each row says *"supplier A supplies customer B"*, with sector/segment labels and an evidence source.
Raw shape **556 rows x 14 columns**; after cleaning **556 edges** between **382 unique companies**
(136 only supply, 142 only buy, 104 do both).
All 14 raw columns are text/categorical - **there is no numeric column and no target variable**.

## 2. Column dictionary
| column | origin | type | meaning |
|---|---|---|---|
| supplier_id | raw | text (key) | Lower-case unique ID of the company that SUPPLIES (the source node of the edge). |
| supplier_ticker | raw | text | Stock ticker of the supplier. Missing only for private companies (SpaceX). |
| supplier_name | raw | text | Display name of the supplier. |
| customer_id | raw | text (key) | Lower-case unique ID of the company that BUYS (the target node of the edge). |
| customer_ticker | raw | text | Stock ticker of the customer. |
| customer_name | raw | text | Display name of the customer. |
| sector | raw | categorical | Shared sector of both companies. Filled ONLY when supplier_sector == customer_sector; empty means the edge is cross-sector (structural missing, not an error). |
| supplier_segment | raw | categorical (54 levels) | Finer industry segment of the supplier (nested inside supplier_sector). |
| customer_segment | raw | categorical (58 levels) | Finer industry segment of the customer. |
| supplier_sector | raw | categorical (8 levels) | Broad sector of the supplier. |
| customer_sector | raw | categorical (8 levels) | Broad sector of the customer. |
| what | raw | free text | One-line description of what is supplied. |
| source | raw | free text | Evidence document name + date (10-K, 8-K, press release, case study ...). |
| url | raw | text (URL) | Link to the evidence document. |
| is_cross_sector | derived | binary | 1 if supplier_sector != customer_sector (replaces the misleading 'Unknown' sector). |
| shared_sector | derived | categorical | `sector` with missing replaced by 'cross_sector'. |
| supplier_has_ticker / customer_has_ticker | derived | binary | 0 for private / unlisted companies. |
| is_reciprocal | derived | binary | 1 if the reverse edge (customer -> supplier) also exists. |
| same_segment | derived | binary | 1 if supplier_segment == customer_segment. |
| source_type | derived | categorical | sec_10k / sec_8k / press_release / case_study / other_publication ... |
| is_primary_filing | derived | binary | 1 if the evidence is an SEC filing (strongest evidence quality). |
| evidence_year | derived | numeric | Year of the evidence (from `source`, else from the SEC accession number in `url`). |
| evidence_year_origin | derived | categorical | source_text / sec_accession / missing - where evidence_year came from. |
| url_domain | derived | categorical | Domain of the evidence URL. |
| relationship_type | derived | categorical | Rule-based class of the supply relationship, extracted from `what`. |
| mentions_number | derived | binary | 1 if the `what` text mentions a quantity (MW, millions, counts). |
| capacity_mw | derived | numeric | Megawatts mentioned in `what` (power deals only). |

## 3. Data-quality checks (run on the raw file)
| check | issues_found | status | detail | action_taken |
|---|---|---|---|---|
| Expected 14 columns present | 0 | PASS | 14 columns, 556 rows | none needed |
| Missing values in `supplier_ticker` | 5 | ISSUE | 5 of 556 rows (0.9%) | flag + explicit 'NO_TICKER' label |
| Missing values in `sector` | 162 | ISSUE | 162 of 556 rows (29.1%) | structural: handled via is_cross_sector flag |
| Missing values in all other columns | 0 | PASS | 12 other columns are 100% complete | none needed |
| `sector` is null  <=>  supplier_sector != customer_sector | 0 | PASS | 162 nulls = 162 cross-sector edges -> missingness is STRUCTURAL (not random) | replaced 'Unknown' idea with is_cross_sector flag + 'cross_sector' label |
| Leading/trailing/double whitespace | 0 | PASS | checked every text cell | stripped + collapsed |
| IDs not lower-case / unexpected characters | 0 | PASS | ids must be lower-case alphanumerics | lower-cased |
| Tickers with lower-case/odd characters | 0 | PASS | odd tickers: [] | upper-cased (e.g. MOG.A is valid) |
| Exact duplicate rows | 0 | PASS | full-row duplicates | none to drop |
| Duplicate (supplier, customer) pairs | 0 | PASS | same relationship listed twice | would keep first |
| Self-loops (company supplies itself) | 0 | PASS | supplier_id == customer_id | would drop |
| Reciprocal edges (A->B and B->A) | 8 | INFO | 4 company pairs supply each other (creates cycles in the graph) | kept (real), flagged with is_reciprocal |
| Same company ID with conflicting name/sector/segment | 0 | PASS | checked across supplier AND customer roles | none needed |
| Segments that belong to more than one sector | 0 | PASS | segment should nest inside a sector | none needed |
| URLs not starting with http(s) | 0 | PASS |  | none needed |
| Rows sharing the same evidence URL | 248 | INFO | 152 repeated URLs - one filing often documents several edges (normal) | kept; informational |
| `source` with no year in text | 6 | ISSUE | 1.1% of rows | fallback: year from SEC accession number in URL, else impute + flag |
| Evidence year outside 2015..ref year | 0 | PASS | range 2019-2026 | none needed |
| `what` text too short / truncated ('...') | 0 | PASS | length 22-106 chars | none needed |
| Repeated `what` descriptions | 32 | INFO | 534 unique of 556 (templated descriptions, normal) | informational |
| Segments with fewer than 5 rows | 8 | INFO | 61 segments total -> sparse for one-hot encoding | use frequency encoding for segments; keep 8-level sector one-hot |
| No numeric / target column in raw data | 1 | BLOCKER | no delay, lead-time, volume, $ value or disruption label | must come from SynDelay / disruption datasets; see ML-readiness section |

**Overall verdict:** the data is structurally very clean (no duplicates, no self-loops, no conflicting company attributes, all URLs valid, all IDs consistent).
The only "missing" data are the 162 `sector` blanks (not an error - they encode cross-sector edges) and 5 tickers (SpaceX is private).
The real quality limitations are about **coverage and labels**, not dirt - see section 7.

## 4. Missing-value handling (and why)
| Column | Missing | Real cause | Treatment |
|---|---|---|---|
| `sector` | 162 (29%) | **Structural**: filled only when supplier_sector == customer_sector. Verified with an assertion on all rows. | Dropped and replaced by `is_cross_sector` (0/1) + `shared_sector` label `cross_sector`. Imputing "Unknown" or the mode would have destroyed the signal. |
| `supplier_ticker` | 5 | All SpaceX (private company, no ticker). | 'NO_TICKER' + `supplier_has_ticker` flag. |
| evidence year (derived) | 6 after recovery | Some sources name no date (case studies). 0 years recovered from SEC accession numbers in the URL. | Left missing in the clean table; **median-imputed + `evidence_year_missing` flag only in the ML table.** |

## 5. Cleaning log
- Stripped whitespace and collapsed repeated spaces in all 14 text columns.
- IDs lower-cased, tickers upper-cased (keys stay consistent for joins with AnonNet / SynDelay).
- Removed 0 duplicate / self-loop edges (556 -> 556 rows).
- `sector` was null exactly on cross-sector edges -> replaced with `is_cross_sector` (0/1) and `shared_sector` ('cross_sector' label). No information was invented.
- Missing supplier tickers (all SpaceX, a private company) -> 'NO_TICKER' + `*_has_ticker` flag.
- Added English sector labels (original Scandinavian codes kept).
- Parsed `source` -> source_type, year, month; recovered 0 missing years from SEC accession numbers in `url`; 6 rows remain without a year (flagged, imputed only in the ML table).
- Derived relationship_type (rule-based keywords on `what`), mentions_number, capacity_mw.

Deliberately **not** done (and why):
- No outlier removal - there are no numeric measurements; long descriptions are not errors.
- No scaling / one-hot of the clean tables - those are modelling steps that must be fitted on the *training split only*. They are applied in the separate ML tables / pipeline.
- No `what_length` / `what_word_count` features - they carry no supply-chain meaning.

## 6. Key EDA findings
- **Cross-sector edges: 29%** of relationships (162). Largest cross-sector flows: Energy -> AI & Tech (28), AI & Tech -> Defense & Space (25), Energy -> Raw Materials (10), AI & Tech -> EV & Mobility (8), AI & Tech -> Healthcare (8), AI & Tech -> Industrials (8).
- **Hubs as suppliers:** Amazon (27), Nvidia (18), Alphabet (15), Microsoft (15), Visa (11).
- **Hubs as customers:** Amazon (21), Microsoft (16), Boeing (15), Lockheed Martin (15), Meta Platforms (15).
- **Largest downstream reach (systemic companies):** Arm Holdings (116), Cadence Design Systems (115), Lumentum (114), Lam Research (114), Woodward (114).
- **Network shape:** 11 weakly-connected components; the largest holds 355 of 382 companies (93%). Density 0.0038 (very sparse). Contains cycles: yes (reciprocal pairs).
- **Evidence:** 62% of edges are backed by SEC filings; evidence years 2019-2026, most from 2025-2026.
- **Relationship types** (rule-based): power_energy 90, cloud_compute 80, payments_finance 67, other 66, defense_aerospace 60, chips_hardware 50, telecom_network 35, pharma_health 32, software_services 31, distribution_logistics 24, materials_components 21. `other` = 12%.

Figures are in `figures/`, tables in `tables/`.

## 7. ML-readiness: what is ready and what is NOT
**Ready**
- `edges_ml.csv` (556 rows x 76 numeric features + 2 key columns) and `nodes_ml.csv` (382 rows x 29 features + 1 key).
  Fully numeric, no NaN / inf, one-hot sectors, frequency-encoded segments, graph features included.
- Smoke test passed: a scikit-learn `ColumnTransformer` (binary passthrough, log1p+scale for heavy-tailed counts, scale for the rest) runs on both tables
  (edges -> (556, 76), nodes -> (382, 29), NaN after = 0/0).
- Keys (`supplier_id`, `customer_id`, `node_id`) are kept so you can join SynDelay / AnonNet / disruption data. **Drop them before fitting.**

**NOT possible yet: a supervised "ripple effect" model cannot be trained on this file alone**
1. **No target variable.** There is no delay, lead time, disruption flag, volume or $ value. A model needs something to predict; that must come from the SynDelay / disruption datasets (join on company ID / ticker / name).
2. **Only 556 positive edges, no negatives.** Absent edges are *unknown*, not "no relationship" (the sample is clearly curated - Amazon is both the top supplier and top customer). Link prediction would need negative sampling.
3. **Graph-feature leakage.** `sup_*`/`cus_*` features were computed on the full graph, so they include the very edge being predicted. For link prediction or any edge-level target, call `build_graph_and_nodes()` on the **training edges only** and recompute.
4. **`sim_expected_cascade` is a heuristic** (assumed p=0.5); it is a baseline/benchmark, not ground truth, and is a deterministic function of the other graph features - do not use it as both feature and label.
5. **Small sample / high cardinality.** 556 rows vs 54/58 segments -> segments are frequency-encoded, not one-hot. Split by company or by sector (not randomly by row) to avoid optimistic scores.
6. **`relationship_type` is rule-based** (12% fall in `other`); treat as a noisy feature.

**Realistic next modelling options once labels arrive:** (a) node regression/classification of "impact if disrupted"; (b) edge regression of propagated delay (join SynDelay);
(c) GNN / graph-feature model on this graph; (d) use the cascade simulation as the non-ML baseline to beat.

## 8. Output files
- `data/edges_clean.csv  - cleaned edge table (human readable, all columns)`
- `data/nodes_clean.csv  - one row per company + network features`
- `data/edges_ml.csv     - numeric edge features for modelling`
- `data/nodes_ml.csv     - numeric node features for modelling`
- `data/data_dictionary.csv, data/quality_checks.csv`
- `figures/01..10_*.png, tables/*.csv`
