from __future__ import annotations

import math
import re
from collections import Counter
from hashlib import md5


def normalize_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_block_text(text: str) -> str:
    compact = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = []
    for block in re.split(r"\n\s*\n", compact):
        normalized = normalize_text(block)
        if normalized:
            paragraphs.append(normalized)
    return "\n\n".join(paragraphs)


def _semantic_units(text: str) -> list[str]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    units: list[str] = []
    current: list[str] = []

    def flush() -> None:
        if not current:
            return
        unit = normalize_block_text("\n".join(current))
        if unit:
            units.append(unit)
        current.clear()

    for raw_line in normalized.split("\n"):
        line = raw_line.strip()
        if not line:
            flush()
            continue
        if line.startswith("#"):
            flush()
            current.append(line)
            continue
        if re.match(r"^[-*]\s+", line) or re.match(r"^\d+[.)]\s+", line):
            flush()
            current.append(line)
            continue
        current.append(line)
    flush()
    return units


def _split_long_unit(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    clean = normalize_block_text(text)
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


def chunk_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    clean = normalize_block_text(text)
    if not clean:
        return []
    units = _semantic_units(text)
    if not units:
        units = [clean]
    if len(units) == 1 and len(clean) <= chunk_size:
        return [clean]

    chunks: list[str] = []
    soft_limit = chunk_size if len(units) <= 1 else max(120, min(chunk_size, int(chunk_size * 0.55)))
    current = ""
    current_unit_count = 0
    for unit in units:
        for part in _split_long_unit(unit, chunk_size, chunk_overlap):
            if not current:
                current = part
                current_unit_count = 1
                continue
            candidate = f"{current}\n\n{part}"
            if len(candidate) <= soft_limit and current_unit_count < 2:
                current = candidate
                current_unit_count += 1
                continue
            chunks.append(current)
            current = part
            current_unit_count = 1
    if current:
        chunks.append(current)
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


def normalize_vector(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vec)) or 1.0
    return [value / norm for value in vec]


def deterministic_embedding(text: str, dims: int = 64, normalize: bool = True) -> list[float]:
    tokens = tokenize(text)
    if not tokens:
        return [0.0] * dims
    vec = [0.0] * dims
    for token in tokens:
        digest = md5(token.encode("utf-8")).digest()
        for index in range(dims):
            vec[index] += digest[index % len(digest)] / 255.0
    return normalize_vector(vec) if normalize else vec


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
