# -*- coding: utf-8 -*-
"""Memory: Episodic (conversation episodes with summaries), Semantic (RAG + company_data), Procedural (fixed procedures)."""
import json
import time
from collections import Counter

import config

# Procedural memory: fixed steps the agent follows
PROCEDURES = {
    "request_access": ["1) Open the IT Portal", "2) Choose the system and write a specific business justification", "3) Your manager approves (and Information Security for sensitive systems)", "4) IT executes the access"],
    "handoff": ["Identify the category", "Prepare a draft without sending it", "Record the handoff", "Tell the employee who will take it on"],
}


class EpisodicMemory:
    def __init__(self, path=None, summarize_every=None):
        self.path = path or config.MEMORY_PATH
        self.every = summarize_every or config.SUMMARIZE_EVERY
        self.state = {"summary": "", "episodes": [], "total": 0, "topics": {}, "handoffs": 0}
        if self.path.exists():
            try:
                self.state = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass

    @property
    def episodes(self):
        return self.state["episodes"]

    def last_question(self):
        return self.episodes[-1]["question"] if self.episodes else None

    def add(self, question, intents, answer_head, sources, handoffs):
        self.episodes.append({"ts": time.strftime("%Y-%m-%d %H:%M"), "question": question, "intents": sorted(intents),
                              "answer": answer_head[:160], "sources": sources[:3], "handoffs": handoffs})
        self.state["total"] += 1
        self.state["handoffs"] += len(handoffs)
        topics = Counter(self.state["topics"])
        topics.update(intents)
        self.state["topics"] = dict(topics)
        while len(self.episodes) > self.every:
            self._compress(self.episodes.pop(0))
        self.save()

    def _compress(self, ep):
        # Compress an old episode into the summary (Summarization) so the context does not keep growing
        line = f"- {ep['question'][:60]} ({', '.join(ep['intents'])})" + (" [handed to a human]" if ep["handoffs"] else "")
        lines = (self.state["summary"].split("\n") if self.state["summary"] else []) + [line]
        self.state["summary"] = "\n".join(lines[-12:])

    def context(self):
        return {"summary": self.state["summary"], "recent": self.state["episodes"][-3:], "total": self.state["total"]}

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.state, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass
