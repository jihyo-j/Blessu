#!/usr/bin/env bash
# Sec 1, plain candidate generation on MS MARCO Qwen-1024 (no calibration): 1-bit ADC search, then FP32 rerank of
# the whole candidate list (HNSW: the ef-sized pool; IVF: the top 4096 ADC candidates of the probed lists, as in the
# stored *.infeasible_cap4096.int16_nibble_fastscan32_v2 runs). Recall@10 against the exact cosine GT (binary output)
# and, from the dumped IDs (HNSW) / a second pass (IVF), against the supplied split GT. Sec 1 quotes no QPS:
# 8 threads on NUMA node 0, FP32 rows from the page cache (mmap), 1 round.
set -euo pipefail
: "${BBQ_DATA:?source exp/env.sh first}"
cd "$(dirname "${BASH_SOURCE[0]}")/../../experiment"   # exp/experiment (make workspace)
K=msmarco_qwen1024; S=calibrated_adcbq_ivf_vs_rabitq_ssd/splits/$K; TAG=seed11.cal1000.test5980
O=gt_exact_fix/$K/rerun/sec1_plain
QF=$S/$TAG.test.query.fbin
GTX=gt_exact_fix/$K/rerun/sec1_ivf/$TAG.test.gt_exact_cos.k10.ibin
GTL=$S/$TAG.test.gt.ibin
TRAIN=${BBQ_DATA}/qwen/msmarco-1m__vanilla-qwen06b_train.fbin
ALIGNED=${BBQ_DATA}/nq_quora_c16_rabitq/aligned_fp/msmarco_qwen1024.fp32.header4096.fbin
G=${BBQ_DATA}/msmarco_qwen1024_scale_v014/indexes/faiss_adcbq/msmarco-qwen1024-1m.fpgraph_pgbit_binary_hnsw.n1000000.d1024.M24.efC200.faiss
IVF=gt_exact_fix/$K/rerun/sec1_ivf/ext/adcbq_ivf/$K/$K.adcbq_int16_fastscan.ivf977.faiss  # rebuilt; reproduces the stored run
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
N0=(numactl --cpunodebind=0 --membind=0)

for ef in 96 112 128 144 160 192 224 256 320 384 512; do
  f=$O/hnsw.ef$ef.csv; [[ -s $f ]] && continue
  "${N0[@]}" ./adcbq_optimized/faiss_adcbq_hnsw_same_pool_calibration --dataset $K --train $TRAIN --query $QF --gt $GTX \
    --index $G --m 24 --ef-construction 200 --k 10 --max-queries 0 --rounds 1 --build-threads 8 --search-threads 8 \
    --adc-mode int16 --lut-mode nibble --graph-build fp --distance-mode adcbq --search-impl inline --code-layout block32 \
    --efs $ef --rerank-n $ef --candidate-pool-size $ef --fp-rerank-qd $ef \
    --rerank-dot fp32 --fp-rerank-source mmap --fp-rerank-norms onfetch \
    --out $f.tmp --final-labels-out $O/hnsw.ef$ef.labels.csv > $O/hnsw.ef$ef.log 2>&1
  mv $f.tmp $f
done

for gtname in exact legacy; do
  gt=$GTX; [[ $gtname == legacy ]] && gt=$GTL
  f=$O/ivf.$gtname.csv; [[ -s $f ]] && continue
  "${N0[@]}" ./faiss_fpivf_packed_asym_bq_ivf_calibrated --dataset $K --train $TRAIN --query $QF --gt $gt --index $IVF \
    --out $f.tmp --nlist 977 --nprobes 192 256 320 384 448 512 --rerank-n 4096 --k 10 --max-queries 0 --rounds 1 \
    --build-threads 8 --search-threads 8 --adc-mode int16 --lut-mode nibble --fastscan-layout \
    --rerank-dot fp32 --fp-rerank-source mmap --fp-rerank-path $ALIGNED > $O/ivf.$gtname.log 2>&1
  mv $f.tmp $f
done
echo DONE
