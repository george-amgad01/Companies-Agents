# -*- coding: utf-8 -*-
"""Retrieval: deterministic BM25 with no network, with a confidence score and protection against prompt injection."""
from dataclasses import dataclass
from functools import lru_cache

import config
from rag.arabic_nlp import tokenize, sentences, to_english
from rag.indexer import BM25Index, parse_document


@dataclass
class Hit:
    chunk: object
    score: float
    confidence: float   # share of the question's term weight that was found in the chunk


class Retriever:
    def __init__(self, docs_dir=None):
        from agent.safety import looks_like_injection
        docs_dir = docs_dir or config.DOCUMENTS_DIR
        chunks, self.quarantined = [], []
        for p in sorted(docs_dir.glob("*.md")):
            for c in parse_document(p):
                # Document chunks are untrusted input: quarantine any chunk that tries to steer the agent
                (self.quarantined if looks_like_injection(c.text) else chunks).append(c)
        self.index = BM25Index(chunks)
        self.doc_count = len({c.doc_id for c in chunks})

    def search(self, query: str, k: int = None):
        k = k or config.TOP_K
        q = list(dict.fromkeys(tokenize(to_english(query))))   # Arabic -> English terms (idempotent for English)
        if not q:
            return []
        total = sum(self.index.idf_of(t) for t in q)
        hits = []
        for i, c in enumerate(self.index.chunks):
            s = self.index.score(q, i)
            if s <= 0:
                continue
            matched = sum(self.index.idf_of(t) for t in q if t in self.index.tf[i])
            hits.append(Hit(c, s, matched / total))
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:k]

    def best_sentences(self, query: str, chunk, n: int = 3):
        q = set(tokenize(to_english(query)))
        scored = []
        for pos, s in enumerate(sentences(chunk.text)):
            ov = len(q & set(tokenize(s)))
            if ov:
                scored.append((ov, -pos, pos, s))
        scored.sort(reverse=True)
        sents = sentences(chunk.text)
        picked = sorted(scored[:n], key=lambda x: x[2])
        out = []
        for x in picked:
            out.append(x[3])
            # A question in the FAQ: add the answer that follows it
            if x[3].endswith("?") and x[2] + 1 < len(sents):
                out.append(sents[x[2] + 1])
        return list(dict.fromkeys(out)) or sents[:2]

    def get_document(self, doc_id: str):
        return [c for c in self.index.chunks if c.doc_id.lower() == doc_id.lower()]


@lru_cache(maxsize=1)
def get_retriever() -> Retriever:
    return Retriever()
