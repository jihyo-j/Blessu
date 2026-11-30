# Fig 9 (MS MARCO, DBpedia) + Fig 20 (NQ, Quora): Recall@10-QPS, 16 dataset-embedding configurations x 11 methods, single thread

| | |
|---|---|
| Verify | `make build/verify && ./build/verify --root exp --only F9.`  (70 claims here) |
| Re-plot | `./exp/fig09_20_overall_t1/plot/regen.sh` |

## Re-run the experiment

Needs the datasets of [`exp/DATA.md`](../DATA.md) and `source exp/env.sh && make workspace` (see "Re-run the experiments" in the top-level README). Runners:

- `exp/scripts/build_latest_full16_11methods_t1_csv.py`
- `exp/scripts/build_latest_full16_10methods_t1_csv.py`
- `exp/scripts/build_onebit_t1_combined_csv.py`
- `exp/scripts/run_fp_hnsw_ram_main16_t1_t24.py`
- `exp/scripts/run_openai_beir_11methods_t1.py`
- `exp/scripts/run_diskveclab_full_matrix_adcbq_pool_top10_per_ef.py`
- `exp/scripts/run_diskveclab_full_matrix_mrq_rabitq_ssd.py`
- `exp/scripts/run_onebit_disk_baselines_t1.py`
- `exp/scripts/summarize_full16.py`
- `exp/scripts/run_msmarco_bgem3_campaign.py`
- `exp/scripts/run_dbpedia_bgem3_campaign.py`
- `exp/scripts/build_bgem3_swap_rows.py`
- `exp/scripts/apply_bgem3_swap.py`
- `exp/scripts/run_adcbq_fixed_r_pareto_t1.py`

## Stored results

Result files behind the figure (copied verbatim from the original run):

- `results/bbq_fixed_r_pareto_t1.csv`
- `results/coverage_latest_t1.csv`
- `results/full16_summary_rerun_t1.csv`
- `results/full16_summary_t1.csv`
- `results/full16_summary_t1.gtfix.csv`
- `results/manifest.json`
- `results/mrq_rabitq_ssd_summary_t1.csv`
- `results/recall_qps_all_latest_t1.csv`
- `results/recall_qps_as_printed_t1.csv`
- `results/recall_qps_as_printed_t1.gtfix.csv`
- `results/with_spann_es/coverage_latest_t1.csv`
- `results/with_spann_es/full16_summary_t1.csv`
- `results/with_spann_es/manifest.json`
- `results/with_spann_es/recall_qps_all_latest_t1.csv`

## Claims checked by `verify`

