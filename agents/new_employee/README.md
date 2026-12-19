# Onboarding Buddy: the new-employee onboarding agent

A project for the Agent Based course. An intelligent agent that helps a new employee understand their role and not get lost after the previous person left. It answers from the company documents (RAG), builds the onboarding checklist, points to the right person, and hands to a human everything that concerns access or formal correspondence.

> All the data is fictional test data (the company "Afaq Digital Solutions"). The project runs **offline and without an API key** by default; the optional model path (Groq, OpenAI, Gemini or a local model) is described at the end of this file.

## Contents
```
Onboarding_Agent_EN/
  config.py            settings and paths
  main.py              CLI (interactive / --demo / -q)
  evaluate.py          the evaluation script
  requirements.txt     no required dependencies
  data/company_data.json   structured data (employees, roles, systems, projects, tasks)
  data/documents/      76 multi-paragraph English documents
  tools/               the tools: data_loader (the only read point) + employee/task/project/document
  rag/                 text normalisation + BM25 + retrieval + the Arabic-to-English query layer
  agent/               the agent, the planner, the policy, safety, memory, handoff, optional LLM (OpenAI-compatible: OpenAI, Groq, Ollama)
  tests/               unittest tests (54 tests, including the model path against a local mock server)
  docs/design_en.md    the design document (the ten decisions + the bilingual layer)
```

