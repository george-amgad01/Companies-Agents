# -*- coding: utf-8 -*-
"""Onboarding Buddy: a single hybrid agent: rule-based planner + state/memory + tools + RAG + human handoff.
The agent cycle: Perceive -> Plan -> Act (ReAct) -> Verify/Reflect -> Respond -> Remember."""
import datetime
from dataclasses import dataclass, field

import config
import tools  # noqa: F401  registers the tools
from agent import handoff as _handoff  # noqa: F401  registers the handoff tools
from agent import llm
from agent.memory import EpisodicMemory, PROCEDURES
from agent.planner import classify, make_plan, POLICY_QUERY
from agent.policy import detect_handoffs
from agent.safety import sanitize_input, redact
from rag.arabic_nlp import has_arabic, analyse_query
from tools.registry import call_tool


@dataclass
class AgentResult:
    question: str
    answer: str
    intents: set
    trace: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    confidence: float = 0.0
    handoffs: list = field(default_factory=list)
    flags: list = field(default_factory=list)
    grounded: bool = True
    english_query: str = ""        # the query the bilingual layer produced (equal to the question for English)
    query_source: str = "english"  # english | glossary | model: who built the English query
    mapping: list = field(default_factory=list)   # the glossary pairs that were used
    unmapped: list = field(default_factory=list)  # Arabic words the glossary did not know
    general_answer: bool = False   # the answer came from the model's general knowledge, not from the documents
    answer_language: str = "en"    # the answer follows the language of the question: en, or ar when it was translated