| id | claim | paper |
|---|---|---|
| I.6 | configurations where BBQ beats TurboQuant-1bit @0.99 | 14 |
| I.7 | max speedup over in-memory FP32 HNSW @0.99 | 2.7 |
| F9.1 | BBQ beats TurboQuant @0.99 (configurations) | 14 |
| F9.2 | configurations where both reach 0.995 | 9 |
| F9.3 | ...of which BBQ is faster ('all eight') | 8 |
| F9.4 | BBQ QPS @0.995, NQ Qwen | 1275 |
| F9.5 | TurboQuant QPS @0.995, NQ Qwen | 636 |
| F9.6 | BBQ / TurboQuant @0.995, NQ Qwen (= `F9.4/F9.5`) | 2 |
| F9.7 | BBQ QPS @0.99, MS MARCO Qwen | 1419 |
| F9.8 | TurboQuant QPS @0.99, MS MARCO Qwen | 867 |
| F9.9 | BBQ / TurboQuant @0.99, MS MARCO Qwen (= `F9.7/F9.8`) | 1.64 |
| F9.10 | mean FP32 reads, BBQ (where recorded) | 56.4 |
| F9.11 | mean FP32 reads, TurboQuant | 70 |
| F9.12 | OPQ FP32 reads, Quora Qwen ef=80 | 30 |
| F9.13 | PQ FP32 reads, Quora Qwen ef=80 | 80 |
| F9.14 | OPQ QPS, Quora Qwen ef=80 | 980 |
| F9.15 | PQ QPS, Quora Qwen ef=80 | 1886 |
| F9.16 | PipeANN max Recall@10, MS MARCO Qwen | 0.995 |
| F9.17 | BBQ max Recall@10, MS MARCO Qwen | 0.997 |
| F9.18 | DiskANN-PQ QPS @0.99, MS MARCO Qwen | 43 |
| F9.19 | DiskANN-RaBitQ QPS @0.99, MS MARCO Qwen | 41 |
| F9.20 | PipeANN QPS @0.99, MS MARCO Qwen | 57 |
| F9.21 | RaBitQ-7bit QPS @0.99, Quora Qwen | 4198 |
| F9.22 | BBQ QPS @0.99, Quora Qwen | 2803 |
| F9.23 | RaBitQ-7bit max Recall@10, Quora Qwen | 0.9948 |
| F9.24 | BBQ max Recall@10, Quora Qwen | 0.9981 |
| F9.25 | configurations where RaBitQ-7bit never reaches 0.99 | 4 |
| F9.26 | RaBitQ-SSD max recall higher than BBQ's (configurations) | 15 |
| F9.27 | BBQ over RaBitQ-SSD @0.99, low end of '2.3-27.5x' | 2.3 |
| F9.28 | BBQ over RaBitQ-SSD @0.99, high end of '2.3-27.5x' | 27.5 |
| F9.29 | BBQ over MRQ @0.95, NQ Qwen (= `R9.1/R9.2`) | 11.8 |
| F9.30 | BBQ over SPANN-PQ @0.95, NQ Qwen (= `R9.1/R9.3`) | 3.3 |
| F9.31 | TurboQuant QPS @0.99, DBpedia BGE | 586 |
| F9.32 | BBQ QPS @0.99, DBpedia BGE | 272 |
| F9.33 | TurboQuant QPS @0.99, DBpedia E5 | 201 |
| F9.34 | BBQ QPS @0.99, DBpedia E5 | 182 |
| F9.35 | BBQ FP32 reads @0.99, DBpedia BGE | 105.0 |
| F9.36 | TurboQuant FP32 reads @0.99, DBpedia BGE | 120 |
| F9.37 | BBQ efSearch @0.99, DBpedia BGE | 1024 |
| F9.38 | TurboQuant efSearch @0.99, DBpedia BGE | 320 |
| F9.39 | BBQ beats in-memory FP32 HNSW @0.99 (configurations) | 16 |
| F9.40 | speedup over FP32 HNSW, low end | 1.12 |
| F9.41 | speedup over FP32 HNSW, high end | 2.7 |
| F9.42 | BBQ QPS @0.99, msmarco_qwen1024 | 1419 |
| F9.43 | FP32 HNSW QPS @0.99, msmarco_qwen1024 | 758 |
| F9.44 | BBQ / FP32 HNSW, msmarco_qwen1024 (= `F9.42/F9.43`) | 1.87 |
| F9.45 | BBQ QPS @0.99, dbpedia_qwen1024 | 959 |
| F9.46 | FP32 HNSW QPS @0.99, dbpedia_qwen1024 | 540 |
| F9.47 | BBQ / FP32 HNSW, dbpedia_qwen1024 (= `F9.45/F9.46`) | 1.78 |
| F9.48 | BBQ QPS @0.99, sieun_dbpedia_entity_openai1536 | 1639 |
| F9.49 | FP32 HNSW QPS @0.99, sieun_dbpedia_entity_openai1536 | 608 |
| F9.50 | BBQ / FP32 HNSW, sieun_dbpedia_entity_openai1536 (= `F9.48/F9.49`) | 2.7 |
| F9.51 | max-recall gap to FP32 HNSW, largest (pp) | 0.3 |
| F9.52 | max-recall gap to FP32 HNSW, mean (pp, 'about 0.12') | 0.12 |
| F9.53 | BBQ / FP32 HNSW, DBpedia BGE (= `F9.32/R9.4`) | 1.12 |
| S63.15 | BBQ Recall@10, DBpedia Qwen ef=1024 | 0.9943 |
| S63.16 | BBQ QPS, DBpedia Qwen ef=1024 | 280 |
| S63.17 | FP32 HNSW QPS, DBpedia Qwen ef=320 | 302 |
| ABS.1 | Abstract: (configuration, recall-target) cells at the d/8-byte budget ('75') | 74 |
| ABS.2 | Abstract: cells where BBQ is fastest ('59') | 59 |
| AB.1 | BBQ QPS @0.99, NQ Qwen | 1753 |
| AB.2 | TurboQuant @0.99, NQ Qwen | 1253 |
| AB.3 | FP32 HNSW @0.99, NQ Qwen | 1234 |
| AB.4 | BBQ @0.99, Quora Qwen | 2803 |
| AB.5 | TurboQuant @0.99, Quora Qwen | 2500 |
| AB.6 | FP32 HNSW @0.99, Quora Qwen | 2309 |
| AB.7 | FP32 HNSW @0.995, NQ Qwen | 669 |
| AB.8 | BBQ @0.995, Quora Qwen | 2386 |
| AB.9 | TurboQuant @0.995, NQ BGE | 416 |
| AB.10 | BBQ @0.995, NQ BGE | 376 |

