"""Calculate retrieval metrics from labelled qrels and ranked results JSON.

Expected qrels: {"query-id": ["relevant-source-id", ...]}
Expected runs: {"query-id": [{"source_id": "..."}, ...]} in rank order.
The script does not access a database, model, or document corpus.
"""

import argparse
import json
from pathlib import Path


def evaluate(qrels, runs, top_k=5):
    if top_k < 1:
        raise ValueError("top_k must be positive")
    query_metrics = []
    for query_id, relevant_ids in qrels.items():
        relevant = set(relevant_ids)
        ranked = [item["source_id"] for item in runs.get(query_id, [])][:top_k]
        hits = [rank for rank, source_id in enumerate(ranked, start=1) if source_id in relevant]
        query_metrics.append({
            "query_id": query_id,
            f"precision@{top_k}": len(hits) / top_k,
            f"recall@{top_k}": len(hits) / len(relevant) if relevant else 0.0,
            "reciprocal_rank": 1 / hits[0] if hits else 0.0,
        })
    count = len(query_metrics)
    if not count:
        raise ValueError("qrels must contain at least one query")
    keys = (f"precision@{top_k}", f"recall@{top_k}", "reciprocal_rank")
    return {
        "query_count": count,
        "top_k": top_k,
        "macro": {key: sum(row[key] for row in query_metrics) / count for key in keys},
        "per_query": query_metrics,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qrels", required=True, type=Path)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--output", type=Path, help="Optional output JSON path")
    args = parser.parse_args(argv)
    qrels = json.loads(args.qrels.read_text(encoding="utf-8"))
    runs = json.loads(args.run.read_text(encoding="utf-8"))
    result = evaluate(qrels, runs, args.top_k)
    rendered = json.dumps(result, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
