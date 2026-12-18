# -*- coding: utf-8 -*-
"""Read the documents and split them into chunks by heading, then build a BM25 index."""
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from rag.arabic_nlp import tokenize


@dataclass
class Chunk:
    doc_id: str
    title: str
    section: str
    text: str
    updated: str
    owner: str
    dept: str
    filename: str
    tokens: list = field(default_factory=list, repr=False)

    @property
    def source(self) -> str:
        return f"{self.doc_id}: {self.title} / {self.section}"


def parse_document(path: Path, max_chars: int = 700):
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    title = lines[0].lstrip("# ").strip() if lines else path.stem
    meta, body_start = {}, 1
    for i, ln in enumerate(lines[1:], 1):
        if ln.startswith("## "):
            body_start = i
            break
        m = re.match(r"^([^:]{2,20}):\s*(.+)$", ln)
        if m:
            meta[m.group(1).strip()] = m.group(2).strip()
    sections, cur_h, cur = [], "Introduction", []
    for ln in lines[body_start:]:
        if ln.startswith("## "):
            if cur:
                sections.append((cur_h, "\n".join(cur).strip()))
            cur_h, cur = ln[3:].strip(), []
        else:
            cur.append(ln)
    if cur:
        sections.append((cur_h, "\n".join(cur).strip()))
    chunks = []
    for h, txt in sections:
        if not txt:
            continue
        paras, buf = [p for p in txt.split("\n\n") if p.strip()], ""
        pieces = []
        for p in paras:
            if buf and len(buf) + len(p) > max_chars:
                pieces.append(buf)
                buf = p
            else:
                buf = (buf + "\n\n" + p) if buf else p
        if buf:
            pieces.append(buf)
        for piece in pieces:
            chunks.append(Chunk(meta.get("Document number", path.stem), title, h, piece,
                                meta.get("Last updated", ""), meta.get("Owner", ""),
                                meta.get("Department", ""), path.name))
    return chunks


class BM25Index:
    def __init__(self, chunks, k1=1.5, b=0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        for c in chunks:
            # The title and section are added twice to raise their weight
            c.tokens = tokenize(f"{c.title} {c.section} {c.title} {c.section} {c.text}")
        self.tf = [Counter(c.tokens) for c in chunks]
        self.avgdl = sum(len(c.tokens) for c in chunks) / max(len(chunks), 1)
        df = Counter()
        for tf in self.tf:
            df.update(tf.keys())
        n = len(chunks)
        self.n = n
        self.df = df
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def idf_of(self, term):
        return self.idf.get(term, math.log(1 + (self.n + 0.5) / 0.5))

    def score(self, q_tokens, i):
        tf, dl, s = self.tf[i], len(self.chunks[i].tokens), 0.0
        for t in q_tokens:
            f = tf.get(t, 0)
            if f:
                s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return s
