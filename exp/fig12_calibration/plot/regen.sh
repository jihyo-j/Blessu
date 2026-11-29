#!/usr/bin/env bash
# Regenerate this figure from ../results (gnuplot >= 5.4, font "Liberation Sans", python3 + numpy).
# GT: MS MARCO Qwen-1024 uses the corrected exact-cosine GT (2026-11-28 GT fix). results/exact_cosine_aligned
# has the same top-10 sets as RaBitQ-Library/experiment/gt_exact_fix/msmarco_qwen1024/*.gt_exact_cos.k100.ibin.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
R=../results
python3 make_target_sweep_dat.py $R/exact_cosine_aligned/target_sweep.csv
gnuplot calibration_analysis.gp
# fig:cali (Sec 6.3): (a) target sweep, (b) L_visit/L_select at target 0.99 -- exact GT
python3 make_calibration_dat.py $R/exact_cosine_aligned > calibration.dat
gnuplot calibration.gp
python3 make_loss_split.py $R/exact_cosine_aligned > $R/exact_cosine_aligned/loss_split_target099.csv
