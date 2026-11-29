# Sec 1: HNSW vs IVF candidate generation at Recall@10 >= 0.99 (MS MARCO Qwen-1024, 1-bit ADC, T=1)

| | |
|---|---|
| Verify | `make build/verify && ./build/verify --root exp --only I.`  (5 claims here) |
| Re-plot | `./exp/sec1_hnsw_vs_ivf/plot/regen.sh` |

## Re-run the experiment

Scripts live in [`exp/scripts/`](../scripts) (one flat directory, because the runners import each other). Set the paths in [`exp/env.sh`](../env.sh) first; see the top-level README.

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
| I.1 | HNSW 1-bit distance evaluations at first point >= 0.99 (MS MARCO-1M, full-pool FP32 rerank, exact GT) | 4100 |
| I.2 | HNSW Recall@10 at that point | 0.9907 |
| I.3 | IVF codes scanned per query at first point >= 0.99 (top-4,096 FP32 rerank, exact GT) | 392000 |
| I.4 | IVF nprobe (of 977 lists) | 384 |
| I.5 | IVF Recall@10 at that point | 0.9914 |

## Notes

- Claims I.1-I.5 check the revised sentence: plain candidate generation with 1-bit ADC and an FP32 rerank of the whole candidate list (HNSW: the ef-sized pool; IVF: the top 4,096 ADC candidates), no calibration, Recall@10 on the exact cosine GT. The first measured points at >= 0.99 are HNSW efSearch 192 (0.9907, 4,080 1-bit evaluations) and IVF nprobe 384 of 977 (0.9914, 392,078 codes), 96x as many (`results/first_measured_point_at_recall099.exact_gt.csv`, the first rows >= 0.99 of `results/plain_full_rerank_exact_gt.csv`; runner `results/run_sec1_plain_exact_gt.sh`). The points just below are efSearch 160 (0.9892) and nprobe 320 (0.9881). HNSW evaluations per efSearch are those of the same graph in Fig 13.
- The IVF index was rebuilt with the original settings (nlist 977, FP inner-product k-means, 25 iterations, 24 build threads): the original under `/home/smrc/samsung-nvme/.../calibrated_adcbq_ivf_vs_rabitq_ssd/` was deleted. On the supplied GT the rebuild reproduces the stored runs exactly (nprobe 384 / 512 full rerank: 0.988779 / 0.992609; nprobe 768 calibrated: tau 1.92791, 0.99592, 778,383 codes).
- v46 printed the earlier version: calibrated refinement on the supplied GT (`results/candidate_generation.csv`, `results/first_measured_point_at_recall099.csv`): HNSW efSearch 512 (0.9928, 9,533 evaluations) vs IVF nprobe 768 (0.9959, 778,383 codes). There, 768 is the first nprobe at which IVF's all-k calibration is feasible, not where IVF first reaches 0.99.
