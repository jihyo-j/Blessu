#!/usr/bin/env bash
# Regenerate this figure from ../results (gnuplot >= 5.4, font "Liberation Sans", python3 + numpy).
# GT=gtfix (default): MS MARCO Qwen-1024 recall re-scored against the corrected exact GT (2026-11-28);
#                     QPS / reads / latency are the original measurements. GT=legacy reproduces the old figure.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
R=../results
GT=${GT:-gtfix}
if [[ $GT == gtfix ]]; then S=.gtfix; PQ=../../fig12_calibration/results/gtfix_per_query_target099.csv
else S=; PQ=../../fig12_calibration/results/legacy_gt/per_query_target099.csv; fi
cp $R/msmarco_qwen1024_recall_ablation_t1$S.csv msmarco_qwen1024_recall_ablation_t1.csv
python3 make_recall_ablation_dat.py $R/equal_pool_qd_ablation/equal_pool_qd_fixed75_vs_calibrated$S.csv
python3 make_recall_groups.py $PQ
gnuplot recall_ablation.gp
# perquery: scatter clouds are raster images reused from the original figure
gnuplot perquery.gp
