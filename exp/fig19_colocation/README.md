# Fig 19 / Sec 6.5: colocation under constrained DRAM (MS MARCO text-embedding-3-small 1536; ef=256, 24 threads)

| | |
|---|---|
| Verify | `make build/verify && ./build/verify --root exp --only F19.`  (5 claims here) |
| Re-plot | `./exp/fig19_colocation/plot/regen.sh` |

## Re-run the experiment

Needs the datasets of [`exp/DATA.md`](../DATA.md) and `source exp/env.sh && make workspace` (see "Re-run the experiments" in the top-level README). Runners:

- `exp/scripts/run_msmarco_te3small1536_adcbq_colocation.py`
- `exp/scripts/plot_msmarco_te3small1536_adcbq_colocation.py`

## Stored results

Result files behind the figure (copied verbatim from the original run):

- `results/msmarco_te3small1536_adcbq_colocation_ef256_t24/calibration/pool_top10_target99.ef256.json`
- `results/msmarco_te3small1536_adcbq_colocation_ef256_t24/campaign.log`
- `results/msmarco_te3small1536_adcbq_colocation_ef256_t24/msmarco_openai1536_adcbq_calibrated_4k8k16k_ef256.csv`
- `results/msmarco_te3small1536_adcbq_colocation_ef256_t24/page16k_qps_rerun_summary.csv`
- `results/msmarco_te3small1536_adcbq_colocation_ef256_t24/page4k_memory_sweep_ef256_allratios_rerun_adjusted.csv`
- `results/msmarco_te3small1536_adcbq_colocation_ef256_t24/page8k_qps_rerun_summary.csv`
- `results/msmarco_te3small1536_adcbq_colocation_ef256_t24/run_manifest.json`
- `results/msmarco_te3small1536_adcbq_colocation_ef256_t24/status.json`
- `results/msmarco_te3small1536_adcbq_colocation_ef256_t24/validation.json`

## Claims checked by `verify`

| id | claim | paper |
|---|---|---|
| F19.1 | 16KB baseline QPS @50% DRAM | 112.2 |
| F19.2 | 16KB colocated QPS @50% DRAM | 170.6 |
| F19.3 | 16KB baseline graph page hit ratio @50% | 0.576 |
| F19.4 | 16KB colocated graph page hit ratio @50% | 0.751 |
| F19.5 | colocation QPS gain (%) (= `(F19.2/F19.1-1)*100`) | 52 |

## Notes

- Data: `results/msmarco_te3small1536_adcbq_colocation_ef256_t24/msmarco_openai1536_adcbq_calibrated_4k8k16k_ef256.csv`, which combines the per-page-size reruns `page4k_memory_sweep_ef256_allratios_rerun_adjusted.csv` (4K), `page8k_qps_rerun_summary.csv` (8K) and `page16k_qps_rerun_summary.csv` (16K) (ADC-BQ calibrated rows; ef=256, 24 threads, tau_256 = 0.9291 for all 24 configurations; Recall@10 0.9853 everywhere). QPS is from 3 fresh processes after one discarded warm-up process (`measurement_protocol` column). `plot/make_colocation_dat.py` builds `colocation.dat` from the combined CSV.
- The runner takes its data paths from `scripts/manifests/full16_12methods_t24.dataset_manifest.json` (`$BBQ_DATA`-relative), which `make workspace` links to `experiment/full16_12methods_t24/dataset_manifest.json`.
- Colocation is `build_colocation_physical_rows()` in `bbq/src/bbq_hnsw.cpp` (LDG partitioning + page-aware reorder), ported from the pgvector implementation of Shim et al.
