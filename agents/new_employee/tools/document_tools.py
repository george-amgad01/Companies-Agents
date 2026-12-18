# -*- coding: utf-8 -*-
"""Document tools: search (RAG) and read one document."""
from rag.retriever import get_retriever
from tools.registry import Tool, register


def search_documents(query: str, k: int = 3):
    r = get_retriever()
    return [{"doc_id": h.chunk.doc_id, "title": h.chunk.title, "section": h.chunk.section, "updated": h.chunk.updated,
             "score": round(h.score, 2), "confidence": round(h.confidence, 2), "source": h.chunk.source,
             "sentences": r.best_sentences(query, h.chunk)} for h in r.search(query, k)]


def read_document(doc_id: str):
    cs = get_retriever().get_document(doc_id)
    return [{"section": c.section, "text": c.text} for c in cs]


register(Tool("search_documents", "Semantic-lexical search over the company documents; returns chunks with their source and confidence.",
              {"type": "object", "properties": {"query": {"type": "string"}, "k": {"type": "integer"}}, "required": ["query"]}, search_documents))
register(Tool("read_document", "Reads a whole document by its number, for example DOC-007.",
              {"type": "object", "properties": {"doc_id": {"type": "string"}}, "required": ["doc_id"]}, read_document))
