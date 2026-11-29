"""Machine-specific locations used by the runners.

Every value comes from the environment (set them in exp/env.sh, then `source exp/env.sh`). The defaults below are
repository-relative, so nothing points at the authors' machine. exp/DATA.md describes what each data root holds.
"""
import os
from pathlib import Path

EXP = Path(__file__).resolve().parents[1]
ROOT = EXP.parent


def _env(name: str, default) -> str:
    return os.environ.get(name) or str(default)


# Data: embeddings, ground truth, splits and indexes. Put them on the NVMe SSD under test.
BBQ_DATA_ROOT = _env("BBQ_DATA_ROOT", ROOT / "data")
BBQ_DATA = _env("BBQ_DATA", BBQ_DATA_ROOT)
BBQ_DATA2 = _env("BBQ_DATA2", BBQ_DATA_ROOT)
BBQ_DATA3 = _env("BBQ_DATA3", BBQ_DATA_ROOT)
ANN_BENCH_DATA = _env("ANN_BENCH_DATA", Path(BBQ_DATA_ROOT) / "ann-benchmark-data")

# Toolchain and compared systems (exp/baselines/README.md pins each commit).
THIRD_PARTY = _env("THIRD_PARTY", ROOT / "third_party")
FAISS_ROOT = _env("FAISS_ROOT", Path(THIRD_PARTY) / "faiss")
FAISS_BUILD = _env("FAISS_BUILD", Path(FAISS_ROOT) / "build" / "faiss")
DISKVECLAB_ROOT = _env("DISKVECLAB_ROOT", Path(THIRD_PARTY) / "DiskVecLab")
PIPEANN_ROOT = _env("PIPEANN_ROOT", Path(THIRD_PARTY) / "PipeANN")
SPTAG_ROOT = _env("SPTAG_ROOT", Path(THIRD_PARTY) / "SPTAG")
RABITQ_SSD_ROOT = _env("RABITQ_SSD_ROOT", Path(THIRD_PARTY) / "RaBitQ-SSD")
RESQ_ROOT = _env("RESQ_ROOT", Path(THIRD_PARTY) / "RESQ")
QDRANT_ROOT = _env("QDRANT_ROOT", Path(THIRD_PARTY) / "qdrant")
RABITQ_LIB_ROOT = _env("RABITQ_LIB_ROOT", EXP / "experiment" / "_deps" / "RaBitQ-Library")

# Conda installation holding the environments of exp/envs/*.yml (base, hnsw, rabitq-cfr).
_conda_exe = os.environ.get("CONDA_EXE")
CONDA_ROOT = _env("CONDA_ROOT", Path(_conda_exe).parents[1] if _conda_exe else Path.home() / "miniconda3")

# Export the resolved values, so that child processes and "$VAR" references in manifests see the same locations.
for _name, _value in list(globals().items()):
    if _name.isupper() and isinstance(_value, str):
        os.environ.setdefault(_name, _value)
