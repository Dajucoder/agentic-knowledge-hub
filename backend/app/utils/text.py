from __future__ import annotations

import math
import re
from collections import Counter
from hashlib import md5


def normalize_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text


def chunk_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    clean = normalize_text(text)
    if not clean:
        return []
    if len(clean) <= chunk_size:
        return [clean]

    step = max(1, chunk_size - chunk_overlap)
    chunks: list[str] = []
    for start in range(0, len(clean), step):
        part = clean[start : start + chunk_size]
        if part:
            chunks.append(part)
        if start + chunk_size >= len(clean):
            break
    return chunks


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for token in re.findall(r"[a-zA-Z0-9]+|[\u4e00-\u9fff]+", text.lower()):
        if re.fullmatch(r"[\u4e00-\u9fff]+", token):
            tokens.append(token)
            tokens.extend(list(token))
            if len(token) > 1:
                tokens.extend(token[idx : idx + 2] for idx in range(len(token) - 1))
        else:
            tokens.append(token)
    return [item for item in tokens if item]


def deterministic_embedding(text: str, dims: int = 64) -> list[float]:
    tokens = tokenize(text)
    if not tokens:
        return [0.0] * dims
    vec = [0.0] * dims
    for token in tokens:
        digest = md5(token.encode("utf-8")).digest()
        for index in range(dims):
            vec[index] += digest[index % len(digest)] / 255.0
    norm = math.sqrt(sum(value * value for value in vec)) or 1.0
    return [value / norm for value in vec]


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    return sum(a * b for a, b in zip(vec_a, vec_b))


def keyword_score(query: str, content: str) -> float:
    query_tokens = tokenize(query)
    doc_tokens = tokenize(content)
    if not query_tokens or not doc_tokens:
        return 0.0
    counter = Counter(doc_tokens)
    matched = sum(counter[token] for token in query_tokens)
    return matched / max(len(doc_tokens), 1)
