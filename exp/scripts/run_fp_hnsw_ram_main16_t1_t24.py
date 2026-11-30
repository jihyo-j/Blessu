#!/usr/bin/env python3
"""Benchmark in-RAM FP32 HNSW on the 16 main dataset/encoder arms.

The benchmark attaches normalized FP32 vectors to the exact FP-built HNSW
topology used by the full16 campaign.  T=1 and T=24 use identical held-out
queries, efSearch grids, and three-round measurement protocol.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import struct
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from bbq_env import BBQ_DATA, CONDA_ROOT, FAISS_ROOT


REPO = Path(__file__).resolve().parents[1]
EXP = REPO / "experiment"
MANIFEST = Path(os.environ.get("FP_HNSW_MANIFEST") or EXP / "full16_12methods_t24/dataset_manifest.json")
RESULT_ROOT = Path(os.environ.get("FP_HNSW_RESULT_ROOT") or EXP / "fp_hnsw_ram_main16_t1_t24")
EXTERNAL_ROOT = Path(os.environ.get("FP_HNSW_EXTERNAL_ROOT") or f"{BBQ_DATA}/fp_hnsw_ram_main16_t1_t24")
EXPECTED_ARMS = int(os.environ.get("FP_HNSW_EXPECTED_ARMS") or 16)
SPLIT_ROOT = Path(os.environ.get("FP_HNSW_SPLIT_ROOT") or EXP / "adcbq_calibrated_threshold_overlap/splits")
GRAPH_ROOT = EXTERNAL_ROOT / "graphs"
STATUS = RESULT_ROOT / "status.json"
SOURCE = EXP / "faiss_fp_hnsw_resident_from_binary_graph.cpp"
BINARY = EXP / "faiss_fp_hnsw_resident_from_binary_graph"
EFS = (
    64, 72, 80, 88, 96, 104, 112, 120, 128, 144,
    160, 176, 192, 208, 224, 240, 256, 320, 512, 1024,
)
THREADS = (1, 24)
M = 24
EF_CONSTRUCTION = 200
K = 10
ROOT_FLOOR_BYTES = 3 * 1024**3
EXTERNAL_FLOOR_BYTES = 8 * 1024**3


@dataclass(frozen=True)
class Spec:
    key: str
    corpus: str
    model: str
    train: Path
    query: Path
    gt: Path
    graph: Path
    nb: int
    nq: int
    dim: int


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def atomic_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def write_status(**updates: object) -> None:
    payload: dict[str, object] = {}
    if STATUS.is_file():
        try:
            payload = json.loads(STATUS.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            payload = {}
    payload.update(updates)
    payload["updated_at"] = now()
    atomic_json(STATUS, payload)


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def atomic_csv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        raise RuntimeError(f"refusing empty CSV: {path}")
    fields: list[str] = []
    for row in rows:
        for field in row:
            if field not in fields:
                fields.append(field)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temporary, path)


def matrix_shape(path: Path) -> tuple[int, int]:
    with path.open("rb") as handle:
        header = handle.read(8)
    if len(header) != 8:
        raise RuntimeError(f"short matrix header: {path}")
    rows, dim = struct.unpack("<ii", header)
    if rows <= 0 or dim <= 0:
        raise RuntimeError(f"invalid matrix shape: {path}: {rows}x{dim}")
    return rows, dim


def canonical_corpus(value: object) -> str:
    names = {
        "msmarco": "MSMARCO",
        "dbpedia": "DBpedia",
        "nq": "NQ",
        "quora": "Quora",
    }
    text = str(value)
    return names.get(text.lower(), text)


def load_specs() -> list[Spec]:
    payload = json.loads(MANIFEST.read_text(encoding="utf-8"))
    items = payload.get("datasets", [])
    if len(items) != EXPECTED_ARMS:
        raise RuntimeError(f"expected {EXPECTED_ARMS} main arms, found {len(items)}")
    specs: list[Spec] = []
    for item in items:
        key = str(item["key"])
        train = Path(str(item["train"]))
        source_query = Path(str(item["query"]))
        nb, dim = matrix_shape(train)
        query_rows, query_dim = matrix_shape(source_query)
        if query_dim != dim:
            raise RuntimeError(f"query dimension mismatch: {key}")
        payload_bytes = nb * dim * 4
        if train.stat().st_size != 8 + payload_bytes:
            raise RuntimeError(f"FP-HNSW runner requires standard 8-byte fbin: {train}")
        calibration_rows = int(item["calibration_rows"])
        test_rows = query_rows - calibration_rows
        split_stem = (
            SPLIT_ROOT / key
            / f"seed11.cal{calibration_rows}.test{test_rows}.test"
        )
        query = Path(str(split_stem) + ".query.fbin")
        gt = Path(str(split_stem) + ".gt.ibin")
        graph = GRAPH_ROOT / f"{key}.adcbq.M24.efC200.faiss"
        for path in (train, query, gt):
            if not path.is_file():
                raise FileNotFoundError(path)
        test_nq, test_dim = matrix_shape(query)
        if test_nq != test_rows or test_dim != dim:
            raise RuntimeError(f"held-out split mismatch: {key}")
        specs.append(
            Spec(
                key=key,
                corpus=canonical_corpus(item["corpus"]),
                model=str(item["model"]),
                train=train,
                query=query,
                gt=gt,
                graph=graph,
                nb=nb,
                nq=test_nq,
                dim=dim,
            )
        )
    if len({spec.key for spec in specs}) != EXPECTED_ARMS:
        raise RuntimeError("duplicate dataset key in full16 manifest")
    return specs


def compile_binary() -> None:
    if BINARY.is_file() and os.access(BINARY, os.X_OK):
        if BINARY.stat().st_mtime_ns >= SOURCE.stat().st_mtime_ns:
            return
    faiss_root = Path(FAISS_ROOT)
    faiss_build = faiss_root / "build_hnsw_conda/faiss"
    conda_lib = Path(f"{CONDA_ROOT}/envs/hnsw/lib")
    command = [
        "g++", "-std=c++17", "-O3", "-DNDEBUG", "-march=native",
        "-fopenmp", f"-I{faiss_root}", f"-I{faiss_build}", str(SOURCE),
        f"-L{faiss_build}", f"-L{conda_lib}",
        f"-Wl,-rpath,{faiss_build}:{conda_lib}",
        "-lfaiss_avx2", "-lopenblas", "-o", str(BINARY),
    ]
    subprocess.run(command, cwd=REPO, check=True)


def raw_path(spec: Spec, threads: int) -> Path:
    return RESULT_ROOT / "raw" / spec.key / f"fp_hnsw_ram_t{threads}.csv"


def result_valid(path: Path, spec: Spec, threads: int, rounds: int) -> bool:
    rows = read_csv(path)
    try:
        return (
            [int(row["efSearch"]) for row in rows] == list(EFS)
            and all(row["dataset"] == spec.key for row in rows)
            and all(row["method"] == "FP-HNSW" for row in rows)
            and all(int(row["k"]) == K for row in rows)
            and all(int(row["nq"]) == spec.nq for row in rows)
            and all(int(row["nb"]) == spec.nb for row in rows)
            and all(int(row["dim"]) == spec.dim for row in rows)
            and all(int(row["M"]) == M for row in rows)
            and all(int(row["efConstruction"]) == EF_CONSTRUCTION for row in rows)
            and all(int(row["rounds"]) == rounds for row in rows)
            and all(int(row["threads"]) == threads for row in rows)
            and all(row["full_vector_storage"] == "process_owned_ram" for row in rows)
            and all(
                int(row["resident_vector_bytes"]) == spec.nb * spec.dim * 4
                for row in rows
            )
            and all(0.0 <= float(row["recall_at_k"]) <= 1.0 for row in rows)
            and all(float(row["qps"]) > 0.0 for row in rows)
            and all(float(row["qps_median"]) > 0.0 for row in rows)
            and all(int(row["process_rss_bytes"]) > 0 for row in rows)
        )
    except (KeyError, TypeError, ValueError):
        return False


def available_memory_bytes() -> int:
    with Path("/proc/meminfo").open(encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable missing from /proc/meminfo")


def wait_for_resources(spec: Spec, poll_seconds: float) -> None:
    required_memory = spec.nb * spec.dim * 4 + spec.graph.stat().st_size + 20 * 1024**3
    while True:
        root_free = shutil.disk_usage(REPO).free
        external_free = shutil.disk_usage(EXTERNAL_ROOT).free
        memory_free = available_memory_bytes()
        if (
            root_free >= ROOT_FLOOR_BYTES
            and external_free >= EXTERNAL_FLOOR_BYTES
            and memory_free >= required_memory
        ):
            return
        write_status(
            stage="waiting_resources",
            current_dataset=spec.key,
            root_free_bytes=root_free,
            external_free_bytes=external_free,
            memory_available_bytes=memory_free,
            memory_required_bytes=required_memory,
        )
        time.sleep(poll_seconds)


def affinity_cpus(start_cpu: int, threads: int) -> tuple[int, ...]:
    allowed = sorted(os.sched_getaffinity(0))
    if start_cpu not in allowed:
        raise RuntimeError(f"CPU {start_cpu} outside allowed affinity: {allowed}")
    start = allowed.index(start_cpu)
    ordered = allowed[start:] + allowed[:start]
    if threads > len(ordered):
        raise RuntimeError(f"threads={threads} exceeds allowed CPUs={len(ordered)}")
    return tuple(ordered[:threads])


def run_one(
    spec: Spec,
    threads: int,
    rounds: int,
    start_cpu: int,
    poll_seconds: float,
) -> Path:
    output = raw_path(spec, threads)
    if result_valid(output, spec, threads, rounds):
        print(f"REUSE {spec.key} T={threads}: {output}", flush=True)
        return output
    if not spec.graph.is_file():
        raise FileNotFoundError(spec.graph)
    wait_for_resources(spec, poll_seconds)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + f".tmp.{os.getpid()}")
    temporary.unlink(missing_ok=True)
    cpus = affinity_cpus(start_cpu, threads)
    command = [
        "taskset", "-c", ",".join(map(str, cpus)), str(BINARY),
        "--dataset", spec.key,
        "--train", str(spec.train),
        "--query", str(spec.query),
        "--gt", str(spec.gt),
        "--graph", str(spec.graph),
        "--out", str(temporary),
        "--m", str(M),
        "--ef-construction", str(EF_CONSTRUCTION),
        "--k", str(K),
        "--rounds", str(rounds),
        "--threads", str(threads),
        "--efs", *map(str, EFS),
    ]
    write_status(
        stage="running",
        current_dataset=spec.key,
        current_threads=threads,
        command=command,
    )
    print("RUN " + " ".join(command), flush=True)
    environment = {
        **os.environ,
        "OMP_NUM_THREADS": str(threads),
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "OMP_PROC_BIND": "close",
        "OMP_PLACES": "cores",
    }
    completed = subprocess.run(command, cwd=REPO, env=environment)
    if completed.returncode:
        raise RuntimeError(
            f"FP-HNSW failed rc={completed.returncode}: {spec.key} T={threads}"
        )
    if not result_valid(temporary, spec, threads, rounds):
        raise RuntimeError(f"invalid result: {temporary}")
    os.replace(temporary, output)
    return output


def write_combined(specs: list[Spec], rounds: int) -> Path:
    rows: list[dict[str, object]] = []
    for spec in specs:
        for threads in THREADS:
            path = raw_path(spec, threads)
            if not result_valid(path, spec, threads, rounds):
                continue
            for raw in read_csv(path):
                rows.append(
                    {
                        "dataset": spec.key,
                        "corpus": spec.corpus,
                        "model": spec.model,
                        "method": "FP32 HNSW RAM",
                        "dim": spec.dim,
                        "nb": spec.nb,
                        "nq": spec.nq,
                        "M": M,
                        "efConstruction": EF_CONSTRUCTION,
                        "efSearch": int(raw["efSearch"]),
                        "rounds": int(raw["rounds"]),
                        "search_threads": int(raw["threads"]),
                        "recall_at_10": float(raw["recall_at_k"]),
                        "qps": float(raw["qps_median"]),
                        "qps_mean": float(raw["qps"]),
                        "qps_median": float(raw["qps_median"]),
                        "qps_statistic": "median_round_qps",
                        "search_seconds_mean": float(raw["search_seconds_mean"]),
                        "search_seconds_min": float(raw["search_seconds_min"]),
                        "search_seconds_max": float(raw["search_seconds_max"]),
                        "distance_evaluations_mean": float(raw["distance_evaluations_mean"]),
                        "hops_mean": float(raw["hops_mean"]),
                        "full_vector_storage": raw["full_vector_storage"],
                        "resident_vector_bytes": int(raw["resident_vector_bytes"]),
                        "process_rss_bytes": int(raw["process_rss_bytes"]),
                        "prepare_seconds": float(raw["prepare_seconds"]),
                        "graph_template_bytes": int(raw["graph_template_bytes"]),
                        "graph_template_path": raw["graph_template_path"],
                        "source_csv": str(path),
                    }
                )
    rows.sort(
        key=lambda row: (
            next(i for i, spec in enumerate(specs) if spec.key == row["dataset"]),
            int(row["search_threads"]),
            int(row["efSearch"]),
        )
    )
    output = RESULT_ROOT / "msmarco_dbpedia_quora_nq_fp_hnsw_ram_t1_t24.csv"
    if rows:
        atomic_csv(output, rows)
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--start-cpu", type=int, default=39)
    parser.add_argument("--poll-seconds", type=float, default=60.0)
    parser.add_argument(
        "--threads",
        nargs="+",
        type=int,
        choices=THREADS,
        default=list(THREADS),
        help="search-thread configurations to run; omitted means both 1 and 24",
    )
    args = parser.parse_args()
    if min(args.rounds, args.start_cpu, args.poll_seconds) <= 0:
        parser.error("numeric arguments must be positive")
    RESULT_ROOT.mkdir(parents=True, exist_ok=True)
    EXTERNAL_ROOT.mkdir(parents=True, exist_ok=True)
    specs = load_specs()
    selected_threads = tuple(dict.fromkeys(args.threads))
    compile_binary()
    complete_tasks: list[str] = []
    removed_graphs: list[str] = []
    for spec in specs:
        for threads in selected_threads:
            run_one(
                spec, threads, args.rounds, args.start_cpu, args.poll_seconds
            )
            complete_tasks.append(f"{spec.key}/t{threads}")
            combined = write_combined(specs, args.rounds)
            write_status(
                stage="checkpoint",
                completed_tasks=complete_tasks,
                completed_count=len(complete_tasks),
                expected_count=len(specs) * len(THREADS),
                combined_csv=str(combined),
            )
        all_threads_complete = all(
            result_valid(raw_path(spec, threads), spec, threads, args.rounds)
            for threads in THREADS
        )
        if spec.graph.is_file() and all_threads_complete:
            size = spec.graph.stat().st_size
            spec.graph.unlink()
            removed_graphs.append(spec.key)
            print(
                f"REMOVED completed graph hardlink bytes={size}: {spec.graph}",
                flush=True,
            )
    combined = write_combined(specs, args.rounds)
    rows = read_csv(combined)
    selected_rows = [
        row for row in rows if int(row["search_threads"]) in selected_threads
    ]
    expected_selected_rows = len(specs) * len(selected_threads) * len(EFS)
    if len(selected_rows) != expected_selected_rows:
        raise RuntimeError(
            f"selected row count {len(selected_rows)} != {expected_selected_rows}"
        )
    all_complete = all(
        result_valid(raw_path(spec, threads), spec, threads, args.rounds)
        for spec in specs
        for threads in THREADS
    )
    if all_complete:
        final_stage = "complete"
    elif selected_threads == (1,):
        final_stage = "complete_t1"
    elif selected_threads == (24,):
        final_stage = "complete_t24"
    else:
        final_stage = "partial"
    write_status(
        stage=final_stage,
        completed_tasks=complete_tasks,
        completed_count=len(complete_tasks),
        expected_count=len(specs) * len(selected_threads),
        combined_rows=len(rows),
        selected_threads=list(selected_threads),
        selected_rows=len(selected_rows),
        combined_csv=str(combined),
        removed_graph_hardlinks=removed_graphs,
    )
    print(
        f"COMPLETE FP-HNSW RAM threads={selected_threads}: {combined}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
