"""Deterministic local text embeddings (sparse TF-IDF over unigrams + bigrams).

No model downloads or network access. An EmbeddingProvider swap (sentence-transformers,
Bedrock) is a future change; the rest of the app only uses vectorize()/cosine().
"""
from __future__ import annotations

import math
import re
from collections import Counter

STOP = set(
    "a an the of to and or is are be in on at for with by from as it its this that these "
    "those may must can will shall do does how what when where who which i my me you your "
    "we our us any all per than then so if up".split()
)


def tokenize(text: str, keep_numbers: bool = True) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        if not keep_numbers and w.isdigit():
            continue
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


def features(tokens: list[str]) -> list[str]:
    return tokens + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])]


def build_idf(token_lists: list[list[str]]) -> tuple[dict[str, float], float]:
    n = len(token_lists)
    df: Counter = Counter()
    for toks in token_lists:
        df.update(set(features(toks)))
    idf = {f: math.log((1 + n) / (1 + d)) + 1.0 for f, d in df.items()}
    return idf, math.log(1 + n) + 1.0


def vectorize(tokens: list[str], idf: dict[str, float], default_idf: float) -> dict[str, float]:
    tf = Counter(features(tokens))
    vec = {f: (1 + math.log(c)) * idf.get(f, default_idf) for f, c in tf.items()}
    norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
    return {f: v / norm for f, v in vec.items()}


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(f, 0.0) for f, v in a.items())
