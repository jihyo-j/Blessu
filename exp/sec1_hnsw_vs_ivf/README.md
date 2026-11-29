# Sec 1: HNSW vs IVF candidate generation at Recall@10 >= 0.99 (MS MARCO Qwen-1024, 1-bit ADC, T=1)

| | |
|---|---|
| Verify | `make build/verify && ./build/verify --root exp --only I.`  (6 claims here) |
| Re-plot | `./exp/sec1_hnsw_vs_ivf/plot/regen.sh` |

## Re-run the experiment

Needs the datasets of [`exp/DATA.md`](../DATA.md) and `source exp/env.sh && make workspace` (see "Re-run the experiments" in the top-level README). Runners:

- `exp/scripts/run_calibrated_adcbq_ivf_vs_rabitq_ssd.py`

## Stored results

Result files behind the figure (copied verbatim from the original run):

- `results/README.md`
- `results/candidate_generation.csv`
- `results/first_measured_point_at_recall099.csv`
- `results/first_measured_point_at_recall099.exact_gt.csv`
- `results/plain_full_rerank_exact_gt.csv`
- `results/run_sec1_plain_exact_gt.sh`

## Claims checked by `verify`

| id | claim | paper |
|---|---|---|
| I.1 | HNSW 1-bit distance evaluations at first point >= 0.99 (MS MARCO-1M, full-pool FP32 rerank, exact GT; ef_search=192, printed 4,080) | 4080 |
| I.2 | HNSW Recall@10 at that point | 0.9907 |
| I.3 | IVF codes scanned per query at first point >= 0.99 (top-4,096 FP32 rerank, exact GT) | 392078 |
| I.4 | IVF nprobe (of 977 lists) | 384 |
| I.5 | IVF Recall@10 at that point | 0.9914 |
| I.12 | IVF / HNSW distance evaluations at comparable recall ('approximately 96x') (= `I.3/I.1`) | 96 |

## Notes

- Plain candidate generation with 1-bit ADC and an FP32 rerank of the whole candidate list (HNSW: the ef-sized pool; IVF: the top 4,096 ADC candidates), no calibration, Recall@10 on the exact cosine GT. The first measured points at >= 0.99 are HNSW efSearch 192 (0.9907, 4,080 1-bit evaluations) and IVF nprobe 384 of 977 (0.9914, 392,078 codes) (`results/first_measured_point_at_recall099.exact_gt.csv`, the first rows >= 0.99 of `results/plain_full_rerank_exact_gt.csv`; commands in `results/run_sec1_plain_exact_gt.sh`).
- IVF index: nlist 977, FP inner-product k-means, 25 iterations, 24 build threads.