## Notes

- Figs 9 and 20 are drawn from `results/recall_qps_as_printed_t1.csv` (3,477 rows); `regen.sh` rebuilds both figures from it. `results/recall_qps_all_latest_t1.csv` is a later table in which four curves were re-measured with 20 points (NQ BGE TurboQuant and PQ, MS MARCO Qwen OPQ, DBpedia E5 TurboQuant); draw it with `CSV=../results/recall_qps_all_latest_t1.csv ./regen.sh`.
- `results/full16_summary_t1.csv` (and `full16_summary_rerun_t1.csv` for the later table) are written by `exp/scripts/summarize_full16.py`: best QPS per (configuration, method, recall target), maximum recall, and the corpus-wide counts / medians / ranges quoted in the text. SPANN and MRQ, which the figures omit, are in `results/with_spann_es/` and `results/mrq_rabitq_ssd_summary_t1.csv`.
- Markers and curves are a monotone trend through each method's Pareto frontier (see the docstring of `plot/update_recall-qps_full16.py`); quote numbers from the CSV, not from the plot.
- 'RaBitQ-SSD attains the highest maximum recall in 15 of 16' compares it with BBQ (claim F9.26).
- MS MARCO Qwen-1024 is scored against the exact FP32 cosine GT (`*.gtfix.csv`, same QPS and reads; see exp/README.md). `regen.sh` uses these by default; `GT=legacy ./regen.sh` uses the supplied GT.
- `plot_fixedR/` draws Fig 9 with an extra BBQ fixed-R curve: the Pareto frontier of a fixed rerank depth R swept with efSearch (`results/bbq_fixed_r_pareto_t1.csv`, from `run_adcbq_fixed_r_pareto_t1.py`; graphs rebuilt with the same code, M=24, efC=200). `FIXED_R_SUMMARY=<summary_t1.csv> ./regen.sh` rebuilds that CSV from a new sweep.
- MS MARCO BGE and DBpedia BGE are BGE-M3 (`msmarco_bgem3_1024`, `dbpedia_bgem3_1024`, exp/DATA.md). Every method was measured on them at T=1 and T=24 by `run_msmarco_bgem3_campaign.py` / `run_dbpedia_bgem3_campaign.py`; `build_bgem3_swap_rows.py` turns those outputs into table rows and `apply_bgem3_swap.py` puts them in place of the earlier BGE rows (`msmarco_bge1024`, `sieun_dbpedia_entity_bge_large1024_beir400`) of every table here.
