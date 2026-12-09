"""Shared-source evidence ranking helpers used by the API and unit tests."""


def fuse_candidates(candidates, top_k):
    """Fuse independently ranked corpora using reciprocal rank fusion."""
    ranked = []
    for candidate in candidates:
        item = dict(candidate)
        item["fusion_score"] = 1.0 / (60 + item["source_rank"])
        ranked.append(item)
    ranked.sort(key=lambda item: (-item["fusion_score"], item["source_type"], item["source_id"]))

    sources = []
    contexts = []
    for rank, item in enumerate(ranked[:top_k], start=1):
        item["rank"] = rank
        item.pop("fusion_score", None)
        item.pop("source_rank", None)
        sources.append(item)
        page = item.get("page_number") or "unknown"
        contexts.append(
            f"[S{rank}] Source: {item['source_id']}\n"
            f"Title: {item['title']}\n"
            f"Page: {page}\n"
            f"Evidence: {item['excerpt']}"
        )
    return sources, contexts
