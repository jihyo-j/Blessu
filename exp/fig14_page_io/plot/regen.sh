#!/usr/bin/env bash
# Regenerate this figure from ../results (gnuplot >= 5.4, font "Liberation Sans", python3 + numpy).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
R=../results
# GT=gtfix (default): MS MARCO Qwen-1024 recall re-scored against the corrected exact GT (2026-11-28); QPS/pages unchanged.
GT=${GT:-gtfix}; S=; [[ $GT == gtfix ]] && S=.gtfix
python3 make_page_io_dat.py $R/page_io/normalized_page_io$S.csv $R/page_io/operating_points$S.csv > page_io.dat
gnuplot page_io.gp
