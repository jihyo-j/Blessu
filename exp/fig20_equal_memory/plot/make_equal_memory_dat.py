#!/usr/bin/env python3
"""Build equal_memory.dat (Fig 20) from the equal-memory results of MS MARCO Qwen-1024 (T=1).

Input : ../results/bbq_eqmem_summary.csv  (BBQ, summarize_equal_memory_bbq.py)
        ../results/summary.csv            (DiskANN PQ128 and SPANN PQ128 rows, run_qwen1024_equal_dram_t1.py)
Output: equal_memory.dat, gnuplot index blocks <method>_<budget>, x = Recall@10, y = QPS
        p025 / p050: 25 % / 50 % of BBQ's in-RAM index (80.1 / 160.3 MiB). DiskANN cannot run at 25 % (its PQ codes
        alone exceed the budget). SPANN uses head ratio 0.4; its 62.5 MiB head index fits both budgets, so the same
        curve is drawn in both panels.
"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE.parent / "results"
DATASET = "msmarco_qwen1024"

series = {}
for r in csv.DictReader(open(RES / "bbq_eqmem_summary.csv")):
    if r["dataset"] == DATASET:
        series.setdefault(f"bbq_{r['budget_label']}", []).append((float(r["recall_at_10"]), float(r["qps"])))
for r in csv.DictReader(open(RES / "summary.csv")):
    if r["dataset"] != DATASET or not r["recall_at_10"]:
        continue
    pt = (float(r["recall_at_10"]), float(r["qps"]))
    if r["method"] == "DiskANN-Classic PQ128" and r["budget_label"] == "p050":
        series.setdefault("diskann_p050", []).append(pt)
    elif r["method"] == "SPANN PQ128 + FP rerank@80" and r["budget_label"] == "head040":
        for b in ("p025", "p050"):
            series.setdefault(f"spann_{b}", []).append(pt)

OUT = HERE / "equal_memory.dat"
with open(OUT, "w") as f:
    f.write("# built by make_equal_memory_dat.py from ../results/bbq_eqmem_summary.csv and ../results/summary.csv\n")
    for name in ("bbq_p025", "spann_p025", "bbq_p050", "diskann_p050", "spann_p050"):
        pts = sorted(series[name])
        assert len(pts) == 5, (name, pts)
        f.write(f"\n\n# {name}\n")
        for x, y in pts:
            f.write(f"{x:.6f} {y:.6g}\n")
print(f"wrote {OUT}")
