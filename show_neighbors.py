import sys
import json
import math
from typing import Any, Dict, List, Tuple

USAGE = """
Usage:
  python show_neighbors.py path/to/enriched_results.json [seed1] [seed2] ...
If no seeds are provided, defaults to: alfredo, tomato sauce, apple sauce, pesto, bbq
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


def display_name(d: Dict[str, Any]) -> str:
    return d.get("friendlyName") or d.get("name") or d.get("title") or str(d.get("id"))


def find_seeds(docs: List[Dict[str, Any]], term: str) -> List[int]:
    t = term.lower()
    idxs = []
    for i, d in enumerate(docs):
        name = display_name(d).lower()
        if t in name and isinstance(d.get("embedding"), list):
            idxs.append(i)
    return idxs


def top_neighbors(docs: List[Dict[str, Any]], idx: int, k: int = 5) -> List[Tuple[float, int]]:
    src = docs[idx]
    src_emb = src.get("embedding")
    pairs: List[Tuple[float, int]] = []
    for j, d in enumerate(docs):
        if j == idx:
            continue
        emb = d.get("embedding")
        if not isinstance(emb, list):
            continue
        sim = cosine_similarity(src_emb, emb)
        pairs.append((sim, j))
    pairs.sort(key=lambda x: x[0], reverse=True)
    return pairs[:k]


def main() -> None:
    if len(sys.argv) < 2:
        print(USAGE)
        sys.exit(1)
    path = sys.argv[1]
    seeds = sys.argv[2:] or ["alfredo", "tomato sauce", "apple sauce", "pesto", "bbq"]

    docs = load_docs(path)
    print(f"Loaded {len(docs)} documents")

    for term in seeds:
        idxs = find_seeds(docs, term)
        if not idxs:
            print(f"\nSeed '{term}': no matches found")
            continue
        print(f"\nSeed '{term}': {len(idxs)} matches (showing first)")
        idx = idxs[0]
        print(f"  Query: {display_name(docs[idx])}")
        neighbors = top_neighbors(docs, idx, k=5)
        for rank, (sim, j) in enumerate(neighbors, 1):
            print(f"    {rank}. {sim:.3f} :: {display_name(docs[j])}")

if __name__ == "__main__":
    main()
