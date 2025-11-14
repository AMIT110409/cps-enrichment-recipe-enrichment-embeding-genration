import sys
import json
import math
from typing import Any, Dict, List, Tuple

USAGE = """
Usage:
  python verify_embeddings.py path/to/enriched_results.json

This will run basic quality checks on embeddings and print quick sanity metrics.
"""


def cosine_similarity(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def load_docs(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and isinstance(data.get("results"), list):
        return data["results"]
    if isinstance(data, list):
        return data
    raise ValueError("Input must be an array or an object with 'results' array")


def basic_checks(docs: List[Dict[str, Any]]) -> None:
    total = len(docs)
    with_embed = sum(1 for d in docs if isinstance(d.get("embedding"), list))
    dims_set = {len(d.get("embedding", [])) for d in docs if isinstance(d.get("embedding"), list)}
    bad_dims = sum(1 for d in docs if isinstance(d.get("embedding"), list) and len(d["embedding"]) != d.get("embedding_dimensions"))

    norms = []
    zeros = 0
    nans = 0
    infs = 0
    for d in docs:
        emb = d.get("embedding")
        if not isinstance(emb, list):
            continue
        s = 0.0
        has_nan = False
        has_inf = False
        for v in emb:
            if isinstance(v, float):
                if math.isnan(v):
                    has_nan = True
                if math.isinf(v):
                    has_inf = True
            s += float(v) * float(v)
        if has_nan:
            nans += 1
        if has_inf:
            infs += 1
        norm = math.sqrt(s)
        norms.append(norm)
        if norm == 0.0:
            zeros += 1

    if norms:
        min_norm = min(norms)
        max_norm = max(norms)
        avg_norm = sum(norms) / len(norms)
    else:
        min_norm = max_norm = avg_norm = 0.0

    print("=== Embedding Presence & Shape ===")
    print(f"Total docs: {total}")
    print(f"Docs with embedding: {with_embed}")
    print(f"Unique dimensions found: {sorted(dims_set)}")
    print(f"Dim mismatches vs 'embedding_dimensions': {bad_dims}")

    print("\n=== Value Sanity ===")
    print(f"Zero-norm vectors: {zeros}")
    print(f"Vectors with NaN: {nans}")
    print(f"Vectors with Inf: {infs}")
    print(f"Norms -> min: {min_norm:.4f}, max: {max_norm:.4f}, avg: {avg_norm:.4f}")


def pick_by_name(docs: List[Dict[str, Any]], contains: str) -> List[Dict[str, Any]]:
    out = []
    term = contains.lower()
    for d in docs:
        name = (d.get("friendlyName") or d.get("name") or d.get("title") or "").lower()
        if term in name and isinstance(d.get("embedding"), list):
            out.append(d)
    return out


def similarity_sanity(docs: List[Dict[str, Any]]) -> None:
    print("\n=== Semantic Sanity (Cosine Similarity) ===")
    # Try a few intuitive groups
    groups = [
        ("apple sauce", pick_by_name(docs, "apple sauce")),
        ("alfredo", pick_by_name(docs, "alfredo")),
        ("bbq sauce", pick_by_name(docs, "bbq")),
        ("pesto", pick_by_name(docs, "pesto")),
        ("tomato sauce", pick_by_name(docs, "tomato sauce")),
    ]

    for label, items in groups:
        if len(items) < 2:
            continue
        # Compute average pairwise similarity within group
        sims: List[float] = []
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                sims.append(cosine_similarity(items[i]["embedding"], items[j]["embedding"]))
        if sims:
            sims.sort(reverse=True)
            print(f"Group '{label}': count={len(items)}, avg={sum(sims)/len(sims):.3f}, top={sims[0]:.3f}")

    # Cross-group sanity: apple sauce vs enchilada, expect lower similarity than within-group
    apples = pick_by_name(docs, "apple sauce")
    ench = pick_by_name(docs, "enchilada")
    if apples and ench:
        sims = [cosine_similarity(apples[0]["embedding"], e["embedding"]) for e in ench]
        print(f"Cross 'apple sauce' vs 'enchilada' avg={sum(sims)/len(sims):.3f}")

    # Print a few example pairs with highest similarity overall among first 20 docs
    pool = [d for d in docs[:20] if isinstance(d.get("embedding"), list)]
    pairs: List[Tuple[float, Tuple[str, str]]] = []
    for i in range(len(pool)):
        for j in range(i + 1, len(pool)):
            a = pool[i]
            b = pool[j]
            sim = cosine_similarity(a["embedding"], b["embedding"]) 
            a_name = a.get("friendlyName") or a.get("name") or a.get("title")
            b_name = b.get("friendlyName") or b.get("name") or b.get("title")
            pairs.append((sim, (a_name, b_name)))
    pairs.sort(key=lambda x: x[0], reverse=True)
    print("\nTop similar pairs among first 20 items:")
    for sim, (a, b) in pairs[:5]:
        print(f"  {sim:.3f} :: {a}  <->  {b}")


def main() -> None:
    if len(sys.argv) < 2:
        print(USAGE)
        sys.exit(1)
    path = sys.argv[1]
    docs = load_docs(path)
    basic_checks(docs)
    similarity_sanity(docs)


if __name__ == "__main__":
    main()