class OnboardingBuddy:
    def __init__(self, memory: EpisodicMemory = None):
        self.memory = memory or EpisodicMemory()

    # ---------- the main cycle ----------
    def ask(self, question: str) -> AgentResult:
        text, flags = sanitize_input(question)                                  # Perceive
        res = AgentResult(text, "", set(), flags=flags)
        if len(text.split()) <= 2 and self.memory.last_question() and "prompt_injection" not in flags:
            text = self.memory.last_question() + " " + text                     # follow-up to an earlier question (memory use)
            res.trace.append(("Thought", "A short question, I merge it with my previous question to keep the context"))
        res.question = text
        # ---- the bilingual layer: an Arabic question becomes an English query before anything else looks at it
        english, glossary = text, ""
        if has_arabic(text):
            info = analyse_query(text)
            glossary = info["english"]
            english = glossary
            res.mapping, res.unmapped = info["mapped"], info["unmapped"]
            res.query_source = "glossary"
            res.trace.append(("Thought", "The question is in Arabic; the glossary mapped it to English: " + (glossary or "(no known term)")))
            if info["unmapped"]:
                res.trace.append(("Thought", "Words outside the glossary, dropped from the search: " + ", ".join(info["unmapped"])))
            # With a model configured the model writes the English query, so an Arabic word the glossary does not know
            # still reaches the documents. The glossary query stays as the fallback when there is no model, or the call fails.
            # Disabled when BUDDY_LLM_QUERY=0 to save latency (glossary is usually enough).
            if config.LLM_QUERY and llm.available() and "prompt_injection" not in flags:
                better = llm.search_query(text)
                if better:
                    english, res.query_source = better, "model"
                    res.trace.append(("Action", f"llm.search_query ({llm.provider_label()}: {llm.model()}) -> {english}"))
                else:
                    res.trace.append(("Reflection", f"The model did not build the English query ({llm.last_error}), I keep the glossary query"))
        res.english_query = english
        # The intent and the policy read the model's query and the glossary terms together: the glossary keeps the
        # wording ("give me" / "how do I") that the action policy decides from, so it cannot be paraphrased away.
        policy_text = glossary + " " + english if glossary and glossary != english else english
        res.intents = classify(policy_text)
        needs = detect_handoffs(policy_text, res.intents, flags)
        res.trace.append(("Thought", f"Intents: {sorted(res.intents) or ['general']} | handoffs needed: {[n.category for n in needs] or 'none'}"))

        if "prompt_injection" in flags:
            return self._finish(res, text, english, "I can't carry out this request. The question asks me to bypass my instructions or to reveal confidential data, and that is outside my authority. I have referred the alert to Information Security.", needs, {})

        obs = {}
        for thought, tool, args in make_plan(english, res.intents):             # Plan + Act
            res.trace.append(("Thought", thought))
            res.trace.append(("Action", f"{tool}({_short(args)})"))
            try:
                obs[tool] = call_tool(tool, args)
            except Exception as e:  # errors accumulate across the steps, so we log them and carry on
                obs[tool] = []
                res.trace.append(("Observation", f"Failed: {e}"))
                continue
            res.trace.append(("Observation", _summ(obs[tool])))

        if "projects" in res.intents and not obs.get("get_project"):  # no match by name: show the team projects
            res.trace.append(("Action", "list_projects()  (no project with that name)"))
            obs["list_projects"] = call_tool("list_projects", {})
        for n in needs:  # the handoff needs support from the policy itself: we fetch it with a fixed question
            if n.category in POLICY_QUERY:
                res.trace.append(("Action", f"search_documents(policy:{n.category})"))
                extra = call_tool("search_documents", {"query": POLICY_QUERY[n.category], "k": 1})
                obs["search_documents"] = extra + obs.get("search_documents", [])
        hits = [h for h in obs.get("search_documents", []) if h["confidence"] >= config.MIN_CONFIDENCE]   # Verify
        structured = any(obs.get(t) for t in ("find_contact", "check_access", "get_handover_tasks", "build_onboarding_checklist", "list_projects", "get_project"))
        res.confidence = max([h["confidence"] for h in hits], default=0.0)
        res.grounded = bool(hits) or structured
        res.trace.append(("Reflection", f"Verification: document confidence={res.confidence:.2f}, structured tools={'yes' if structured else 'no'}, "
                                          f"{'the answer is supported by a source' if res.grounded else 'there is not enough source in the company documents'}"))
        general = ""
        if not res.grounded:
            # No document above the threshold and no structured result. With a key configured, the model may answer
            # as general knowledge; without one, nothing changes and the agent abstains and hands over.
            general = self._general_answer(res, text, english)
            if not general:
                from agent.policy import HandoffNeed
                needs.append(HandoffNeed("knowledge_gap", "Question the company documents do not cover"))
        answer = self._compose(res, english, obs, hits, general)
        return self._finish(res, text, english, answer, needs, obs)

    # ---------- composing the answer ----------
    def _general_answer(self, res, text, english):
        """The fallback for a question the documents do not cover: a general answer from the configured model,
        clearly labelled, or "" when there is no key or the call fails (then the offline abstention is used)."""
        if not (config.LLM_FALLBACK and llm.available()):
            return ""
        reply, err = llm.general(text, english)
        if not reply:
            res.trace.append(("Reflection", f"The model fallback did not answer ({err}), I use the offline answer"))
            return ""
        res.trace.append(("Action", f"llm.general ({llm.provider_label()}: {llm.model()}) - general knowledge, not a company fact"))
        res.flags.append("llm_general_answer")
        res.general_answer = True
        return ("I could not find this in the company documents, so this is a general answer from the language model "
                f"({llm.provider_label()}, model {llm.model()}). It is general knowledge, not a company fact, so check "
                f"anything company-specific with a person:\n\n{reply}")

    def _compose(self, res, text, obs, hits, general=""):
        parts, ev = [], []
        if not res.grounded:
            if general:
                return general
            return "I don't have enough information in the company documents to answer this question, and I won't guess. I have referred it to your direct manager to answer."
        if obs.get("find_contact"):
            for c in obs["find_contact"]:
                parts.append(f"• Contact: {c['name']} ({c['role']}) - {c['email']} - extension {c['ext']}. {c['reason']}. [company data]")
        for r in obs.get("check_access") or []:
            line = f"• {r['system']}: {r['label']}. System owner: {r['owner']}. [company data]"
            if r["level"] in ("manager", "manager_security"):
                line += "\n  Steps: " + " ".join(PROCEDURES["request_access"])
            if r["level"] == "forbidden":
                line += "\n  You cannot submit this request for your role. If you have a real business need, raise it with your manager."
            parts.append(line)
        if obs.get("get_handover_tasks"):
            parts.append("Pending tasks from the previous employee:")
            for t in obs["get_handover_tasks"]:
                parts.append(f"• {t['id']} - {t['title']} (due: {t['due']}, status: {t['status']}) - ask: {t['contact']}. {t['notes']}" + (" ⚠ Uncertain" if t["uncertain"] else ""))
            parts.append("Note: your predecessor's files may be out of date, check the dates before relying on them. [company data]")
        if obs.get("build_onboarding_checklist"):
            parts.append("Onboarding checklist:")
            for c in obs["build_onboarding_checklist"]:
                parts.append(f"• Day {c['day']}: {c['title']} (owner: {c['owner']})" + (" - needs a human decision" if c["requires_human"] else ""))
        for p in (obs.get("get_project") or []) + (obs.get("list_projects") or []):
            if True:
                nm = p["next_milestone"]
                parts.append(f"• {p['name']} ({p['status']}) - lead: {p['lead']} - next milestone: {nm.get('title','-')} {nm.get('due','')}")
        limit = 1 if parts else 2
        for h in hits[:limit]:
            for s in h["sentences"]:
                parts.append(f"• {s} [{h['doc_id']}: {h['title']}]")
            res.sources.append(h["source"])
            ev.append(" ".join(h["sentences"]))
            if _stale(h["updated"]):
                parts.append(f"  ⚠ Document {h['doc_id']} was last updated {h['updated']}, it is worth confirming it is still current.")
        out = "\n".join(parts)
        # Rephrasing is off by default (BUDDY_LLM_REPHRASE=0) because it adds a full LLM
        # round-trip on every grounded answer. Enable it only when you want polished wording.
        if config.LLM_REPHRASE and llm.available():
            better = llm.rephrase(text, out)
            if better:
                res.trace.append(("Action", "llm.rephrase (grounding checked)"))
                return better
            res.trace.append(("Reflection", "The LLM text was rejected or failed, I use the extractive wording"))
        return out

    # ---------- handoffs and memory ----------
    def _finish(self, res, text, english, answer, needs, obs):
        notes = []
        sys_hit = (obs.get("check_access") or [None])[0]
        for n in needs:
            draft = ""
            if n.category == "permission" and sys_hit and sys_hit["level"] != "forbidden":
                draft = call_tool("draft_access_request", {"system_id": sys_hit["system_id"], "justification": f"Employee request: {english[:120]}. [The employee completes the specific justification]"})
            elif n.category == "formal_communication":
                draft = call_tool("draft_formal_message", {"recipient": "[to be set by the employee]", "purpose": english[:150]})
            summary = n.reason + (f" | System: {sys_hit['system']} ({sys_hit['label']})" if sys_hit and n.category == "permission" else "")
            h = call_tool("create_handoff", {"category": n.category, "summary": summary, "draft": draft})
            res.handoffs.append(h)
            who = ", ".join(f"{r['name']} ({r['role']})" for r in h["recipients"])
            notes.append(f"⇢ Human handoff [{h['id']}] ({_handoff.LABEL[n.category]}): {n.reason}. Recipient: {who}. I did not execute anything myself." + (f"\n{draft}" if draft else ""))
            res.trace.append(("Action", f"create_handoff({n.category}) -> {h['id']}"))
        res.answer = answer + ("\n\n" + "\n".join(notes) if notes else "")
        self.memory.add(redact(text), res.intents, answer.split("\n")[0], res.sources, [h["id"] for h in res.handoffs])
        self._answer_language(res, text)
        return res

    def _answer_language(self, res, text):
        """The answer follows the language of the question: an Arabic question gets an Arabic answer.
        The documents are English, so this needs the model. Offline, or when the call fails, the English answer stays."""
        if not has_arabic(text) or not res.answer.strip():
            return
        if not llm.available():
            res.trace.append(("Reflection", "The question is in Arabic and there is no model, so the answer stays in English"))
            return
        arabic = llm.to_arabic(res.answer)
        if not arabic:
            res.trace.append(("Reflection", f"The answer stays in English: the model did not translate it ({llm.last_error})"))
            return
        res.answer, res.answer_language = arabic, "ar"
        res.flags.append("answer_arabic")
        res.trace.append(("Action", f"llm.to_arabic ({llm.provider_label()}: {llm.model()}) - the answer follows the question language"))


def _short(a):
    return ", ".join(f"{k}={str(v)[:40]!r}" for k, v in a.items())


def _summ(o):
    return f"{len(o)} results" if isinstance(o, list) else str(o)[:80]


def _stale(updated: str) -> bool:
    try:
        age = (datetime.date.today() - datetime.date.fromisoformat(updated)).days
        return age > config.STALE_DOC_DAYS
    except ValueError:
        return False