## Installation (Windows + VS Code)
1. Install Python 3.10 or newer, and tick the Add to PATH option.
2. Open the `Onboarding_Agent_EN` folder in VS Code, then Terminal, then New Terminal.
3. (Optional) a virtual environment:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   ```
4. There is no need for `pip install` because the project uses the Python standard library only.

The code sets UTF-8 encoding on the output automatically, so the English text prints normally in Windows Terminal, PowerShell or the VS Code terminal. To type an Arabic question in the Windows console, run `chcp 65001` first so the console uses UTF-8 (the VS Code terminal already does).

## Running
```
python main.py --demo            # an automatic demo with several questions
python main.py --demo --trace    # with the ReAct steps (Thought / Action / Observation)
python main.py --demo-ar         # the same demo with Arabic questions; with a model the answer comes back in Arabic
python main.py                   # interactive mode, type exit to quit
python main.py -q "How many days of annual leave am I entitled to?"
python main.py -q "كام يوم إجازة سنوية عندي؟" --normalize
```
Handoffs are written to `runtime/handoffs.jsonl`, the tool log to `runtime/actions.jsonl`, and the memory to `runtime/memory.json`. Delete the `runtime` folder to reset the memory.

## Reproducing the evaluation
```
python evaluate.py
python -m unittest discover -s tests -v
```
`evaluate.py` uses a temporary `runtime` folder, so the result is deterministic every time. It also switches the model off (`BUDDY_LLM` is cleared), so the numbers do not depend on what your terminal has configured: offline, an Arabic question gets the English answer extracted from the English documents. It runs two sets of 14 questions: the English set, and the same questions in Arabic (which go through the bilingual layer). It prints whether each question passed, then for each set the accuracy, the number of handoffs, and the handoff precision and recall, then the same metrics over both sets. It exits with an error if either set fails. **Warning:** the evaluation questions were written alongside the documents, so the result is not a measure of generalisation.

## How it works (in short)
Perceive (clean the input and detect injection), then Plan (rules that choose the tools), then Act (tools with JSON Schema), then Verify/Reflect (retrieval confidence, otherwise "I don't know" and a handoff), then Respond, then Remember (episodic memory with summaries).
- **Control:** a Workflow fixed in code; the language model does not choose the steps.
- **Human handoff:** access request, formal communication, security, knowledge gap. The agent prepares a draft only and executes nothing.

## Arabic questions, answers in the same language (the bilingual layer)
You can type the question in Arabic. `rag/arabic_nlp.py` normalises the Arabic question and rewrites it into the English terms the documents use, before the search and before the planner and the policy decide what kind of question it is:
- it removes the diacritics and the tatweel, unifies the alef / yeh / teh-marbuta forms, drops the article and the conjunction, and removes the Arabic stopwords;
- it maps the domain vocabulary through a glossary of about 220 terms (salary and payslip, annual leave, working hours, access, data warehouse, Power BI, GitLab, VPN, MFA, IT portal, previous employee, pending tasks, ticket, laptop, contract, formal email, customer, delivery, meeting, report, discounts table, production database, ...);
- it maps the Arabic question words (who, what, when, how, where, why, how many, how long), so "how do I request access" stays a question and "give me access" stays a request that needs a human approval;
- an English question is returned untouched, so nothing changes for English.

**With a model configured, two more steps run:**
- **the English query comes from the model** (`llm.search_query`), so an Arabic word the glossary does not know still reaches the documents. The glossary query stays as the fallback when there is no model or the call fails, and the policy reads the glossary wording as well, so "give me access" cannot be paraphrased into a harmless question;
- **the answer is translated into Arabic** (`llm.to_arabic`), so the answer follows the language of the question. A translation that changes any number is rejected, and the English answer is shown instead.

Offline, without a key, the answer is the English text extracted from the English documents, and the glossary alone decides what is searched.

Everything is visible: the words the glossary used, the English query that was searched and who built it, the Arabic words it did not know, and the answer language.
```
python main.py -q "إزاي أطلب صلاحية على مستودع البيانات؟" --normalize
python main.py -q "أعطيني صلاحية كتابة على قاعدة بيانات الإنتاج دلوقتي" --trace
```

**Limits:** the glossary is not a translation model. A paraphrase built from words outside the glossary loses those words (they are dropped from the query and printed), so offline the answer can miss, and then the agent says it could not find it in the company documents and hands it to a human. With a model that gap is closed, but the model can also mis-translate, which is why the glossary query is still read by the policy and why the answer translation is checked for numbers.

## Optional LLM (Groq, OpenAI, Gemini, or any OpenAI-compatible endpoint)
Without any setup the agent works offline and the retrieval decides. A model is optional and is used in four places:
1. **The English query for an Arabic question.** The model turns the Arabic question into a short English search query, so an Arabic word outside the glossary still reaches the documents. If the call fails, the glossary query is used.
2. **Rephrasing a grounded answer.** The wording is cancelled if a number appears in it that is not in the evidence.
3. **A general answer when the documents have nothing.** If no document reaches the confidence threshold and no structured tool returns data, the question goes to the model and the reply comes back clearly labelled: *"I could not find this in the company documents, so this is a general answer from the language model (...). It is general knowledge, not a company fact..."* It never passes as a company fact, and it creates no handoff.
4. **The answer in Arabic when the question was asked in Arabic.** The finished answer is translated, so the answer follows the language of the question. A translation that changes a number is rejected and the English answer is kept.

Without a key nothing changes: the answer is the English text extracted from the documents, and a question the documents do not cover gets "I don't have enough information" and a handoff to a human.

**Groq (free, no card).** Get a key at console.groq.com/keys, then in the Windows terminal (cmd):
```
set BUDDY_LLM=groq
set GROQ_API_KEY=gsk_...
python main.py -q "What is the capital of France?"
```
PowerShell uses `$env:BUDDY_LLM="groq"` and `$env:GROQ_API_KEY="gsk_..."` instead of `set`. The default Groq model is `openai/gpt-oss-120b` (the model Groq now recommends; `llama-3.3-70b-versatile` was shut down on 16 August 2026). Change it with `set GROQ_MODEL=openai/gpt-oss-20b`.

**OpenAI:** `set BUDDY_LLM=openai` and `set OPENAI_API_KEY=sk-...` (default model `gpt-4o-mini`, change with `OPENAI_MODEL`).

**Gemini:** `set BUDDY_LLM=gemini` and `set GEMINI_API_KEY=...` (default model `gemini-3.8-flash`, change with `GEMINI_MODEL`).

**Anything else that speaks the OpenAI `/chat/completions` API** (Ollama, LM Studio, OpenRouter, a local server): give it a name and a base URL. For Ollama on the same machine:
```
set BUDDY_LLM=ollama
set OPENAI_BASE_URL=http://localhost:11434/v1
set OPENAI_API_KEY=ollama
```
`OPENAI_BASE_URL` overrides the base URL for every provider, so it also works for a proxy or a test server.

**Other switches:** `set BUDDY_LLM_FALLBACK=0` turns the general answer off and keeps only the rephrasing. When a key is set, the question text is sent to that provider; with no key nothing leaves the machine.

The Groq path is tested against a local mock of the same API (`tests/test_llm.py`), so the URL, the `Authorization` header, the model id and the message shape are checked without a real key and without a network call. The same mock proves the bilingual path: an Arabic question the glossary cannot map gets the English query `how long is the probation period` from the model and finds DOC-001, a failed query call falls back to the glossary, and a translation that changes a number is rejected.

## Known limits
- Lexical retrieval (BM25), not semantic, and it is sensitive to a change of wording.
- The Arabic layer is a glossary (about 220 terms and 32 question words), so offline an Arabic paraphrase outside it can still miss, and the words it does not know are dropped from the query. With a model configured the query comes from the model instead, but the model itself can mis-translate; that is why the glossary query is still read by the policy.
- The answer is Arabic only when a model is configured. Offline it stays English, because the documents are English.
- There is no actual message broker between multiple agents, and the handoff is only recorded in FIPA-ACL form. The rest of the agents are described in the design document.
- No learning, and no interface other than the CLI.
- The optional general answer is the model's own knowledge: it is labelled as such, it is not a company fact, it can be wrong, and it needs a key and a network.
