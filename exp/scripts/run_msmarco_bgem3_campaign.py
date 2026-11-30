#!/usr/bin/env python3
"""MS MARCO BGE-M3 arm of the main matrix (Figs 9/20 at T=1, Fig 21 at T=24).

Replaces the earlier ``msmarco_bge1024`` arm (an ann-benchmarks BGE set with 10,000
queries) by BAAI/bge-m3 embeddings of the MS MARCO 1M corpus with its 6,980 dev
queries -- the same vectors as the Sec 2-3 analysis (``SYN/emb/msmarco-1m__vanilla``).

Every method runs through the same sub-runners and arguments as the full16
campaigns (``run_full16_12methods_t24.py``, ``run_fp_hnsw_ram_main16_t1_t24.py``):
M=24, efConstruction=200, the 20-point efSearch grid, 3 rounds, seed-11 split
with 1,000 calibration queries, d/8-byte codes, search pinned from CPU 39.
T=1 and T=24 share one set of indexes; each index is removed once both thread
settings are measured.  Restartable: completed phases are recorded in STATUS.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

from bbq_env import BBQ_DATA, BBQ_DATA2, CONDA_ROOT

import numpy as np

REPO = Path(__file__).resolve().parents[1]
EXP = REPO / "experiment"
KEY = "msmarco_bgem3_1024"
SOURCE_ROOT = Path(f"{BBQ_DATA2}/SYN/emb")
SOURCE_DOCS = SOURCE_ROOT / "msmarco-1m__vanilla_docs.npy"
SOURCE_QUERIES = SOURCE_ROOT / "msmarco-1m__vanilla_queries.npy"
SOURCE_ENCODER_MANIFEST = SOURCE_ROOT / "msmarco-1m__vanilla_manifest.json"

RESULT_ROOT = EXP / "msmarco_bgem3_campaign"
EXTERNAL_ROOT = Path(f"{BBQ_DATA}/msmarco_bgem3_campaign")
DATA_ROOT = EXTERNAL_ROOT / "data" / KEY
INDEX_ROOT = EXTERNAL_ROOT / "indexes" / KEY
MANIFEST = RESULT_ROOT / "dataset_manifest.json"
STATUS = RESULT_ROOT / "campaign_status.json"
LOG_ROOT = RESULT_ROOT / "logs"

RABITQ_PYTHON = Path(f"{CONDA_ROOT}/envs/rabitq-cfr/bin/python")
SYSTEM_PYTHON = Path("/usr/bin/python3")

THREADS = (1, 24)
BUILD_THREADS = 24
CALIBRATION_ROWS = 1000
GT_K = 100
EFS = (
    64, 72, 80, 88, 96, 104, 112, 120, 128, 144,
    160, 176, 192, 208, 224, 240, 256, 320, 512, 1024,
)
MIN_FREE_GIB = 12.0


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def log(message: str) -> None:
    print(f"[{now()}] {message}", flush=True)


def atomic_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def free_gib(path: Path) -> float:
    return shutil.disk_usage(path).free / 1024**3


# --------------------------------------------------------------------- inputs
def fbin_ok(path: Path, rows: int, dim: int, itemsize: int = 4) -> bool:
    if not path.is_file() or path.stat().st_size != 8 + rows * dim * itemsize:
        return False
    with path.open("rb") as handle:
        return handle.read(8) == struct.pack("<ii", rows, dim)


def write_normalized_fbin(source: Path, output: Path, chunk: int = 65536) -> tuple[int, int]:
    """fp16 .npy -> L2-renormalized fp32 .fbin (fp16 storage leaves |x| up to 7e-5 off 1)."""
    values = np.load(source, mmap_mode="r")
    rows, dim = map(int, values.shape)
    if fbin_ok(output, rows, dim):
        log(f"REUSE {output}")
        return rows, dim
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + ".tmp")
    with temporary.open("wb") as handle:
        handle.write(struct.pack("<ii", rows, dim))
        for start in range(0, rows, chunk):
            block = np.asarray(values[start:start + chunk], dtype=np.float32)
            block /= np.linalg.norm(block, axis=1, keepdims=True)
            block.tofile(handle)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, output)
    log(f"WROTE {output} shape=({rows},{dim})")
    return rows, dim


def exact_gt(train: Path, query: Path, output: Path, threads: int = 24) -> None:
    """Exact inner-product top-100 (= cosine: both sides are unit-norm), ties by id."""
    import faiss

    nb, dim = struct.unpack("<ii", train.open("rb").read(8))
    nq, qdim = struct.unpack("<ii", query.open("rb").read(8))
    if fbin_ok(output, nq, GT_K):
        log(f"REUSE {output}")
        return
    assert qdim == dim
    faiss.omp_set_num_threads(threads)
    base = np.memmap(train, dtype=np.float32, mode="r", offset=8, shape=(nb, dim))
    queries = np.memmap(query, dtype=np.float32, mode="r", offset=8, shape=(nq, dim))
    index = faiss.IndexFlatIP(dim)
    for start in range(0, nb, 100_000):
        index.add(np.ascontiguousarray(base[start:start + 100_000]))
    _, ids = index.search(np.ascontiguousarray(queries), GT_K)
    temporary = output.with_name(output.name + ".tmp")
    with temporary.open("wb") as handle:
        handle.write(struct.pack("<ii", nq, GT_K))
        ids.astype(np.int32).tofile(handle)
    os.replace(temporary, output)
    log(f"WROTE {output} ({nq} x {GT_K})")


def prepare() -> dict[str, object]:
    encoder = json.loads(SOURCE_ENCODER_MANIFEST.read_text(encoding="utf-8"))
    if encoder.get("encoder_hf_id") != "BAAI/bge-m3" or int(encoder["dim"]) != 1024:
        raise RuntimeError(f"not the BGE-M3 1024-D source: {encoder}")
    train = DATA_ROOT / f"{KEY}.train.fbin"
    query = DATA_ROOT / f"{KEY}.query.fbin"
    gt = DATA_ROOT / f"{KEY}.gt100.ibin"
    nb, dim = write_normalized_fbin(SOURCE_DOCS, train)
    nq, _ = write_normalized_fbin(SOURCE_QUERIES, query)
    exact_gt(train, query, gt)
    spec: dict[str, object] = {
        "key": KEY,
        "corpus": "MSMARCO",
        "model": "BGE-M3",
        "dim": dim,
        "nb": nb,
        "nq": nq,
        "calibration_rows": CALIBRATION_ROWS,
        "source_train": str(SOURCE_DOCS),
        "source_query": str(SOURCE_QUERIES),
        "encoder": {k: encoder.get(k) for k in ("encoder_hf_id", "encoder_revision", "max_len", "pooling")},
        "train": str(train),
        "query": str(query),
        "gt": str(gt),
        "fp_sidecar": str(EXTERNAL_ROOT / "aligned_fp" / f"{KEY}.fp32.header4096.fbin"),
        "adcbq_index": str(INDEX_ROOT / f"{KEY}.adcbq.M24.efC200.faiss"),
        "b1_index": str(INDEX_ROOT / f"{KEY}.rabitq_b1_c16.M24.efC200.index"),
        "b7_index": str(INDEX_ROOT / f"{KEY}.rabitq_b7_c16.M24.efC200.index"),
        "owned_indexes": True,
    }
    atomic_json(MANIFEST, {
        "format": "diskveclab-extra-datasets-v1",
        "created_at": now(),
        "metric": "inner_product_on_l2_normalized_vectors",
        "ground_truth_k": GT_K,
        "datasets": [spec],
    })
    return spec


# ------------------------------------------------------------------- campaign
class Campaign:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        for path in (RESULT_ROOT, EXTERNAL_ROOT, LOG_ROOT):
            path.mkdir(parents=True, exist_ok=True)
        self.state = (json.loads(STATUS.read_text(encoding="utf-8")) if STATUS.is_file()
                      else {"format": "msmarco-bgem3-campaign-v1", "dataset": KEY, "completed": []})
        self.spec: dict[str, object] = {}

    def save(self, **updates: object) -> None:
        self.state.update(updates, updated_at=now())
        atomic_json(STATUS, self.state)

    def done(self, phase: str) -> bool:
        return phase in self.state.get("completed", [])

    def mark(self, phase: str) -> None:
        self.state.setdefault("completed", []).append(phase)
        self.save(stage="checkpoint", last_completed=phase)
        log(f"DONE {phase}")

    def check_space(self, phase: str) -> None:
        free = free_gib(EXTERNAL_ROOT)
        if free < MIN_FREE_GIB:
            self.save(stage="blocked", current_phase=phase, free_gib=round(free, 1))
            raise RuntimeError(f"only {free:.1f} GiB free on the NVMe before {phase}")

    def env(self) -> dict[str, str]:
        return {
            **os.environ,
            "DISKVECLAB_EXTRA_DATASETS_MANIFEST": str(MANIFEST),
            "DISKVECLAB_ALLOW_DATASET_OVERRIDE": "1",
            "DISKVECLAB_DATASETS": KEY,
            "DISKVECLAB_RESULT_ROOT": str(RESULT_ROOT / "native_matrix"),
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
        }

    def run(self, phase: str, command: list[str], env: dict[str, str] | None = None) -> None:
        if self.done(phase):
            log(f"SKIP {phase}")
            return
        self.check_space(phase)
        self.save(stage="running", current_phase=phase, command=command)
        log(f"START {phase}: {shlex.join(command)}")
        with (LOG_ROOT / f"{phase}.log").open("a", encoding="utf-8") as handle:
            handle.write(f"\n[{now()}] RUN {shlex.join(command)}\n")
            handle.flush()
            rc = subprocess.run(command, cwd=REPO, env=env or self.env(),
                                stdout=handle, stderr=subprocess.STDOUT, text=True).returncode
        if rc:
            self.save(stage="failed", current_phase=phase, returncode=rc)
            raise RuntimeError(f"{phase} failed rc={rc}; see {LOG_ROOT / (phase + '.log')}")
        self.mark(phase)

    def remove(self, field: str) -> None:
        path = Path(str(self.spec[field]))
        if EXTERNAL_ROOT.resolve() not in path.resolve().parents:
            raise RuntimeError(f"refusing to remove outside {EXTERNAL_ROOT}: {path}")
        if path.is_file():
            size = path.stat().st_size
            path.unlink()
            log(f"REMOVED {field} ({size / 1024**3:.2f} GiB): {path}")

    # -- phases ------------------------------------------------------------
    def four_methods(self, threads: int) -> None:
        phase = f"adcbq_turboquant_rabitq1_rabitq7_t{threads}"
        if self.done(phase):
            return
        self.check_space(phase)
        self.save(stage="running", current_phase=phase)
        os.environ.update(self.env())
        sys.path.insert(0, str(EXP))
        import run_four_methods_series_t1 as four

        four.run_one(
            dict(self.spec),
            result_base=RESULT_ROOT / "four_methods",
            external_base=EXTERNAL_ROOT,
            efs=EFS,
            rounds=self.args.rounds,
            pilot_rounds=self.args.pilot_rounds,
            build_threads=BUILD_THREADS,
            cpu=self.args.cpu,
            cleanup_indexes=False,
            search_threads=threads,
        )
        self.mark(phase)

    def fp_hnsw(self) -> None:
        """In-RAM FP32 HNSW on the same FP-built topology (hard link of the ADC-BQ graph)."""
        phase = "fp_hnsw_ram_t1_t24"
        if self.done(phase):
            return
        graph_root = EXTERNAL_ROOT / "fp_hnsw" / "graphs"
        graph_root.mkdir(parents=True, exist_ok=True)
        link = graph_root / f"{KEY}.adcbq.M24.efC200.faiss"
        if not link.is_file():
            os.link(str(self.spec["adcbq_index"]), link)
        env = {
            **os.environ,
            "FP_HNSW_MANIFEST": str(MANIFEST),
            "FP_HNSW_RESULT_ROOT": str(RESULT_ROOT / "fp_hnsw_ram"),
            "FP_HNSW_EXTERNAL_ROOT": str(EXTERNAL_ROOT / "fp_hnsw"),
            "FP_HNSW_EXPECTED_ARMS": "1",
            # the held-out split written by the four-methods phase of this campaign
            "FP_HNSW_SPLIT_ROOT": str(RESULT_ROOT / "four_methods" / KEY / "adcbq_pool_top10_target99_per_ef_raw" / "splits"),
        }
        self.run(phase, [str(RABITQ_PYTHON), "-u", str(EXP / "run_fp_hnsw_ram_main16_t1_t24.py"),
                         "--rounds", str(self.args.rounds), "--start-cpu", str(self.args.cpu)], env)

    def faiss_pq_opq(self, threads: int) -> None:
        self.run(f"faiss_pq_opq_calibrated_t{threads}", [
            str(RABITQ_PYTHON), "-u", str(EXP / "run_openai_pq_opq_calibrated_selected_r_t1.py"),
            "--rounds", str(self.args.rounds), "--pilot-rounds", str(self.args.pilot_rounds),
            "--build-threads", str(BUILD_THREADS), "--search-threads", str(threads),
            "--cpu", str(self.args.cpu),
            "--result-root", str(RESULT_ROOT / "faiss_pq_opq_calibrated"),
            "--external-root", str(EXTERNAL_ROOT / "faiss_pq_opq_work"),
        ])

    def diskann(self, threads: int) -> None:
        self.run(f"diskann_pq_rabitq_d_over_8_t{threads}", [
            str(SYSTEM_PYTHON), "-u", str(EXP / "run_diskveclab_full_matrix_diskann.py"),
            "--datasets", KEY, "--rounds", str(self.args.rounds),
            "--build-threads", str(BUILD_THREADS), "--search-threads", str(threads),
            "--pq-code-budget", "one-bit", "--external-root", str(EXTERNAL_ROOT / "diskann"),
        ])

    def pipeann(self, threads: int) -> None:
        self.run(f"pipeann_rabitq_1bit_t{threads}", [
            str(RABITQ_PYTHON), "-u", str(EXP / "run_nq_quora_spann_pipeann.py"),
            "--method", "pipeann", "--rounds", str(self.args.rounds),
            "--search-threads", str(threads), "--heldout-matrix", "--pq-code-budget", "one-bit",
            "--result-root", str(RESULT_ROOT / "spann_pipeann"),
            "--external-root", str(EXTERNAL_ROOT / "spann_pipeann"),
            "--dataset", KEY,
        ])

    def rabitq_ssd(self, threads: int) -> None:
        self.run(f"rabitq_ssd_9bit_t{threads}", [
            str(RABITQ_PYTHON), "-u", str(EXP / "run_diskveclab_full_matrix_mrq_rabitq_ssd.py"),
            "--datasets", KEY, "--methods", "rabitq", "--rounds", str(self.args.rounds),
            "--build-threads", "20", "--search-threads", str(threads),
        ])

    def execute(self) -> None:
        if not self.done("prepare_inputs"):
            self.check_space("prepare_inputs")
            self.save(stage="running", current_phase="prepare_inputs")
            self.spec = prepare()
            self.mark("prepare_inputs")
        self.spec = json.loads(MANIFEST.read_text(encoding="utf-8"))["datasets"][0]

        for threads in THREADS:                     # BBQ, TurboQuant, RaBitQ 1-bit + adaptive, RaBitQ 7-bit
            self.four_methods(threads)
        if not self.done("cleanup_rabitq_indexes"):
            self.remove("b1_index")
            self.remove("b7_index")
            self.mark("cleanup_rabitq_indexes")
        self.fp_hnsw()                              # FP32 HNSW (RAM), same graph
        for threads in THREADS:                     # Faiss PQ / OPQ, d/8 bytes, on the same graph
            self.faiss_pq_opq(threads)
        if not self.done("cleanup_shared_fp_graph"):
            self.remove("adcbq_index")
            self.remove("fp_sidecar")
            self.mark("cleanup_shared_fp_graph")
        for threads in THREADS:
            self.diskann(threads)                   # DiskANN-PQ d/8, DiskANN-RaBitQ 1-bit
        for threads in THREADS:
            self.pipeann(threads)                   # PipeANN-RaBitQ 1-bit
        for threads in THREADS:
            self.rabitq_ssd(threads)                # RaBitQ-SSD 9-bit
        self.save(stage="complete", current_phase=None)
        log(f"COMPLETE {KEY}: {RESULT_ROOT}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--pilot-rounds", type=int, default=1)
    parser.add_argument("--cpu", type=int, default=39)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    campaign = Campaign(args)
    if args.prepare_only:
        campaign.spec = prepare()
        return 0
    try:
        campaign.execute()
    except BaseException as error:
        campaign.save(stage="failed", error=f"{type(error).__name__}: {error}")
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
