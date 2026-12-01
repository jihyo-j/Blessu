# Data

The datasets are **not** in this repository: about 120 GB of FP32 vectors for the 16 main configurations, plus the
MRL ladder, the 100M scale set and prebuilt indexes. This file lists:
- exactly what every runner reads,
- where the runners expect it, relative to the data roots of `env.sh`,
- what is known about how each file was produced.

| Root (`exp/env.sh`) | Holds |
|---|---|
| `$BBQ_DATA` | the 16 main configurations (`.fbin` / `.ibin`), their calibration/test splits and the built indexes |
| `$BBQ_DATA2` | the BEIR text-embedding-3 sets (`beir_emb/`), MS MARCO Qwen 1M-101M (`msmarco-qwen1024/`, `qwen100m/`), the Sec 2-3 embeddings (`SYN/emb/`) |
| `$BBQ_DATA3` | `datasets/glove-100-angular.hdf5` (Sec 2-3) |
| `$ANN_BENCH_DATA` | MS MARCO BGE-1024 and the DBpedia rows taken from ann-benchmarks-style releases |

All four default to `data/` in the repository (`$BBQ_DATA_ROOT`); point them at the NVMe SSD under test.

## File formats

| ext | layout |
|---|---|
| `.fbin` | `int32 n, int32 d`, then `n*d` float32, row-major. Vectors are L2-normalised (cosine = inner product). |
| `.fp32.header4096.fbin` | same payload with the header padded to 4096 B, so every row starts 4 KiB-aligned for `O_DIRECT`. `bbq_hnsw --fp-rerank-path` writes it on first use. |
| `.ibin` | `int32 n, int32 k`, then `n*k` int32 neighbour ids (exact cosine top-k; ties broken by id). |
| splits | `seed<S>.cal<C>.test<T>.{cal,test}.{query.fbin,gt.ibin}`, a random permutation of the query set, made by `make_split` in `scripts/run_adcbq_calibrated_threshold_overlap.py` (seed 11 for all paper runs). |

## The 16 configurations of Figs 9, 21, 22 (Table 5)

The list comes from `fig09_21_overall_t1/results/recall_qps_as_printed_t1.csv` (the `PANEL` map in
`plot/update_recall-qps_full16.py`). The OpenAI rows are BEIR sets encoded by
`data_prep/beir_embeddings/embed_all.py` and prepared for the runners by `scripts/prepare_openai_beir_11methods_inputs.py`
(manifest `$BBQ_DATA/openai_beir_11methods_t1/dataset_manifest.json`). The other rows are listed in the table further
below.

| corpus | OpenAI text-embedding-3-small (1536) | BGE (1024) | Qwen3-Embedding-0.6B (1024) | E5-Mistral-7B (4096) |
|---|---|---|---|---|
| NQ (1M, 3,452 q) | `sieun_nq_openai1536` | `nq_bge_m3_vanilla` (BGE-M3) | `nq_qwen06_1024` | `nq_e5mistral4096` |
| Quora (522,931, 10,000 q) | `sieun_quora_openai1536` | `quora_bge_m3_vanilla` (BGE-M3) | `quora_qwen1024` | `quora_e5mistral4096` |
| MS MARCO (1M, 6,980 q) | `sieun_msmarco_openai1536` | `msmarco_bgem3_1024` (BGE-M3) | `msmarco_qwen1024` | `msmarco_e5mistral4096` |
| DBpedia (1M, 400 q) | `sieun_dbpedia_entity_openai1536` | `dbpedia_bgem3_1024` (BGE-M3) | `dbpedia_qwen1024` | `dbpedia_e5mistral4096` |

Each set holds out 1,000 queries for calibration (DBpedia: 200 calibration + 200 test for BGE-M3 and OpenAI, 100 + 300 for
Qwen and E5).

Every BGE column is BAAI/bge-m3 (dense, CLS pooling, no query instruction). The two M3 sets of MS MARCO and DBpedia
were prepared by `scripts/run_msmarco_bgem3_campaign.py` / `scripts/run_dbpedia_bgem3_campaign.py`, which also run
every method of Figs 9/21/22 on them:
- `msmarco_bgem3_1024`: `$BBQ_DATA2/SYN/emb/msmarco-1m__vanilla_{docs,queries}.npy` (bge-m3 revision
  `5617a9f6`, max_len 256; the same 1M passages and 6,980 queries as the other MS MARCO rows).
- `dbpedia_bgem3_1024`: `$BBQ_DATA2/dbpedia_bgem3/{corpus_emb,query_emb}.npy` (BEIR dbpedia-entity test: every qrels
  document plus random documents, seed 42, up to 1M; title + " " + text, max_len 512; `SHA256SUMS` beside the files).
