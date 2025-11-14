import sys
import json
import math
from typing import Any, Dict, List, Tuple

USAGE = """
Usage:
  python compare_embeddings.py local_enriched.json azure_enriched.json

Prints:
  - Dimension summary for both
  - Overlap of IDs
  - Cosine similarity correlation across shared items (name buckets)
"""

def load_docs(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and isinstance(data.get("results"), list):
        return data["results"]
    if isinstance(data, list):
        return data
    raise ValueError("Input must be an array or an object with 'results' array")


def cosine_similarity(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def dim_stats(docs: List[Dict[str, Any]]) -> List[int]:
    return sorted({len(d.get("embedding", [])) for d in docs if isinstance(d.get("embedding"), list)})


def key_of(d: Dict[str, Any]) -> str:
    return str(d.get("recipeId") or d.get("id") or d.get("name") or d.get("friendlyName") or "")


def make_map(docs: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {key_of(d): d for d in docs}


def main() -> None:
    if len(sys.argv) < 3:
        print(USAGE)
        sys.exit(1)

    local_path = sys.argv[1]
    azure_path = sys.argv[2]

    local_docs = load_docs(local_path)
    azure_docs = load_docs(azure_path)

    print("=== Dimensions ===")
    print(f"Local dims (unique): {dim_stats(local_docs)}")
    print(f"Azure dims (unique): {dim_stats(azure_docs)}")

    local_map = make_map(local_docs)
    azure_map = make_map(azure_docs)

    shared_keys = [k for k in local_map.keys() if k in azure_map]
    print(f"\nShared items: {len(shared_keys)} / local {len(local_docs)} / azure {len(azure_docs)}")

    # Compare self-similarity rankings within each set for a small pool
    pool = shared_keys[:50]
    print("\n=== Cross-set similarity correlation (heuristic) ===")
    # pick first 5 seeds
    for seed in pool[:5]:
        lseed = local_map[seed]
        aseed = azure_map[seed]
        if not isinstance(lseed.get("embedding"), list) or not isinstance(aseed.get("embedding"), list):
            continue
        # compute similarity to others in pool
        l_sims: List[Tuple[float, str]] = []
        a_sims: List[Tuple[float, str]] = []
        for other in pool:
            if other == seed:
                continue
            lo = local_map[other]
            ao = azure_map[other]
            if not isinstance(lo.get("embedding"), list) or not isinstance(ao.get("embedding"), list):
                continue
            l_sims.append((cosine_similarity(lseed["embedding"], lo["embedding"]), other))
            a_sims.append((cosine_similarity(aseed["embedding"], ao["embedding"]), other))
        # sort and take top-3
        l_sims.sort(key=lambda x: x[0], reverse=True)
        a_sims.sort(key=lambda x: x[0], reverse=True)
        l_top = [k for _, k in l_sims[:3]]
        a_top = [k for _, k in a_sims[:3]]
        overlap = len(set(l_top) & set(a_top))
        name = lseed.get("friendlyName") or lseed.get("name") or lseed.get("title") or seed
        print(f"Seed: {name} | top-3 overlap: {overlap}/3")

    print("\nTip: Use 'show_neighbors.py' separately on each file to inspect neighbors.")


if __name__ == "__main__":
    main()
