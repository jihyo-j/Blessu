# Experiments

One directory per paper figure (`figNN_*`) or text-only experiment (`secN_*`). Each holds:
- the result files the figure or text was drawn from;
- the gnuplot source;
- a `regen.sh` that re-draws the figure from those results;
- a README listing the runner scripts and every number the paper quotes from it.

Figure numbers follow the manuscript named in `claims.source`.

```
exp/
├── claims.csv          every paper number → (result file, row(s), column[, min|max|…]) or a formula over other claims
├── claims.source       which manuscript the "paper" values were transcribed from
├── verify.cpp          checks claims.csv against */results  (make verify)
├── common/
│   ├── verify.h        header-only checker: CSV reader, row selectors, aggregates, derived-claim expressions
│   └── plot/           shared gnuplot style (common.gp) and legend tools
├── MATRIX.md           paper item → experiment directory → number of claims
├── DATA.md             every dataset the runners read: files, sizes, splits, provenance, embedding scripts
├── figNN_*/  secN_*/
│   ├── README.md       what was run, which result file backs which claim, caveats
│   ├── results/        result CSV/JSON copied verbatim from the original runs
│   └── plot/           NAME.gp, NAME.dat, builders, regen.sh
├── sec2_3_analysis/    the Secs 2-3 workload-analysis harness (exhaustive scoring; Figs 2-4, Tables 2-3)
├── supplementary/      measured but not in the paper
├── data_prep/          embedding generation for the BEIR text-embedding-3 sets
├── scripts/            the runners, flat: they import and call each other by file name
├── baselines/          every compared system: pinned upstream commit + our patch (README.md)
├── envs/               conda environment specs (base / hnsw / rabitq-cfr)
├── smoke/              synthetic end-to-end run (make smoke)
├── tools/              gen_claims.py, gen_readmes.py, setup_workspace.sh, relocate_paths.sh
└── env.sh              toolchain, external systems and data locations
```

## Three levels of reproduction

**1. Verify the numbers (seconds, needs only g++).** `make verify` checks 333 claims transcribed from the manuscript (revision v46, see `claims.source`),
covering Secs 1–6 and Appendix B:
- numbers printed in the text and tables;
- ranges, which are checked as the min/max over the rows they summarise;
- ratios and percentages, which are recomputed from the measured values they reference;
- corpus-wide counts and medians (e.g. "14 of 16", "58 of 74"). These are computed by
  `scripts/summarize_full16.py` from the 16-configuration tables.

A claim passes when its value is within one unit of the last printed digit; counts ("14 of 16") must match exactly.

Current status: **320 / 333**. Every failure is a place where the manuscript and the data disagree; they are listed
below.

**2. Re-draw the figures (a minute; gnuplot ≥ 5.4, python3 + numpy).** `make plots` runs every `regen.sh`. For Figs 14 and 18 this replaces the as-printed `.dat` with the data version.

| Figures | Result |
|---|---|
| Figs 5, 7(b), 9, 10–12, 15–17, 20, 21 | The regenerated `.dat` (and the Fig 9/20/21 panel files) are identical to the ones behind the printed figures. |
| Fig 19 | Rebuilt from the text-embedding-3-small colocation run (`results/msmarco_te3small1536_adcbq_colocation_ef256_t24/`). It replaces the printed figure, which was drawn from an earlier run. |
| Fig 14 | Only the printed TurboQuant curve of panel (a) is stale (80 pages/query; the data give 120). No stored file holds the 80-page curve; `regen.sh` rebuilds the panel from the data. |
| Fig 18 | One point is stale: RaBitQ-1bit at 50M is drawn at the earlier RaBitQ-7bit value (0.9852). `regen.sh` rebuilds it from the 1-bit run (0.9878). |
| Fig 8 | Rebuilt from the graph-construction run. The printed curves have the same Recall@10 at every efSearch; QPS varies between measurements by up to ~20 %. |
| Fig 7(a) | Rebuilt from the Sec 2-3 harness's per-query ranks (`fig07_adc_lut/remeasure_preserve.sh` re-measures them from the raw vectors). |
| Fig 11(b) | Rebuilt from the calibration-analysis run, re-scored against the exact GT; every printed number reproduces. |
| Fig 13 | BBQ and TurboQuant as before; the Faiss PQ curve is drawn from `fig13_bbq_vs_tq_same_calibration/results/faiss_pq/` (same calibration policy). |

