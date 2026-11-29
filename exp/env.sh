# Locations used by the BBQ build and the experiment runners.   Usage:  source exp/env.sh
# Every variable keeps a value you exported before sourcing; the defaults are relative to this repository.
# The Python runners read the same variables through exp/scripts/bbq_env.py.

BBQ_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." && pwd)"
export BBQ_ROOT

# --- toolchain ----------------------------------------------------------------------------
# Upstream FAISS 46def469 built with AVX2 (`make faiss` puts it in third_party/faiss).
export THIRD_PARTY="${THIRD_PARTY:-${BBQ_ROOT}/third_party}"
export FAISS_ROOT="${FAISS_ROOT:-${THIRD_PARTY}/faiss}"
export FAISS_BUILD="${FAISS_BUILD:-${FAISS_ROOT}/build/faiss}"        # holds libfaiss_avx2.{a,so}
export BLAS_LIB="${BLAS_LIB:-}"                                      # directory of libopenblas, if not on the default path
export CONDA_LIB="${BLAS_LIB}"                                       # older name of BLAS_LIB used by some runners

# --- compared systems (exp/baselines/README.md: pinned commit + patch for each) -------------
export DISKVECLAB_ROOT="${DISKVECLAB_ROOT:-${THIRD_PARTY}/DiskVecLab}"
export PIPEANN_ROOT="${PIPEANN_ROOT:-${THIRD_PARTY}/PipeANN}"
export SPTAG_ROOT="${SPTAG_ROOT:-${THIRD_PARTY}/SPTAG}"
export RABITQ_SSD_ROOT="${RABITQ_SSD_ROOT:-${THIRD_PARTY}/RaBitQ-SSD}"
export RESQ_ROOT="${RESQ_ROOT:-${THIRD_PARTY}/RESQ}"
export QDRANT_ROOT="${QDRANT_ROOT:-${THIRD_PARTY}/qdrant}"
export RABITQ_LIB_ROOT="${RABITQ_LIB_ROOT:-${BBQ_ROOT}/exp/experiment/_deps/RaBitQ-Library}"   # made by `make workspace`

# --- data (exp/DATA.md): embeddings, ground truth, splits, indexes. Use the NVMe SSD under test. --------
export BBQ_DATA_ROOT="${BBQ_DATA_ROOT:-${BBQ_ROOT}/data}"
export BBQ_DATA="${BBQ_DATA:-${BBQ_DATA_ROOT}}"                      # the 16 main configurations, splits, indexes
export BBQ_DATA2="${BBQ_DATA2:-${BBQ_DATA_ROOT}}"                    # BEIR OpenAI sets, MS MARCO 100M, Fig 18 inputs
export BBQ_DATA3="${BBQ_DATA3:-${BBQ_DATA_ROOT}}"                    # datasets/glove-100-angular.hdf5 of the Sec 2-3 analysis
export ANN_BENCH_DATA="${ANN_BENCH_DATA:-${BBQ_DATA_ROOT}/ann-benchmark-data}"

# --- Python environments (exp/envs/*.yml) ---------------------------------------------------
#   base        python 3.12: plotting, data preparation
#   hnsw        python 3.11: FAISS-side runners
#   rabitq-cfr  python 3.11: RaBitQ-Library v0.5.1 binding
if [[ -z "${CONDA_ROOT:-}" ]]; then
  if [[ -n "${CONDA_EXE:-}" ]]; then CONDA_ROOT="$(dirname "$(dirname "${CONDA_EXE}")")"
  else CONDA_ROOT="$(conda info --base 2>/dev/null || echo "${HOME}/miniconda3")"; fi
fi
export CONDA_ROOT
