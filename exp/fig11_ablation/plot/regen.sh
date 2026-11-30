#!/usr/bin/env bash
# Regenerate this figure from ../results (gnuplot >= 5.4, font "Liberation Sans", python3 + numpy).
# GT=gtfix (default): MS MARCO Qwen-1024 recall against the exact FP32 cosine GT (*.gtfix.csv);
#                     QPS / reads / latency are the same for both GTs. GT=legacy: recall against the supplied split GT.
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
