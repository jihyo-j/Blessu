# Experiments

One directory per paper figure (`figNN_*`) or text-only experiment (`secN_*`). Each holds the result files the figure
or text was drawn from, the gnuplot sources with a `regen.sh` that re-draws the figure from those results, and a
README naming the runner scripts and every number the paper quotes from it. [`MATRIX.md`](MATRIX.md) maps each paper
item to its directory.

```
exp/
├── claims.csv          every paper number -> (result file, row selector, column[, aggregate]) or a formula over other claims
├── claims.source       the manuscript revision the expected values were transcribed from
├── verify.cpp          checks claims.csv against */results (make verify); common/verify.h is the checker
├── MATRIX.md           paper item -> experiment directory -> number of claims
├── DATA.md             every dataset the runners read: files, splits, provenance
├── figNN_*/  secN_*/   README.md, results/ (verbatim outputs of the runs), plot/ (sources + regen.sh)
├── sec2_3_analysis/    workload-analysis harness of Secs 2-3 (exhaustive scoring; Figs 1-4, Tables 2-3)
├── scripts/            the runners, in one flat directory because they import each other; bbq_env.py holds the paths
├── baselines/          every compared system: pinned upstream commit + our patch (README.md)
├── data_prep/          OpenAI embedding generation for the BEIR sets
├── envs/               conda environment specs (base / hnsw / rabitq-cfr)
├── smoke/              synthetic end-to-end run (make smoke)
├── tools/              build_faiss.sh, setup_workspace.sh (make workspace), gen_readmes.py
├── common/plot/        shared gnuplot style and the legend generator
└── env.sh              toolchain, compared systems and data locations
```

## Three levels of reproduction

**1. Check the numbers (seconds; a C++17 compiler).** `make verify` checks the 334 numbers of the manuscript named in
`claims.source` (Secs 1-6 and Appendix B) against the stored results:
- numbers printed in the text and tables;
- ranges, checked as the min/max over the rows they summarise;
- ratios and percentages, recomputed from the measured values they reference;
- corpus-wide counts and medians (e.g. "14 of 16"), computed by `scripts/summarize_full16.py` from the
  16-configuration tables.

A claim passes when its value is within one unit of the last printed digit; counts must match exactly. Each
`fig*/README.md` lists its claims. The ones that currently fail are listed under
[Manuscript and stored data](#manuscript-and-stored-data).

**2. Re-draw the figures (a minute; gnuplot >= 5.4 with Liberation Sans, python3 + numpy).** `make plots` runs every
`regen.sh`. The regenerated `.dat` and panel files are identical to the committed ones (`make check-clean` confirms).

**3. Re-run the experiments (days; the paper's hardware and data).** The testbed was 2 x Intel Xeon Gold 6442Y
(AVX-512), 1 TiB DDR5, a Samsung PM1743 NVMe SSD, Ubuntu 24.04 with Linux 6.8.

```bash
# 1. data: exp/DATA.md lists every file; put them under one root on the NVMe SSD under test
export BBQ_DATA_ROOT=/mnt/nvme/bbq-data       # or set BBQ_DATA / BBQ_DATA2 / BBQ_DATA3 / ANN_BENCH_DATA separately
# 2. toolchain and compared systems
make faiss                                    # upstream FAISS 46def469 -> third_party/faiss
#    baselines/README.md: clone each system at its pinned commit under third_party/ and apply its patch
#    conda env create -f exp/envs/{base,hnsw,rabitq-cfr}.yml   (CONDA_ROOT defaults to `conda info --base`)
source exp/env.sh
make workspace                                # exp/experiment/: runner layout, BBQ binaries, RaBitQ-Library v0.5.1, Qdrant
python3 exp/experiment/<runner>.py            # each figure's README names its runners
```

The runners read every location from the environment through `scripts/bbq_env.py` (defaults: `third_party/` and
`data/` in this repository); none contains a machine-specific path. They write their outputs under
`exp/experiment/<run>/`, in the layout copied into each `results/` directory.

## Ground truth

The supplied ground truth of MS MARCO Qwen-1024 is wrong at rank 10 for 2.6 % of the test queries. That configuration
is scored against the exact FP32 cosine ground truth: the `*.gtfix.csv` tables (Figs 9, 11-15, 21 and Sec 6.3) keep
every measured QPS, read and page count and replace only Recall@10. Each `regen.sh` draws the exact-GT version
(`GT=legacy ./regen.sh` uses the supplied GT). Three places are on the supplied GT because their result IDs were not
stored: Sec 4 / Fig 5 (the fixed-R operating points), the Faiss PQ curve of Fig 13 on MS MARCO, and Figs 17-18, which
use their own GT files.

## Manuscript and stored data

`make verify` reports 331 of 334 claims; the 3 below differ from the stored data.

The MS MARCO and DBpedia BGE configurations are BGE-M3 (exp/DATA.md); they replaced the earlier BGE-1024 / BGE-large sets
after revision v47. The claims that depend on them (F9.2, F9.10-11, F9.25, F9.27-28, F9.31-40, F9.51-53, ABS.1, F21.3,
F21.15-16) carry the re-measured values; `claims.source` names the revision.

| claim | where | manuscript | stored data |
|---|---|---|---|
| S3.18-19 | Sec 3.2 | Spearman 0.921 over 90 (configuration, quantizer) pairs | 0.957 over 133 pairs (`sec2_3_analysis/results/sec3_derived.csv`) |
| AB.9 | App B | NQ BGE TurboQuant 416 QPS at 0.995 | 352.8 in the table Fig 20 is drawn from; 416 is in the later rerun table (`recall_qps_all_latest_t1.csv`) |

Statements that `verify` does not check because no stored result holds them: the text-embedding-3-large width sweep
(Sec 3.2, 3072D p95 R* 17-31), the Haar-rotation sweep (Sec 3.2, 25,123 -> 21), the whitening result (Sec 3.2, c_Q
0.74-0.76 on DBpedia), "OPQ refines fewer candidates than PQ and is still slower in 12 of 16" (Sec 6.2), and BBQ's
31.3 GiB index footprint at 100M (Sec 6.5).

## Provenance

- **BBQ.** `bbq/src/bbq_hnsw.cpp` is the source of every BBQ binary of the paper runs; `make workspace` builds it under
  the binary names the runners call. `ADCBQ_FORCE_FP32_DIRECT_SCALAR` (compile time) is used only by the LUT ablation
  of Fig 7(b); the query bit-width variant of Sec 5.1 is `scripts/faiss_fpgraph_packed_asym_bq_hnsw_intquery.cpp`.
  Online insertion (Fig 18) is `bbq/src/bbq_dynamic_insert.cpp`.
- **FAISS.** "FAISS 1.14.1" in Sec 6.1 is upstream commit `46def469` (version string 1.14.1); no patch is needed
  (`baselines/patches/faiss/README.md`).
- **Secs 2-3.** The harness in `sec2_3_analysis/` and the embedding script in `data_prep/beir_embeddings/` produced
  the Sec 2-3 measurements and the BEIR text-embedding-3 vectors.
- **Splits.** Every dataset is split into calibration and test queries (seed 11); `ef_search` is chosen on the test
  queries.

Fig 6 and Table 1 involve no measurements. Fig 1 is drawn by `sec2_3_analysis/plot/fig1/` from Hugging Face download counts and
the survey of 40 VLDB papers.