- Both are stored as fp16; the campaign re-normalises them to fp32 and computes the exact inner-product top-100 GT.

## Embedding generation (`data_prep/beir_embeddings/`)

The BEIR text-embedding-3 vectors were produced by `embed_all.py`, using the OpenAI API with the key read from the
environment:
- Corpus subsample: every document relevant in the split's qrels, plus random documents (seed 42) up to 1M.
- Input text: `(title + " " + text).strip()`, truncated at 8,000 tokens.
- Output: float32 vectors, L2-normalised.

The script downloads BEIR from Hugging Face (`BeIR/{name}`) and writes to `$BBQ_DATA2/beir_emb`. `SHA256SUMS` pins
every produced file. See that folder's `README.md` for usage and per-dataset counts. The text-embedding-3-large (3072-d) vectors used in Sec 3.2 come from the
same script.

## Files of the non-BEIR rows (registry: `scripts/run_v051_ssd_odirect_multidataset.py`)

The rows `msmarco_bge1024` (a 10,000-query set), `dbpedia_openai1536` (text-embedding-3-large, 999k) and
`dbpedia_bge1024` (99k) are **not** in the paper's figures. The OpenAI rows of the paper are the text-embedding-3-small
sets above.

Counts are taken from the runner's split manifest.

| key | corpus | model (as labelled in the runner) | dim | base rows | cal / test queries | base file (under its root) |
|---|---|---|---|---|---|---|
| nq_bge_m3_vanilla | NQ | BGE-M3 | 1024 | 1,000,000 | 1000 / 2452 | `$BBQ_DATA/nq_sieun_adcbq_rabitq/nq_vanilla_train.fbin` |
| nq_qwen06_1024 | NQ | Qwen3-Embedding-0.6B | 1024 | 1,000,000 | 1000 / 2452 | `$BBQ_DATA/nq_sieun_adcbq_rabitq/nq_vanilla-qw06_train.fbin` |
| nq_nemotron4096 | NQ | NVIDIA Nemotron-8B | 4096 | 1,000,000 | 1000 / 2452 | `$BBQ_DATA/nq_sieun_adcbq_rabitq/nq_vanilla-nem8_train.fbin` |
| nq_e5mistral4096 | NQ | E5-Mistral-7B | 4096 | 1,000,000 | 1000 / 2452 | `$BBQ_DATA/e5/nq_vanilla-e5m7_train.fbin` |
| quora_bge_m3_vanilla | Quora | BGE-M3 | 1024 | 522,931 | 1000 / 9000 | `$BBQ_DATA/quora_sieun_adcbq_rabitq/quora_vanilla_train.fbin` |
| quora_qwen1024 | Quora | Qwen3-Embedding-0.6B | 1024 | 522,931 | 1000 / 9000 | `$BBQ_DATA/quora_sieun_adcbq_rabitq/quora_vanilla-qw06_train.fbin` |
| quora_nemotron4096 | Quora | NVIDIA Nemotron-8B | 4096 | 522,931 | 1000 / 9000 | `$BBQ_DATA/quora_sieun_adcbq_rabitq/quora_vanilla-nem8_train.fbin` |
| quora_e5mistral4096 | Quora | E5-Mistral-7B | 4096 | 522,931 | 1000 / 9000 | `$BBQ_DATA/e5/quora_vanilla-e5m7_train.fbin` |
| msmarco_bge1024 | MS MARCO | BGE-1024 | 1024 | 1,000,000 | 1000 / 9000 | `$ANN_BENCH_DATA/msmarco/1m/bge_1m/msmarco-bge-1024-train.fbin` |
| msmarco_qwen1024 | MS MARCO | Qwen3-Embedding-0.6B | 1024 | 1,000,000 | 1000 / 5980 | `$BBQ_DATA/qwen/msmarco-1m__vanilla-qwen06b_train.fbin` |
| msmarco_e5mistral4096 | MS MARCO | E5-Mistral-7B | 4096 | 1,000,000 | 1000 / 5980 | `$BBQ_DATA/e5/msmarco-1m__vanilla-e5mistral_train.fbin` |
| dbpedia_bge1024 | DBpedia | BGE-1024 | 1024 | **99,000** | 200 / 800 | `$ANN_BENCH_DATA/deep_1B/3072/dbpedia-100k/bge/bge-1024-100k_train.fbin` |
| dbpedia_openai1536 | DBpedia | OpenAI text-embedding-3-large at 1536 dims (file: `openai-1536-1M`; each row is the L2-normalised first 1536 coordinates of `openai-3072-1M`) | 1536 | 999,000 | 200 / 800 | `$ANN_BENCH_DATA/deep_1B/3072/openai/openai-1536-1M-train.fbin` |
| dbpedia_qwen1024 | DBpedia | Qwen3-Embedding-0.6B | 1024 | 1,000,000 | 100 / 300 | `$BBQ_DATA/qwen/dbpedia-entity__vanilla-qwen06b_train.fbin` |
| dbpedia_e5mistral4096 | DBpedia | E5-Mistral-7B | 4096 | 1,000,000 | 100 / 300 | `$BBQ_DATA/e5/dbpedia-entity__vanilla-e5mistral_train.fbin` |

