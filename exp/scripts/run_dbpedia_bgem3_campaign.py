#!/usr/bin/env python3
"""DBpedia BGE-M3 arm of the main matrix: same methods/arguments as the MS MARCO BGE-M3 campaign.

Replaces the paper's DBpedia BGE arm, which used BAAI/bge-large-en-v1.5 (``vanilla-bgel``),
with BAAI/bge-m3 embeddings of the same 1M DBpedia-entity corpus.  Everything except the
inputs is inherited from ``run_msmarco_bgem3_campaign.py`` (M=24, efC=200, 20-point ef grid,
3 rounds, d/8-byte codes, T=1 and T=24, same phase order and cleanup).  The 1M DBpedia-entity
corpus has 400 queries; the seed-11 split is 200 calibration / 200 test (chosen for this arm;
the qwen1024/e5mistral4096 1M DBpedia arms used 100/300).

The source is located by encoder, not by file name: the first ``*_manifest.json`` under
SEARCH_ROOTS whose corpus is dbpedia-entity and whose encoder_hf_id is BAAI/bge-m3; failing that,
sieun's export in SIEUN_EXPORT (adapted to the same manifest fields).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from bbq_env import BBQ_DATA, BBQ_DATA2

import run_msmarco_bgem3_campaign as base

KEY = "dbpedia_bgem3_1024"
CALIBRATION_ROWS = 200
SEARCH_ROOTS = (
    Path(f"{BBQ_DATA2}/SYN/emb"),
    Path(BBQ_DATA2),
)
# sieun's export of 2026-11-29 (BEIR dbpedia-entity test, 400 queries; 1M docs = all 40,724 qrels docs + seed-42
# random fill; title + ' ' + text, max_len 512, no query instruction; fp16 unit-normalised).  Its rows are NOT in
# the order of SYN/emb/dbpedia-entity__vanilla-bgel_docs.npy (same 400 queries in the same order); the exact GT
# is recomputed from these vectors, so the row order does not matter.
SIEUN_EXPORT = Path(f"{BBQ_DATA2}/dbpedia_bgem3")


def _from_sieun_export(root: Path) -> tuple[Path, Path, Path] | None:
    """Adapt the export layout (_manifest.json, corpus_emb.npy, query_emb.npy) to the SYN manifest fields."""
    manifest, docs, queries = root / "_manifest.json", root / "corpus_emb.npy", root / "query_emb.npy"
    if not (manifest.is_file() and docs.is_file() and queries.is_file()):
        return None
    meta = json.loads(manifest.read_text(encoding="utf-8"))
    if meta.get("status") != "COMPLETE" or not str(meta.get("model", "")).startswith("BAAI/bge-m3"):
        return None
    sums = dict(reversed(line.split(None, 1)) for line in (root / "SHA256SUMS").read_text().split("\n") if line.strip()) \
        if (root / "SHA256SUMS").is_file() else {}
    adapted = {
        "corpus": "dbpedia-entity", "encoder": "bge-m3", "encoder_hf_id": "BAAI/bge-m3", "encoder_revision": None,
        "dim": int(meta["files"]["corpus_emb.npy"]["shape"][1]), "pooling": "cls", "max_len": 512,
        "query_prefix": "", "doc_prefix": "",
        "n_docs": int(meta["files"]["corpus_emb.npy"]["shape"][0]),
        "n_queries": int(meta["files"]["query_emb.npy"]["shape"][0]),
        "source_manifest": str(manifest), "source_manifest_fields": meta, "sha256": sums,
    }
    out = Path(__file__).resolve().parent / "dbpedia_bgem3_campaign" / "source_encoder_manifest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(adapted, indent=2) + "\n", encoding="utf-8")
    return out, docs, queries


def find_source(explicit: str | None = None) -> tuple[Path, Path, Path] | None:
    """Return (manifest, docs.npy, queries.npy) for DBpedia BGE-M3, or None if absent."""
    candidates = [Path(explicit)] if explicit else [
        p for root in SEARCH_ROOTS if root.is_dir()
        for p in (sorted(root.glob("*_manifest.json")) if root.name == "emb"
                  else sorted(root.glob("**/*dbpedia*manifest*.json")))
    ]
    for manifest in candidates:
        try:
            meta = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if meta.get("encoder_hf_id") != "BAAI/bge-m3" or "dbpedia" not in str(meta.get("corpus", "")).lower():
            continue
        stem = manifest.name[: -len("_manifest.json")]
        docs = manifest.with_name(f"{stem}_docs.npy")
        queries = manifest.with_name(f"{stem}_queries.npy")
        if docs.is_file() and queries.is_file():
            return manifest, docs, queries
    return None if explicit else _from_sieun_export(SIEUN_EXPORT)


def configure(source: tuple[Path, Path, Path]) -> None:
    """Point the inherited campaign at DBpedia BGE-M3 (module globals are read at call time)."""
    manifest, docs, queries = source
    base.KEY = KEY
    base.SOURCE_ENCODER_MANIFEST, base.SOURCE_DOCS, base.SOURCE_QUERIES = manifest, docs, queries
    base.CALIBRATION_ROWS = CALIBRATION_ROWS
    base.RESULT_ROOT = base.EXP / "dbpedia_bgem3_campaign"
    base.EXTERNAL_ROOT = Path(f"{BBQ_DATA}/dbpedia_bgem3_campaign")
    base.DATA_ROOT = base.EXTERNAL_ROOT / "data" / KEY
    base.INDEX_ROOT = base.EXTERNAL_ROOT / "indexes" / KEY
    base.MANIFEST = base.RESULT_ROOT / "dataset_manifest.json"
    base.STATUS = base.RESULT_ROOT / "campaign_status.json"
    base.LOG_ROOT = base.RESULT_ROOT / "logs"

    inherited_prepare = base.prepare

    def prepare() -> dict[str, object]:
        spec = inherited_prepare()          # writes data, exact GT, manifest (corpus says MSMARCO)
        spec.update(corpus="DBpedia", source_manifest=str(manifest))
        payload = json.loads(base.MANIFEST.read_text(encoding="utf-8"))
        payload["datasets"] = [spec]
        base.atomic_json(base.MANIFEST, payload)
        return spec

    base.prepare = prepare


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--source-manifest", help="explicit *_manifest.json (default: search by encoder)")
    parser.add_argument("--find-only", action="store_true", help="print the located source and exit")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--pilot-rounds", type=int, default=1)
    parser.add_argument("--cpu", type=int, default=39)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    source = find_source(args.source_manifest)
    if args.find_only:
        print("\n".join(map(str, source)) if source else "NOT FOUND")
        return 0 if source else 1
    if source is None:
        print("DBpedia BGE-M3 source not found under " + ", ".join(map(str, SEARCH_ROOTS)), file=sys.stderr)
        return 2
    sums = json.loads(source[0].read_text(encoding="utf-8")).get("sha256") or {}
    for path in source[1:]:
        if path.name in sums:
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for block in iter(lambda: handle.read(1 << 24), b""):
                    digest.update(block)
            if digest.hexdigest() != sums[path.name]:
                raise SystemExit(f"{path}: sha256 {digest.hexdigest()} != SHA256SUMS {sums[path.name]}")
    configure(source)
    base.log(f"DBpedia BGE-M3 source: {source[0]} (sha256 checked: {sorted(p.name for p in source[1:] if p.name in sums)})")
    campaign = base.Campaign(args)
    campaign.state.setdefault("format", "dbpedia-bgem3-campaign-v1")
    if args.prepare_only:
        campaign.spec = base.prepare()
        return 0
    try:
        campaign.execute()
    except BaseException as error:
        campaign.save(stage="failed", error=f"{type(error).__name__}: {error}")
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
