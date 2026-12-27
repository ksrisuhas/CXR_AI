"""Shared cosine-distance settings for local retrieval."""

import os

# Provisional value selected on the synthetic development fixture. Lower is closer.
DEFAULT_MAX_COSINE_DISTANCE = 0.45


def max_cosine_distance():
    value = float(os.getenv("RETRIEVAL_MAX_COSINE_DISTANCE", str(DEFAULT_MAX_COSINE_DISTANCE)))
    if not 0.0 <= value <= 2.0:
        raise ValueError("RETRIEVAL_MAX_COSINE_DISTANCE must be within [0, 2]")
    return value
