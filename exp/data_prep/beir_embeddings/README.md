# BEIR OpenAI embeddings (NQ / Quora / MS MARCO / DBpedia-entity)

`embed_all.py` produces the text-embedding-3 vectors behind the OpenAI-1536 rows of Table 5 (and the 3072-d
text-embedding-3-large vectors used in Sec 3.2):

```bash
export OPENAI_API_KEY=...            # the script reads it from the environment
source exp/env.sh                    # output goes to $BBQ_DATA2/beir_emb (override: BEIR_EMB_OUT)
python3 exp/data_prep/beir_embeddings/embed_all.py
(cd "$BBQ_DATA2/beir_emb" && sha256sum -c /path/to/BBQ/exp/data_prep/beir_embeddings/SHA256SUMS)
```

- Models: `text-embedding-3-small` (1536-d) and `text-embedding-3-large` (3072-d), float32, L2-normalised by the API
  (inner product = cosine).
- Source: Hugging Face `BeIR/{name}` and `BeIR/{name}-qrels`.
- Corpus subsample: every document relevant (score > 0) in the split's qrels, plus random documents (seed 42) up to 1M.
- Input text: `(title + " " + text).strip()`, truncated at 8,000 tokens.

| dataset | queries (split) | corpus (sampled / full) |
|---|---|---|
| nq | 3,452 (test) | 1,000,000 / 2,681,468 |
| quora | 10,000 (test) | 522,931 (full) |
| msmarco | 6,980 (dev) | 1,000,000 / 8,841,823 |
| dbpedia-entity | 400 (test) | 1,000,000 / 4,635,922 |

Files per dataset directory:
- `corpus.jsonl`, `queries.jsonl`: row *i* of each `.npy` is line *i* of the matching `.jsonl`;
- `qrels_<split>.tsv`: query-id, corpus-id, score;
- `corpus_<model>.npy`, `queries_<model>.npy`.

`exp/scripts/prepare_openai_beir_11methods_inputs.py` converts them into the `.fbin` / `.ibin` inputs of the runners.
