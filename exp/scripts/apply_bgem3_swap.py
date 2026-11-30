#!/usr/bin/env python3
"""Swap the two BGE arms of the paper tables for their BGE-M3 re-measurements.

msmarco_bge1024 -> msmarco_bgem3_1024 and sieun_dbpedia_entity_bge_large1024_beir400 -> dbpedia_bgem3_1024, using
latest_bgem3_swap/rows_t{1,24}.csv (build_bgem3_swap_rows.py).  In each table the new rows take the place of the old
dataset's rows; every other row is kept byte-for-byte.  The .gtfix tables get blank recall_at_10_legacy_gt/gt_fix,
as for every configuration other than MS MARCO Qwen (the M3 GT is exact).  Usage: apply_bgem3_swap.py <BBQ>/exp
"""
from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SWAP = {"msmarco_bge1024": "msmarco_bgem3_1024",
        "sieun_dbpedia_entity_bge_large1024_beir400": "dbpedia_bgem3_1024"}
TABLES = {
    1: ["fig09_20_overall_t1/results/recall_qps_as_printed_t1.csv",
        "fig09_20_overall_t1/results/recall_qps_as_printed_t1.gtfix.csv",
        "fig09_20_overall_t1/results/recall_qps_all_latest_t1.csv"],
    24: ["fig21_overall_t24/results/recall_qps_all_latest_t24.csv",
         "fig21_overall_t24/results/recall_qps_all_latest_t24.gtfix.csv"],
}
COVERAGE = {1: "fig09_20_overall_t1/results/coverage_latest_t1.csv",
            24: "fig21_overall_t24/results/coverage_latest_t24.csv"}


def read(path: Path) -> tuple[list[str], list[dict[str, str]], str]:
    with path.open(encoding="utf-8", newline="") as handle:
        text = handle.read()
    newline = "\r\n" if text.split("\n", 1)[0].endswith("\r") else "\n"
    reader = csv.DictReader(io.StringIO(text))
    return list(reader.fieldnames or []), list(reader), newline


def write(path: Path, fields: list[str], rows: list[dict[str, object]], newline: str) -> None:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator=newline, extrasaction="raise")
    writer.writeheader()
    writer.writerows(rows)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as handle:
        handle.write(buffer.getvalue())
    tmp.replace(path)


def splice(rows: list[dict[str, str]], new: dict[str, list[dict[str, object]]]) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    placed = set()
    for row in rows:
        old = row["dataset"]
        if old in SWAP:
            if old not in placed:
                out.extend(new[SWAP[old]])
                placed.add(old)
            continue
        assert old not in SWAP.values(), f"{old} already present"
        out.append(row)
    assert placed == set(SWAP), placed
    return out


def main() -> None:
    exp = Path(sys.argv[1]).resolve()
    for threads, tables in TABLES.items():
        _, fresh, _ = read(HERE / "latest_bgem3_swap" / f"rows_t{threads}.csv")
        by_key: dict[str, list[dict[str, object]]] = {}
        for row in fresh:
            by_key.setdefault(row["dataset"], []).append(row)
        for name in tables:
            path = exp / name
            fields, rows, newline = read(path)
            extra = [f for f in fields if f not in fresh[0]]
            assert set(extra) <= {"recall_at_10_legacy_gt", "gt_fix"}, extra
            new = {k: [{**{f: "" for f in extra}, **{f: r[f] for f in fields if f in r}} for r in v]
                   for k, v in by_key.items()}
            out = splice(rows, new)
            write(path, fields, out, newline)
            print(f"{name}: {len(rows)} -> {len(out)} rows")

        path = exp / COVERAGE[threads]
        fields, rows, newline = read(path)
        cov = {}
        for key, curve in by_key.items():
            cov[key] = []
            for method in dict.fromkeys(r["canonical_method"] for r in curve):
                points = [r for r in curve if r["canonical_method"] == method]
                first = points[0]
                cov[key].append({"dataset": key, "corpus": first["corpus"], "model": first["model"],
                                 "dim": first["dim"], "canonical_method": method, "method": first["method"],
                                 "expected_points": 20, "available_points": len(points), "status": "complete",
                                 "reason": "", "source_summary_csv": first["source_summary_csv"]})
        out = splice(rows, {k: [{f: r.get(f, "") for f in fields} for r in v] for k, v in cov.items()})
        write(path, fields, out, newline)
        print(f"{COVERAGE[threads]}: {len(rows)} -> {len(out)} rows")


if __name__ == "__main__":
    main()
