#!/usr/bin/env python3
"""BBQ (ADC-BQ) with a FIXED rerank budget R instead of the calibrated tau, swept over (efSearch, R).

Requested 2026-11-29 for the Fig 9 MS MARCO / DBpedia panels: a "BBQ fixed-R" curve = the joint
(efSearch, R) Recall@10-QPS Pareto frontier, drawn next to calibrated BBQ.

Same binary, graph, FP32 sidecar, held-out test split and I/O path as the calibrated BBQ curve of the
figure (O_DIRECT io_uring, inter-query overlap, T=1 pinned to one CPU).  Fixed policy follows the
existing `fixed80` convention of run_adcbq_calibrated_threshold_overlap.py: candidate pool = efSearch,
FP32 rerank of the top-R ADC candidates, io_uring QD = R.

Every efSearch of the calibrated curve is also re-measured with its stored per-ef tau (`calib`), in the
same session, so fixed vs calibrated can be compared without binary / host drift.

Raw CSVs: OUT/raw/<key>/{fixed.ef<ef>.R<R>,calib.ef<ef>}.csv; summary: OUT/summary_t1.csv.
Resumable: a raw CSV with one row and the right nq is reused.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from bbq_env import ANN_BENCH_DATA, BBQ_DATA

EXP = Path(__file__).resolve().parent
REPO = EXP.parent
BIN = EXP / "adcbq_optimized/faiss_adcbq_hnsw_calibrated"     # used as-is (never rebuilt here)
OUT = EXP / "adcbq_fixed_r_pareto_t1"
SIDECAR_TMP = Path(BBQ_DATA) / "adcbq_fixed_r_pareto_t1/sidecars"
NV = Path(BBQ_DATA)
DVL = EXP / "diskveclab_full_matrix/calibrated_adcbq_pool_top10_target99_per_ef"
SPL = EXP / "adcbq_calibrated_threshold_overlap/splits"
OAI = EXP / "openai_beir_11methods_t1/four_methods"
RS = (10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 120, 160, 200)


def oai(key: str) -> dict:
    d = NV / "openai_beir_11methods_t1"
    sp = OAI / key / "adcbq_pool_top10_target99_per_ef_raw/splits" / key
    q = next(sp.glob("*.test.query.fbin"))
    return dict(train=d / f"data/{key}/{key}.train.fbin", query=q, gt=Path(str(q).replace(".query.fbin", ".gt.ibin")),
                index=d / f"indexes/{key}/{key}.adcbq.M24.efC200.faiss",
                sidecar=d / f"data/{key}/{key}.train.row_aligned4k.fbin", transient=False,
                tau=lambda ef: OAI / key / "adcbq_pool_top10_target99_per_ef" / key / f"pool_top10_target99.ef{ef}.json")


def dvl(key: str, train: str, index: str, tag: str, gt: Path | None = None) -> dict:
    q = SPL / key / f"{tag}.test.query.fbin"
    return dict(train=Path(train), query=q, gt=gt or SPL / key / f"{tag}.test.gt.ibin", index=Path(index),
                sidecar=SIDECAR_TMP / f"{key}.fp32.aligned4k.fbin", transient=True,
                tau=lambda ef: DVL / key / "calibration" / f"pool_top10_target99.ef{ef}.json")


DATASETS = {
    "sieun_msmarco_openai1536": lambda: oai("sieun_msmarco_openai1536"),
    # figure uses the corrected exact cosine GT for MS MARCO Qwen-1024 (gtfix)
    "msmarco_qwen1024": lambda: dvl(
        "msmarco_qwen1024", f"{NV}/qwen/msmarco-1m__vanilla-qwen06b_train.fbin",
        f"{NV}/msmarco_qwen1024_scale_v014/indexes/faiss_adcbq/msmarco-qwen1024-1m.fpgraph_pgbit_binary_hnsw.n1000000.d1024.M24.efC200.faiss",
        "seed11.cal1000.test5980",
        EXP / "gt_exact_fix/msmarco_qwen1024/seed11.cal1000.test5980.test.gt_exact_cos.k100.ibin"),
    "dbpedia_qwen1024": lambda: dvl(
        "dbpedia_qwen1024", f"{NV}/qwen/dbpedia-entity__vanilla-qwen06b_train.fbin",
        f"{REPO}/indexes/dbpedia_graph_build_bq_adcbq/dbpedia_qwen1024.fp_graph_bq_storage.n1000000.d1024.M24.efC200.faiss",
        "seed11.cal100.test300"),
}

# The original ADC-BQ graphs of these five configurations were deleted (disk).  REBUILT graphs (same code,
# M=24, efC=200, FP-built) -- the `calib` re-measurement with the stored per-ef tau on the rebuilt graph
# against the figure's calibrated curve quantifies the rebuild drift.  rebuilt=True marks them in the summary.
REBUILT_IDX = NV / "adcbq_fixed_r_pareto_t1/indexes"
_DVL_TRAIN = {
    "msmarco_bge1024": (f"{ANN_BENCH_DATA}/msmarco/1m/bge_1m/msmarco-bge-1024-train.fbin", "seed11.cal1000.test9000"),
    "msmarco_e5mistral4096": (f"{NV}/e5/msmarco-1m__vanilla-e5mistral_train.fbin", "seed11.cal1000.test5980"),
    "dbpedia_e5mistral4096": (f"{NV}/e5/dbpedia-entity__vanilla-e5mistral_train.fbin", "seed11.cal100.test300"),
}
for _k, (_t, _tag) in _DVL_TRAIN.items():
    DATASETS[_k] = (lambda k, t, tag: lambda: {**dvl(k, t, str(REBUILT_IDX / f"{k}.adcbq.M24.efC200.faiss"), tag), "rebuilt": True})(_k, _t, _tag)


def _oai_rebuilt():
    return {**oai("sieun_dbpedia_entity_openai1536"),
            "index": REBUILT_IDX / "sieun_dbpedia_entity_openai1536.adcbq.M24.efC200.faiss", "rebuilt": True}


def _beir():
    key = "sieun_dbpedia_entity_bge_large1024_beir400"; root = EXP / "dbpedia_bge_beir_existing5_t1/four_methods" / key
    q = next((root / "adcbq_pool_top10_target99_per_ef_raw/splits" / key).glob("*.test.query.fbin"))
    d = NV / "openai_beir_11methods_t1"
    # graph rebuilt by the 2x2 experiment (quant_x_rerank_2x2_t1); the figure's original graph is gone
    return dict(train=d / f"data/{key}/{key}.train.fbin", query=q, gt=Path(str(q).replace(".query.fbin", ".gt.ibin")),
                index=NV / f"quant_x_rerank_2x2_t1/indexes/{key}/{key}.adcbq.M24.efC200.faiss",
                sidecar=d / f"data/{key}/{key}.train.row_aligned4k.fbin", transient=False, rebuilt=True,
                tau=lambda ef: root / "adcbq_pool_top10_target99_per_ef" / key / f"pool_top10_target99.ef{ef}.json")


DATASETS["sieun_dbpedia_entity_openai1536"] = _oai_rebuilt
DATASETS["sieun_dbpedia_entity_bge_large1024_beir400"] = _beir


def _bgem3(key: str, campaign: str) -> dict:
    """BGE-M3 arms (run_{msmarco,dbpedia}_bgem3_campaign.py): the campaign removed its graph and sidecar after the
    run, so the graph is rebuilt here (same code, M=24, efC=200, FP-built) and the sidecar is transient."""
    root = EXP / campaign / "four_methods" / key
    q = next((root / "adcbq_pool_top10_target99_per_ef_raw/splits" / key).glob("*.test.query.fbin"))
    return dict(train=NV / campaign / f"data/{key}/{key}.train.fbin", query=q,
                gt=Path(str(q).replace(".query.fbin", ".gt.ibin")),
                index=REBUILT_IDX / f"{key}.adcbq.M24.efC200.faiss",
                sidecar=SIDECAR_TMP / f"{key}.fp32.aligned4k.fbin", transient=True, rebuilt=True,
                tau=lambda ef: root / "adcbq_pool_top10_target99_per_ef" / key / f"pool_top10_target99.ef{ef}.json")


DATASETS["msmarco_bgem3_1024"] = lambda: _bgem3("msmarco_bgem3_1024", "msmarco_bgem3_campaign")
DATASETS["dbpedia_bgem3_1024"] = lambda: _bgem3("dbpedia_bgem3_1024", "dbpedia_bgem3_campaign")


def build_index(key: str, s: dict) -> None:
    """Build a missing graph once, unpinned with 24 threads (the binary builds when --index does not exist)."""
    if s["index"].is_file():
        return
    s["index"].parent.mkdir(parents=True, exist_ok=True)
    out = OUT / "build" / f"{key}.csv"; out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(BIN), "--dataset", key, "--train", str(s["train"]), "--query", str(s["query"]), "--gt", str(s["gt"]),
           "--index", str(s["index"]), "--out", str(out), "--m", "24", "--ef-construction", "200", "--k", "10",
           "--max-queries", "50", "--rounds", "1", "--build-threads", "24", "--search-threads", "1",
           "--adc-mode", "int16", "--lut-mode", "nibble", "--graph-build", "fp", "--distance-mode", "adcbq",
           "--search-impl", "inline", "--code-layout", "block32", "--efs", "64"]
    env = {**os.environ, "OMP_NUM_THREADS": "24", "OPENBLAS_NUM_THREADS": "24", "MKL_NUM_THREADS": "24"}
    print(f"BUILD {key} -> {s['index']}", flush=True)
    t = time.time()
    with open(out.with_suffix(".log"), "w") as f:
        f.write("RUN " + " ".join(cmd) + "\n"); f.flush()
        subprocess.run(cmd, cwd=REPO, env=env, check=True, stdout=f, stderr=subprocess.STDOUT)
    assert s["index"].is_file(), f"build did not write {s['index']}"
    print(f"BUILT {key} in {time.time() - t:.0f}s", flush=True)


def done(out: Path, nq: int) -> bool:
    if not out.is_file():
        return False
    rows = list(csv.DictReader(open(out)))
    return len(rows) == 1 and int(rows[0]["nq"]) == nq


def wait_load(limit: float) -> float:
    while (l := os.getloadavg()[0]) > limit:
        print(f"WAIT load1={l:.1f} > {limit}", flush=True); time.sleep(30)
    return l


def run_one(key, s, ef, R, tau, out, args, nq):
    if done(out, nq):
        return False
    cmd = ["taskset", "-c", str(args.cpu), str(BIN), "--dataset", key, "--train", str(s["train"]),
           "--query", str(s["query"]), "--gt", str(s["gt"]), "--index", str(s["index"]), "--out", str(out),
           "--m", "24", "--ef-construction", "200", "--k", "10", "--max-queries", "0", "--rounds", str(args.rounds),
           "--build-threads", "24", "--search-threads", "1", "--adc-mode", "int16", "--lut-mode", "nibble",
           "--graph-build", "fp", "--distance-mode", "adcbq", "--search-impl", "inline", "--code-layout", "block32",
           "--efs", str(ef), "--rerank-n", str(R), "--rerank-dot", "fp32", "--fp-rerank-source", "odirect-uring",
           "--fp-rerank-norms", "onfetch", "--fp-rerank-path", str(s["sidecar"]), "--fp-rerank-overlap-queries",
           "--fp-rerank-qd", str(R)]
    if tau is not None:
        cmd += ["--calibrated-threshold-rerank-tau", repr(tau)]
    l0 = wait_load(args.max_load)
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
    out.parent.mkdir(parents=True, exist_ok=True)
    log = out.with_suffix(".log")
    with open(log, "w") as f:
        f.write("RUN " + " ".join(cmd) + f"\nload1_before={l0}\n"); f.flush()
        subprocess.run(cmd, cwd=REPO, env=env, check=True, stdout=f, stderr=subprocess.STDOUT)
        f.write(f"load1_after={os.getloadavg()[0]}\n")
    return True


def summarize():
    rows = []
    for key in DATASETS:
        for p in sorted((OUT / "raw" / key).glob("*.csv")) if (OUT / "raw" / key).is_dir() else []:
            r = list(csv.DictReader(open(p)))[0]
            policy = "calibrated" if p.name.startswith("calib") else "fixed"
            sub = float(r["direct_submitted_bytes_mean"]) / int(r["nq"])
            rows.append(dict(dataset=key, policy=policy, efSearch=int(r["efSearch"]),
                             R=int(r["rerank_n"]) if policy == "fixed" else "",
                             tau=r["calibrated_threshold_rerank_tau"] if policy == "calibrated" else "",
                             recall_at_10=float(r["recall_at_k"]), qps=float(r["qps"]), qps_median=float(r["qps_median"]),
                             fp_vectors_per_query=float(r["adaptive_rerank_count_mean"]) if policy == "calibrated" else int(r["rerank_n"]),
                             fp_4k_pages_per_query=sub / 4096, rounds=int(r["rounds"]), nq=int(r["nq"]), search_threads=1,
                             graph="rebuilt" if DATASETS[key]().get("rebuilt") else "original",
                             raw_csv=str(p.relative_to(REPO))))
    with open(OUT / "summary_t1.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"SUMMARY {len(rows)} rows -> {OUT / 'summary_t1.csv'}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--datasets", nargs="+", default=list(DATASETS), choices=list(DATASETS))
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--cpu", type=int, default=39)
    ap.add_argument("--max-load", type=float, default=24.0)
    ap.add_argument("--summarize-only", action="store_true")
    args = ap.parse_args()
    if args.summarize_only:
        return summarize()
    import numpy as np
    printed = Path(__file__).resolve().parents[1] / "fig09_20_overall_t1/results/recall_qps_as_printed_t1.csv"
    efs = {}
    for r in csv.DictReader(open(printed)):
        if r["method"] == "BBQ (calibrated ADC-BQ)":
            efs.setdefault(r["dataset"], set()).add(int(float(r["search_parameter_value"])))
    SIDECAR_TMP.mkdir(parents=True, exist_ok=True)
    for key in args.datasets:
        s = DATASETS[key]()
        for k in ("train", "query", "gt"):
            assert s[k].is_file(), (key, k, s[k])
        build_index(key, s)
        nq = int(np.fromfile(s["query"], dtype=np.int32, count=1)[0])
        grid = sorted(efs[key])
        print(f"DATASET {key} nq={nq} efs={grid}", flush=True)
        try:
            for ef in grid:
                tau = json.loads(s["tau"](ef).read_text())["tau"]
                if run_one(key, s, ef, ef, float(tau), OUT / "raw" / key / f"calib.ef{ef}.csv", args, nq):
                    print(f"  calib ef={ef} done", flush=True)
                for R in [R for R in RS if R <= ef]:
                    if run_one(key, s, ef, R, None, OUT / "raw" / key / f"fixed.ef{ef}.R{R}.csv", args, nq):
                        r = list(csv.DictReader(open(OUT / "raw" / key / f"fixed.ef{ef}.R{R}.csv")))[0]
                        print(f"  fixed ef={ef} R={R} recall={float(r['recall_at_k']):.4f} qps={float(r['qps']):.0f}", flush=True)
        finally:
            if s["transient"] and s["sidecar"].exists():
                n = s["sidecar"].stat().st_size; s["sidecar"].unlink()
                print(f"REMOVED transient sidecar bytes={n}: {s['sidecar']}", flush=True)
        summarize()
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    sys.exit(main())