Query and ground-truth files sit next to each base file, with the same stem and a `_query.fbin` / `_neighbors*.ibin`
(or `.ibin`) suffix.

Table 5 describes the BEIR sets above for the OpenAI rows and DBpedia BGE.

## Other sets

| Used by | Data | Prepared by (in `scripts/`) | Source on the testbed |
|---|---|---|---|
| Fig 16 (MRL 256–4096) | NQ, Qwen3-Embedding-8B, truncated + renormalised per width, GT recomputed per width | `prepare_nq_qwen8_mrl_inputs.py` | `$BBQ_DATA/nq_sieun_adcbq_rabitq` → `$BBQ_DATA/nq_qwen8_mrl_four_methods_t1` (17 GB) |
| Fig 17 (10M / 50M / 100M) | MS MARCO passages, Qwen3-Embedding-0.6B | `prepare_msmarco_qwen1024_100m_scalability_inputs.py` | `$BBQ_DATA2/qwen100m` |
| Fig 18 (1M + 100M inserts) | same 101M pool, 4 KiB-aligned | `prepare_msmarco_qwen1024_101m_dynamic_inputs.py` | `$BBQ_DATA2/{msmarco-qwen1024,qwen100m}` → 414 GB aligned file |
| Figs 14/15/19 OpenAI-1536 | BEIR MS MARCO, OpenAI text-embedding-3-small (key `sieun_msmarco_openai1536`) | `prepare_openai_beir_11methods_inputs.py` | `$BBQ_DATA/openai_beir_11methods_t1/dataset_manifest.json`; `run_full16_12methods_t24.py` copies these paths into `experiment/full16_12methods_t24/dataset_manifest.json`, which the Fig 19 runner reads |

## Secs 2–3 workload analysis

`sec2_3_analysis/harness/src/common.py` defines its own 20 configurations (exhaustive scoring, 2,000 queries each).
Two of them are OpenAI ada-002 sets (`msmarco_ada2`: ann-benchmarks `msmarco-v1-openai-ada2-1M`; `dbpedia_ada2`:
`dbpedia-openai-1000k-angular`). The manuscript's Sec 3 statistics are over the other 18 (see `sec2_3_analysis/README.md`).

## Not in this repository

- **Vectors.** They are too large for git. They need a data release (e.g. a Hugging Face dataset with the `.npy` /
  `.fbin` / `.ibin` files and the SHA256SUMS), or the scripts above plus API access.
- **Encoders other than OpenAI.** The encoding of the BGE, Qwen3 and E5 vectors (model revisions, query instructions)
  was done outside these scripts. Their `.fbin` files are the runners' starting point.

## References

Cite the corpora and encoders below when you use these vectors. Corpus sizes, query counts and splits are given above.

**Corpora and benchmarks**