**3. Re-run the experiments (days; the paper's hardware and data).** The original testbed:
- 2 × Intel Xeon Gold 6442Y (AVX-512)
- 1 TiB DDR5
- Samsung PM1743 NVMe
- Ubuntu 24.04, Linux 6.8

```bash
# FAISS: upstream facebookresearch/faiss 46def469, no patch (baselines/patches/faiss/README.md)
# data:  DATA.md (embeddings: data_prep/beir_embeddings)
source exp/env.sh                 # edit the roots first
exp/tools/relocate_paths.sh       # rewrite every original absolute path in exp/scripts to the env.sh roots
make workspace                    # exp/experiment/ layout, BBQ binaries, patched RaBitQ headers and Qdrant
python3 exp/experiment/<runner>.py             # see each README for its runners
```

## Paper ↔ data

### Claims that fail `verify`

These are the manuscript's errors, or numbers no result file supports.

| claim | where | paper | data |
|---|---|---|---|
| F9.27–28 | Sec 6.2 | RaBitQ-SSD at "9–20× lower throughput" at 0.99 | 3.1–27.5× (median 9.1×), on either GT |
| F18.12 | Fig 18(a) | RaBitQ-1bit at 50M drawn at 0.9852 | 0.9878. 0.9852 is the RaBitQ-7bit value at 50M in `frozen_adcbq_vs_rabitq_c16_comparison.csv`, left over when the series was switched to the 1-bit run. |
| ABS.1–2 | Abstract | BBQ is faster "in 58 of 74 equal-code-size settings" | 59 of 75. 58 of 74 is the count on the supplied GT; on the exact GT both BBQ and TurboQuant reach 0.995 on MS MARCO Qwen-1024, which adds one cell (BBQ 612 QPS, fastest). |
| AB.9 | App B | NQ BGE TurboQuant 416 QPS at 0.995 | 352.8 in the table the figures were drawn from. 416 comes from the later rerun of that curve (see below). |
| S3.18–19 | Sec 3.1 | η orders p95 R* with Spearman 0.921 over 90 (configuration, quantizer) pairs | 0.957 over 133 pairs, from `src/tables.py` `diagnostics()` on the 18 configurations without ada-002 (0.959 over 153 with them). The ADC-BQ value of the same sentence (0.912) reproduces. The 90-pair set cannot be recovered. |
| F19.1–5 | Sec 6.5 / Fig 19 | 16 KB @ 50 % DRAM: 112.2 → 170.6 QPS (+52.0 %), graph page hit ratio 57.6 % → 75.1 % | 157.0 → 200.1 QPS (+27.5 %), 57.1 % → 71.9 %. The printed numbers are the 16 KB @ 50 % cells of the superseded run on the OpenAI ada-002 MS MARCO file (`msmarco_openai1536`, removed in commit 886f301: 112.22 → 170.56 QPS, 0.577 → 0.751). The new run uses the Table 5 text-embedding-3-small set. Its largest gain is +53.7 % at 16 KB @ 25 %; colocation wins in all 12 cells (+11.5 % to +53.7 %). |

### Mixed sources

- **Figs 9/20 vs the text.** The figures were drawn from `fig09_20_overall_t1/results/recall_qps_as_printed_t1.csv`.
  Four curves were later re-measured with 20 points:
  - NQ BGE TurboQuant and PQ;
  - MS MARCO Qwen OPQ;
  - DBpedia E5 TurboQuant.

  The rerun is `recall_qps_all_latest_t1.csv`. The text uses both versions: Sec 6.2 ("DBpedia E5 TurboQuant 201";
  "all eight" at 0.995) matches the printed table, while Appendix B (AB.9) matches the rerun. Use one version
  throughout.
- **Ground truth.** The supplied GT of MS MARCO Qwen-1024 is wrong at rank 10 for 2.6 % of the test queries. Revision
  v46 re-scores that configuration against the exact FP32 cosine GT: the `*.gtfix.csv` tables (Figs 9, 11–15, 21 and
  Sec 6.3) keep every measured QPS, read and page count and replace only Recall@10. Each `regen.sh` draws the exact-GT
  version by default (`GT=legacy ./regen.sh` restores the supplied-GT figure). The Sec 1 HNSW-vs-IVF sentence was re-measured on the exact GT
  as plain candidate generation with a full FP32 rerank (`sec1_hnsw_vs_ivf/`, claims I.1–I.5). The text still prints supplied-GT
  operating points in these places, and the claims check them against the supplied-GT files:
  - Sec 4 and Fig 5 (S4.*, F5.*): the fixed-R operating points (ADC-BQ R = 120, TurboQuant R = 80 on MS MARCO).
  - Fig 13, the Faiss PQ curve on MS MARCO: no result IDs were stored, so it stays on the supplied GT next to the
    exact-GT BBQ and TurboQuant curves.
  - Figs 17–18 (10M–100M) use their own GT files, which were not checked.
  - Three other configurations have rank-10 errors in their supplied GT (MS MARCO E5-4096, DBpedia Qwen-1024, DBpedia
    E5-4096) and were not re-scored; five more (MS MARCO BGE-1024 and the four OpenAI-1536 sets) are exact under inner
    product but not under cosine, because their stored vectors are not unit-norm.

### Sieun Kim's evidence bundle

`supplementary/sieun_evidence/` re-derives the Sec 3 and Sec 6.2/6.6 aggregates from the same files (its five transcripts regenerate byte-identically here). Its definitions of the d/8-byte cell counts are in `scripts/summarize_full16.py` (claims ABS.1–2). `NOTES.md` there lists where this repository reads its `CLAIMS.md` differently.

### Statements not checkable from any stored result

| Where | Statement |
|---|---|
| Sec 3.2 | text-embedding-3-large width sweep (3072D p95 R* 17–31) |
| Sec 3.2 | Haar-rotation sweep (25,123 → 21) |
| Sec 3.2 | whitening (c_Q 0.74–0.76 on DBpedia) |
| Sec 6.2 | OPQ "fewer candidates than PQ and still slower in 12 of 16" (the definition is not stated) |
| Sec 6.5 | BBQ's 31.3 GiB index footprint (RaBitQ-7bit's 105.1 GiB is recorded) |

