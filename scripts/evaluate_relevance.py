"""Evaluate cosine-distance filtering on a labelled local fixture.

The model must already be cached. This script never connects to PostgreSQL.
"""

import argparse
import json
from pathlib import Path

DEFAULT_FIXTURE = Path(__file__).parent / "evaluation" / "relevance_fixture.json"


def evaluate(queries, rankings, max_distance, top_k=5):
    if top_k < 1 or not 0 <= max_distance <= 2:
        raise ValueError("Invalid top_k or cosine distance")
    positive = negative = positive_hits = negative_abstentions = 0
    precision = recall = reciprocal_rank = 0.0
    for query in queries:
        relevant = set(query["relevant"])
        ranked = [source for source, distance in rankings[query["id"]]
                  if distance <= max_distance][:top_k]
        if not relevant:
            negative += 1
            negative_abstentions += not ranked
            continue
        positive += 1
        hits = [i for i, source in enumerate(ranked, 1) if source in relevant]
        positive_hits += bool(hits)
        precision += len(hits) / top_k
        recall += len(hits) / len(relevant)
        reciprocal_rank += 1 / hits[0] if hits else 0
    return {
        "positive_queries": positive,
        "negative_queries": negative,
        "positive_hit_rate": positive_hits / positive if positive else 0,
        "negative_abstention_rate": negative_abstentions / negative if negative else 0,
        "precision_at_k": precision / positive if positive else 0,
        "recall_at_k": recall / positive if positive else 0,
        "mrr_at_k": reciprocal_rank / positive if positive else 0,
    }


def choose_threshold(queries, rankings, top_k=5):
    if not any(q["relevant"] for q in queries) or not any(not q["relevant"] for q in queries):
        raise ValueError("Calibration requires positive and negative queries")
    choices = []
    for step in range(1, 81):
        distance = step / 40
        metrics = evaluate(queries, rankings, distance, top_k)
        if metrics["negative_abstention_rate"] == 1:
            choices.append((metrics["recall_at_k"], metrics["mrr_at_k"], distance))
    if not choices:
        raise ValueError("No threshold rejects every development negative query")
    # Prefer the largest cutoff with the same dev recall and no negative hits.
    return max(choices)[2]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--max-distance", type=float, help="Evaluate a fixed threshold instead of selecting on dev")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    fixture = json.loads(args.fixture.read_text(encoding="utf-8"))
    sources, queries = fixture["sources"], fixture["queries"]
    source_ids = {source["id"] for source in sources}
    if len(source_ids) != len(sources) or len({q["id"] for q in queries}) != len(queries):
        raise ValueError("Source and query IDs must be unique")
    if any(not set(q["relevant"]) <= source_ids or q["split"] not in {"dev", "holdout"} for q in queries):
        raise ValueError("Invalid relevance labels or split")

    from Backend.semantic_search_engine.app.embedder import _get_model

    model = _get_model()
    vectors = model.encode([s["text"] for s in sources], normalize_embeddings=True, show_progress_bar=False)
    query_vectors = model.encode([q["text"] for q in queries], normalize_embeddings=True, show_progress_bar=False)
    rankings = {}
    for query, vector in zip(queries, query_vectors):
        rankings[query["id"]] = sorted(
            ((source["id"], max(0.0, min(2.0, 1.0 - float(vector @ source_vector))))
             for source, source_vector in zip(sources, vectors)),
            key=lambda item: (item[1], item[0]),
        )
    dev = [q for q in queries if q["split"] == "dev"]
    holdout = [q for q in queries if q["split"] == "holdout"]
    distance = args.max_distance if args.max_distance is not None else choose_threshold(dev, rankings, args.top_k)
    result = {
        "max_cosine_distance": distance,
        "top_k": args.top_k,
        "selection": "fixed" if args.max_distance is not None else "dev only, zero dev negative matches",
        "dev": evaluate(dev, rankings, distance, args.top_k),
        "holdout": evaluate(holdout, rankings, distance, args.top_k),
        "limitation": "Synthetic examples only. Validate on an approved representative corpus before production calibration.",
    }
    rendered = json.dumps(result, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