| Data | Used in | Reference |
|---|---|---|
| BEIR (NQ, Quora, MS MARCO, DBpedia-Entity, FEVER as retrieval sets) | all text workloads | N. Thakur, N. Reimers, A. Rücklé, A. Srivastava, I. Gurevych. *BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models.* NeurIPS Datasets and Benchmarks, 2021. [arXiv:2104.08663](https://arxiv.org/abs/2104.08663) |
| MS MARCO passages | MS MARCO rows, Figs 17-18 (up to 101M passages) | T. Nguyen, M. Rosenberg, X. Song, J. Gao, S. Tiwary, R. Majumder, L. Deng. *MS MARCO: A Human Generated MAchine Reading COmprehension Dataset.* CoCo@NeurIPS, 2016. [arXiv:1611.09268](https://arxiv.org/abs/1611.09268) |
| Natural Questions | NQ rows, Fig 16 | T. Kwiatkowski et al. *Natural Questions: A Benchmark for Question Answering Research.* TACL 7:452-466, 2019. [doi:10.1162/tacl_a_00276](https://doi.org/10.1162/tacl_a_00276) |
| Quora (BEIR's duplicate-question retrieval set) | Quora rows | S. Iyer, N. Dandekar, K. Csernai. *First Quora Dataset Release: Question Pairs.* Quora, 2017 |
| DBpedia-Entity v2 | DBpedia rows | F. Hasibi, F. Nikolaev, C. Xiong, K. Balog, S. E. Bratsberg, A. Kotov, J. Callan. *DBpedia-Entity v2: A Test Collection for Entity Search.* SIGIR, 2017. [doi:10.1145/3077136.3080751](https://doi.org/10.1145/3077136.3080751) |
| FEVER | Secs 2-3 | J. Thorne, A. Vlachos, C. Christodoulopoulos, A. Mittal. *FEVER: a Large-scale Dataset for Fact Extraction and VERification.* NAACL, 2018. [doi:10.18653/v1/N18-1074](https://doi.org/10.18653/v1/N18-1074) |
| SIFT1M, GIST1M | Secs 2-3 (control workloads) | H. Jégou, M. Douze, C. Schmid. *Product Quantization for Nearest Neighbor Search.* IEEE TPAMI 33(1), 2011. [doi:10.1109/TPAMI.2010.57](https://doi.org/10.1109/TPAMI.2010.57) |
| GloVe-100 (`glove-100-angular`) | Secs 2-3 (control workload) | J. Pennington, R. Socher, C. D. Manning. *GloVe: Global Vectors for Word Representation.* EMNLP, 2014. [doi:10.3115/v1/D14-1162](https://doi.org/10.3115/v1/D14-1162); file from ANN-Benchmarks: M. Aumüller, E. Bernhardsson, A. Faithfull. *ANN-Benchmarks: A Benchmarking Tool for Approximate Nearest Neighbor Algorithms.* Information Systems 87, 2020. [doi:10.1016/j.is.2019.02.006](https://doi.org/10.1016/j.is.2019.02.006) |

**Encoders**

| Encoder (checkpoint) | Used in | Reference |
|---|---|---|
| BGE-M3 (`BAAI/bge-m3`) | BGE rows, Secs 2-3 | J. Chen, S. Xiao, P. Zhang, K. Luo, D. Lian, Z. Liu. *M3-Embedding: Multi-Linguality, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation.* Findings of ACL, 2024. [arXiv:2402.03216](https://arxiv.org/abs/2402.03216) |
| BGE-large / BGE-base v1.5 (`BAAI/bge-large-en-v1.5`, `BAAI/bge-base-en-v1.5`) | Secs 2-3 (DBpedia) | S. Xiao, Z. Liu, P. Zhang, N. Muennighoff, et al. *C-Pack: Packed Resources For General Chinese Embeddings.* SIGIR, 2024. [arXiv:2309.07597](https://arxiv.org/abs/2309.07597) |
| Qwen3-Embedding-0.6B / -8B (`Qwen/Qwen3-Embedding-0.6B`, `Qwen/Qwen3-Embedding-8B`) | Qwen rows; 8B MRL ladder (Figs 2-3, 16) | Y. Zhang et al. *Qwen3 Embedding: Advancing Text Embedding and Reranking Through Foundation Models.* 2025. [arXiv:2506.05176](https://arxiv.org/abs/2506.05176) |
| E5-Mistral-7B (`intfloat/e5-mistral-7b-instruct`) | E5 rows | L. Wang, N. Yang, X. Huang, L. Yang, R. Majumder, F. Wei. *Improving Text Embeddings with Large Language Models.* ACL, 2024. [arXiv:2401.00368](https://arxiv.org/abs/2401.00368) |
| Llama-Embed-Nemotron-8B (`nvidia/llama-embed-nemotron-8b`) | Secs 2-3 (NQ, Quora) | Y. Babakhin et al. *Llama-Embed-Nemotron-8B: A Universal Text Embedding Model for Multilingual and Cross-Lingual Tasks.* 2025. [arXiv:2511.07025](https://arxiv.org/abs/2511.07025) |
| OpenAI text-embedding-3-small / -large | OpenAI rows; Sec 3.2 width sweep | OpenAI. *New embedding models and API updates.* January 25, 2024. <https://openai.com/index/new-embedding-models-and-api-updates/> |
| OpenAI text-embedding-ada-002 | Secs 2-3 (`msmarco_ada2`, `dbpedia_ada2`) | OpenAI. *New and improved embedding model.* December 15, 2022. <https://openai.com/index/new-and-improved-embedding-model/> |

The truncated widths of the Qwen3-Embedding-8B ladder rely on Matryoshka representation learning: A. Kusupati et al.
*Matryoshka Representation Learning.* NeurIPS, 2022. [arXiv:2205.13147](https://arxiv.org/abs/2205.13147)
