#!/usr/bin/env bash
# Regenerate this figure from ../results (gnuplot >= 5.4, font "Liberation Sans", python3 + numpy).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
R=../results
# GT=gtfix (default): MS MARCO Qwen-1024 recall against the exact FP32 cosine GT (*.gtfix.csv; same QPS).
# GT=legacy: recall against the supplied split GT.
GT=${GT:-gtfix}; S=; [[ $GT == gtfix ]] && S=.gtfix
python3 make_io_ablation_dat.py $R/qwen1024_summary_t1$S.csv $R/openai1536_summary_t1.csv > io_ablation.dat
gnuplot io_ablation.gp