### Comparisons that hold but deserve qualification

| Where | Qualification |
|---|---|
| Fig 13, NQ "2.01×" | Compares BBQ at ef = 512 with TurboQuant at ef = 1024. At the same ef = 512, TurboQuant gets 654 QPS at Recall@10 0.9963. |
| Fig 17, "1.98× at 100M" | TurboQuant's best QPS at 0.99 is not monotone in scale (237 / 457 / 273 at 10M / 50M / 100M). |
| Fig 18 | TurboQuant inserts faster than BBQ at 10M, 30M and 100M. |
| Sec 5.3 vs runs | ef_search is selected on the test queries: every split is calibration + test, with no separate tuning set. |
| Sec 6.1 | "FAISS 1.14.1" is the unreleased upstream commit `46def469` (version string 1.14.1). |

## Provenance notes

- **BBQ core.** `bbq/src/bbq_hnsw.cpp` is the 2026-11-23 source. It adds the compile-time
  `ADCBQ_FORCE_FP32_DIRECT_SCALAR` switch, used only by the LUT ablation (Fig 7(b)). The query bit-width variant is
  `scripts/faiss_fpgraph_packed_asym_bq_hnsw_intquery.cpp`. Both build on upstream FAISS.
- **BBQ binaries.** The binaries used in the paper runs were built from successive snapshots of
  `bbq/src/bbq_hnsw.cpp`. Fig 8 used the 2026-09-29 snapshot.
- **Online insertion.** `bbq/src/bbq_dynamic_insert.cpp` (Fig 18) was built on 2026-11-18. Its call into the core was
  updated for an argument added on 2026-11-19, keeping the same behaviour.
- **Baseline drivers.** `scripts/faiss_hnsw_bq_budget_paged_codes.cpp` and
  `scripts/faiss_fp_hnsw_resident_from_binary_graph.cpp` were edited after the paper runs.
- **Secs 2–3.** The harness (`sec2_3_analysis/`), the Fig 9/20 source table and the embedding scripts
  (`data_prep/beir_embeddings/`) are Sieun Kim's. They are included with her permission.
- **Orchestration.** Scripts such as queue supervisors, `wait_*` and `resume_*` are left out; no runner imports or calls
  them.

Fig 1, Fig 6 and Table 1 involve no measurements.
