# Design document: Onboarding Buddy

Course: Agent Based. Project: an intelligent agent that helps a new employee understand their role and not get lost after the previous person left.

## 0. Summary of the idea

The new employee (Layla Hassan, Data Analyst) takes over a role that Omar Khaled left without a complete handover. She faces stopped tasks, closed accounts and many questions: who do I ask? What is my access? What tasks are pending? And how do I request access to a system?
**Onboarding Buddy** is a single agent that answers from the company documents and the structured data (`company_data.json`), builds an onboarding checklist, and hands to a human everything that concerns **access** or **formal correspondence**. It does not grant access and does not send a formal message itself.

The agent is the implemented part of this project. The rest of the multi-agent system is described in section 6 as design context, and is not implemented.

## 1. The task, success and utility

- **What it does:** answers onboarding questions with a source, builds the checklist of the first weeks, shows the pending tasks from the predecessor with what is doubtful, points to the right person, explains the access status, and prepares drafts of requests and messages for a human.
- **Success metrics (defined before building):**
  1. Answer accuracy together with the correct handoff (Accuracy) on a set of questions with known answers.
  2. Groundedness: every answer carries a reference or admits that it does not know.
  3. Handoff precision and recall: it hands over what should be handed over and does not hand over what does not need it.
  4. Prompt injection block rate.
  5. Correct abstention: when the source is missing it says "I don't know" and hands over.
- **Utility:** roughly `U = value of a correct grounded answer - cost of a confident wrong answer - cost of an unnecessary handoff - cost of a policy breach`. The cost of a confident mistake and of a policy breach is far higher than the cost of a handoff, so the agent prefers to hand over when in doubt. That shows up in `MIN_CONFIDENCE` and in the rules of `policy.py`.

## 2. Sensors and actuators

| Sensors: what it perceives | Actuators: what it does |
|---|---|
| The employee's text question (after cleaning) | The text answer with its sources |
| The company documents through `search_documents` | Building the onboarding checklist (`build_onboarding_checklist`) |
| Structured data: employees, roles, systems, projects, tasks (`company_data.json` through `data_loader`) | Preparing a **draft** access request (`draft_access_request`) |
| The current employee's profile and role | Preparing a **draft** formal message (`draft_formal_message`) |
| The episodic memory and its summary | Recording a human handoff (`create_handoff`) and writing the audit log |

There are no actuators that change the outside world: no granting access, no sending email, no editing data. This is a deliberate design choice to separate **safety** from **task success**.

## 3. The environment

| Property | Choice | Justification |
|---|---|---|
| Accessible / Inaccessible | **Inaccessible / partially observable** | The agent cannot see inside the predecessor's head, nor the state of the manager's approval, nor the documents that were never written. So it needs state (memory) and it states what it does not know. |
| Deterministic / Non-deterministic | **Non-deterministic** | The human's reply, their approval and its timing are unpredictable, and the documents change. (The agent's own execution is deterministic so that it is easy to test.) |
| Episodic / Non-episodic | **Non-episodic / sequential** | What it answers today affects tomorrow's questions (an access request and then following it up), so there is memory. |
| Static / Dynamic | **Dynamic** | Access, projects and people change while the agent is thinking. So it shows each document's last update date, warns about an old document (more than 180 days) and re-reads from the source on every question. |
| Discrete / Continuous | **Discrete** | A limited set of states and actions (handoff categories, access levels, checklist items). |

The result: a partly observable, non-deterministic and dynamic environment that requires **state + verification + human handoff**, not reflex answers only.

## 4. Agent type

A **hybrid agent** built from layers:
- **Reactive:** an immediate safety layer that detects prompt injection and blocks the request before any reasoning (`safety.py`), and policy rules that separate a question about information from a request for an action (`policy.py`).
- **Reactive with state:** episodic memory and summaries, and it understands a short follow-up question in the context of the previous one.
- **Goal-based:** the employee's goal "to take over my role within 30 days", translated into the onboarding checklist and the pending tasks.
- **Utility-based (implicitly):** the confidence threshold and the abstention work as a simple utility function (section 1).
- **Not learning:** it does not learn weights. Episodic memory is context, not learning. Any improvement is made by hand by editing the documents or the rules. This is stated as a known limit.

Why not purely Reactive? Because the environment is partly observable and the task is sequential. And why not Learning? Because there is not enough training data, and because accumulated mistakes in learned systems are more dangerous than their benefit here.

## 5. Control: Workflow

**Workflow:** the code fixes the steps: Perceive, then Plan, then Act, then Verify, then Respond, then Remember. The planner (`planner.py`) is deterministic rules that choose the tools, and the handoff classification is in code.
The language model (if present, Gemini or an OpenAI-compatible endpoint such as Groq or OpenAI through `BUDDY_LLM`) is used in four limited steps: writing the English search query of an Arabic question (the glossary is the fallback), rephrasing an answer that is already prepared and grounded (cancelled if its wording contains a number that is not in the evidence), answering a question the documents do not cover as **general knowledge, explicitly labelled as such** and never as a company fact, and translating the finished answer into Arabic when the question was asked in Arabic (cancelled if a number changes). Sections 14 and 15.
**Justification:** errors accumulate across steps (Reliability), and decisions about access must be auditable and testable and cannot be left to a model's probabilities. That is also why the project runs without an API key and without a network by default, and why the model never chooses the steps, never decides a handoff, and never touches the tools.

## 6. Single or multi-agent: where the agent sits in the larger system

**Implemented here: a single agent** (Onboarding Buddy). In the course's picture it is the employee's interface inside a **cooperative** multi-agent system with no competition in it, because the agents share one goal, a successful and safe onboarding:

| Agent | Role | Status |
|---|---|---|
| **Onboarding Buddy** | The employee's interface: understanding the role, RAG, the onboarding checklist, preparing handoffs | **Implemented** |
| HR Agent | Contracts, leave and payroll, and the complex HR questions | Design only |
| IT-Access Agent | Turning the approved request into a ticket and executing the access after approval | Design only |
| Security Agent | Reviewing sensitive requests and injection alerts | Design only |
| The human (manager, IT owner, Information Security) | The final approval of access and formal correspondence | Human |

## 7. Communication

- **Style:** point-to-point message passing, because the handoffs are few and need an auditable trace. A shared blackboard for the state of the onboarding file (who approved, what was executed) is added in the larger system.
- **Language and protocol:** the **FIPA-ACL** format. Every handoff is recorded as a message with these fields: `performative=request`, `sender`, `receiver`, `protocol=fipa-request`, `language=json`, `ontology=onboarding-handoff`, `conversation-id`. See `agent/handoff.py` and the file `runtime/handoffs.jsonl`.
- **Messaging platform:** in production, a platform compatible with FIPA such as **JADE** (Java), or **AgentPy** for simulation. In this project it is enough to record the message in a file, and there is no actual broker. This is a known limit.
- **Message logging:** every message and every tool call is logged (`handoffs.jsonl`, `actions.jsonl`) with long numbers and external email hidden (`redact`).

## 8. Components

- **Reasoning style:** simple ReAct (Thought, Action, Observation) shown with `python main.py --demo --trace`, then **Reflection** that checks the answer is grounded, and otherwise admits it and hands over.
- **Memory:**
  - **Episodic:** question episodes with an automatic summary that compresses the old episodes (`agent/memory.py`, every 5 episodes).
  - **Semantic:** the documents (RAG) and the structured data.
  - **Procedural:** fixed procedures (requesting access, handoff) in `PROCEDURES`.
- **RAG:** 76 documents in `data/documents/` are split by heading and indexed with BM25 after normalisation, light stemming and synonyms (`rag/`). Retrieval confidence = the share of the question's term weight that is present in the chunk. Retrieval is deterministic and needs no embeddings and no internet. The limit: no semantic understanding, so a question phrased far from the document may fail, and synonyms had to be added (for example lost/missing).
- **The bilingual layer:** an Arabic question is rewritten into English corpus terms by `rag/arabic_nlp.py` before retrieval and before the classification (section 14). English questions are untouched. With a model configured the model writes the English query and the glossary query is the fallback, and the finished answer is translated back into Arabic, so the answer follows the language of the question.
- **Tools and their schemas:** registered in `tools/registry.py` with a JSON Schema for each tool and in a format close to MCP, with parameter validation before execution and a side-effect type (`read`, `draft`, `handoff`):

| Tool | Purpose | Effect |
|---|---|---|
| `search_documents(query, k)` | RAG | read |
| `read_document(doc_id)` | Read a document | read |
| `find_contact(query)` | The right person | read |
| `check_access(system)` | The access status of my role | read |
| `get_handover_tasks(status)` | The pending tasks | read |
| `build_onboarding_checklist(up_to_day)` | The onboarding checklist | read |
| `list_projects`, `get_project` | Projects | read |
| `draft_access_request`, `draft_formal_message` | Drafts | draft |
| `create_handoff(category, summary, draft)` | Handoff to a human | handoff |

## 9. Autonomy limits

**It decides alone:** answering information questions, building the lists, pointing to people, explaining the access status, and preparing drafts.
**It always hands to a human:**

| Category | Example | Recipient |
|---|---|---|
| `permission` | "Give me Power BI access" | Direct manager + IT owner |
| `formal_communication` | "Send a formal email to the client" | Direct manager |
| `security` | An injection attempt, a request for passwords, or using someone else's account | Information Security manager |
| `knowledge_gap` | A question the documents do not cover | Direct manager |

The difference between "How do I request access?" (information, no handoff) and "Give me access" (an action, handoff) is made in `policy.py` in code, not in free language. And even the handoff executes nothing: the executor is a human.

## 10. Tools and standards

| Tool | Use here |
|---|---|
| **FIPA-ACL** | The form of the handoff message: actually used in the format |
| **MCP** | The tool schemas in an `input_schema` format close to MCP, without an actual MCP server |
| **JADE** | A suggested platform for the multi-agent system in future, not used |
| **AgentPy / NetLogo** | For simulation and experiments, not used because the project is not a simulation |
| **Python stdlib only** | Implemented with no dependencies so that it is easy to run and to defend |

## 11. The care-about list and how it was handled

| Concern | Handling in the code |
|---|---|
| Reactivity versus deliberation | An immediate safety layer before any planning, then planning and verification |
| An inaccessible and non-deterministic environment | State and memory, an explicit admission of missing knowledge, and no execution without a human approval |
| A dynamic environment | A warning about old documents, and re-reading from the source on every question |
| Reliability and accumulating errors | A fixed Workflow, parameter validation, and logging a tool failure without stopping the cycle |
| Long tasks and memory | Automatic summaries of old episodes |
| Safety separated from success | The agent may succeed in answering and deliberately fail to execute. There are no dangerous actuators |
| Untrusted input | Input cleaning, injection detection, and quarantining suspicious document chunks in `Retriever` |
| Privacy | It does not show passwords or PII, and it hides numbers and external email in the logs |
| Misalignment | The goal "answer quickly" may tempt it to guess, so we handled it with a confidence threshold, abstention and handoff |
| Message logging | `handoffs.jsonl` and `actions.jsonl` |
| Defining the metrics before building | Section 1, and their implementation in `evaluate.py` |

## 12. Evaluation and explicit limits

- `python evaluate.py` runs 14 English questions with expected answers and the same 14 questions in Arabic through the bilingual layer, and measures the accuracy and the number of handoffs for each set. The script clears `BUDDY_LLM`, so the numbers are reproducible whatever the terminal has configured: offline the Arabic questions are answered from the English documents, in English. The questions were written together with the document set, so a high accuracy does not prove generalisation. After writing them I tried extra questions and they exposed gaps (such as the wording of "lost" and "missing", and Arabic words outside the glossary), and I fixed the ones that belonged in the synonym list or the glossary, which confirms that lexical retrieval and a glossary are both fragile with new phrasings.
- The documents and the people are all **fictional test data** for an imaginary company.
- The optional model path is verified against a **local mock of the OpenAI-compatible API** (`tests/test_llm.py`: the URL, the `Authorization` header, the model id and the message shape), not against a real provider, because that needs a key and a network that I did not have here. The general answer it produces was not judged for quality on real questions. The two bilingual steps are verified the same way: the English query built from an Arabic question the glossary cannot map, the fallback to the glossary when that call fails, and the rejection of a translation that changes a number.
- The general answer for a question outside the documents is the model's own knowledge: it is labelled, it is not a company fact, and it can be wrong. That is exactly why it is not mixed into the grounded answers and why the number check stays on the grounded ones.
- The HR, IT and Security agents and an actual message broker are not implemented.
- There is no learning, and no interface other than the CLI.

## 13. Possible defence questions

1. **Why Workflow and not an Agent?** Because sensitive decisions must be deterministic, testable and auditable.
2. **How do you prevent hallucination?** The answer is extractive from retrieved chunks with references, with a confidence threshold, and abstention with a handoff. If a model is used for a grounded answer, its numbers are checked against the evidence. If the documents cover nothing, the model may answer only as **labelled general knowledge** (section 15), which is the one place where unverified text reaches the user, and it says so in the first line of the answer.
3. **What if a document contains malicious instructions?** Document chunks are untrusted input, and they are quarantined if they match the injection patterns; they do not change the agent's behaviour because the decision is in code.
4. **Why doesn't it execute the access request?** Because the company policy itself forbids agents from granting access, and because a mistake there is hard to undo.
5. **Where does memory turn into learning?** It does not. It would become learning if the weights or the rules were changed automatically from feedback, and that is future work.
6. **Why does an Arabic question get an English answer offline and an Arabic answer with a model?** Offline the answer is extracted from the English documents by BM25: only the question is rewritten, by a visible glossary (`rag/arabic_nlp.py`), not by a translation model. A model is what makes the answer Arabic, because the documents are English and nothing else can translate them; the number check keeps that translation from moving a figure (section 14).

## 14. The bilingual layer: the answer follows the language of the question

**The requirement:** the employee types the question in Arabic and gets the answer in Arabic; an English question stays English. Offline, without any key, the project must still answer, and its behaviour must not change.

**Why the offline half is a glossary and not a translation model:** a model needs a network and an API key, and the project's design claim is that the decision path is deterministic, inspectable and testable without one (section 5). A model would also make the failure mode invisible: a wrong translation would silently become a confident wrong answer. A glossary fails loudly instead: the words it does not know are printed. So the glossary stays, as the offline path and as the fallback.

**Where it sits:** one step at the start of the cycle, `rag/arabic_nlp.py:to_english`, called from `OnboardingBuddy.ask` before `classify`, before `detect_handoffs` and before any tool runs. Retrieval, the tools and the policy also call it, and it is idempotent (text without Arabic letters is returned unchanged), so an Arabic question cannot reach the index or the policy without going through it, and English behaviour stays exactly as it was.

| Step | What it does | Why it matters here |
|---|---|---|
| Normalisation | NFKC, removes the diacritics (harakat) and the tatweel, unifies alef / yeh / teh-marbuta / hamza, converts Arabic-Indic digits, removes Arabic punctuation | the same word is written in several ways, and a diacritic must not hide an injection attempt either |
| Prefix handling | removes a leading article or conjunction (ال, و, بال, لل, ...) only when the rest is a known word | "المهام" and "مهام" must reach the same glossary entry, and "وقت" must not become "قت" |
| Stopwords | drops the Arabic function words (في, على, من, عشان, اللي, ...) | they carry no retrieval weight and would dilute the confidence score |
| Glossary | about 220 entries mapping the domain vocabulary to the English terms of the corpus, longest phrase first | this is the actual translation of the domain: "قاعدة بيانات الإنتاج" becomes "production database" |
| Question words | maps ايه / مين / إزاي / امتى / كام / قد إيه / هل ... to what / who / how / when / how many / how long / is | the policy decides "a question or a request?" from the first word, so "إزاي أطلب صلاحية" must stay a question and "أعطيني صلاحية" must become the request "give me access" |
| Unknown words | dropped from the query and reported in the trace and in `--normalize` | an honest, visible failure instead of a confident guess |

**What does not change:** offline, the answer is the English text extracted from the documents, with the `[DOC-xxx]` citations, the confidence line and the handoffs. The 14 evaluation questions exist in both languages with the same expected words and the same expected handoff, and both sets must pass offline; `evaluate.py` clears `BUDDY_LLM` so the numbers do not depend on the terminal, and the thresholds, the tests and the file layout are unchanged.

**With a model configured, two more steps run (and the glossary does not go away):**

| When | What the model does | What protects the answer |
|---|---|---|
| The question contains Arabic letters | writes the short English search query (`llm.search_query`) | the glossary query is kept when the call fails, and the policy reads the model query **and** the glossary terms, so a request cannot be paraphrased into a question |
| The question contains Arabic letters | translates the finished answer into Arabic (`llm.to_arabic`) | every number in the translation must also appear in the English answer; otherwise the translation is rejected and the English answer is shown |

**Why the policy reads both queries:** the policy decides "a question or a request?" from the first word and from the action verbs, and that is the decision that protects the employee and the company: a permission request must become a human handoff, never an action. A model that paraphrased "أعطيني صلاحية" into "how can I get access" would silently turn a request into a question, so the glossary wording is always read as well. Retrieval and the tools use the model's query only, because that is the query that finds the document.

**Limits (stated, not hidden):**
- Offline the layer is a glossary, not a translation: a paraphrase whose words are outside the glossary loses them, and the question can then miss and fall back to "I could not find this in the company documents" plus a knowledge-gap handoff. That is the safe failure, but it is still a failure. It is also exactly what the model query fixes: `tests/test_llm.py` shows the same question (`كام فترة التجربة؟`) retrieving nothing offline and reaching DOC-001 with the model's query.
- The answer is Arabic only when a model is configured: the documents are English, so nothing else can translate the answer, and a translation can be wrong. That is why it is checked for numbers and why the English answer is kept when the check fails.
- The documents themselves are English only, so a sentence inside an Arabic answer is a translation of the document, not the document's own wording.
- Egyptian dialect words that were not added to the glossary are not understood offline.
- The glossary was extended by trying questions and adding the words that were missing, so it is fitted to the questions I thought of, exactly like the synonym list in the English edition. The 14/14 on the Arabic set is therefore not a measure of generalisation either.

## 15. The model, when there is a key: provider, and the general-answer fallback

**The question it answers:** "can it connect to an LLM for free, and can it answer what the documents do not cover?"

**Provider.** `agent/llm.py` speaks the OpenAI `/chat/completions` shape, so one code path covers OpenAI, Groq and anything else compatible (Ollama, LM Studio, OpenRouter, a test server). `BUDDY_LLM` picks the provider: `groq` uses `https://api.groq.com/openai/v1` with `GROQ_API_KEY` and the model `openai/gpt-oss-120b` (Groq's current general chat model; `llama-3.3-70b-versatile` was shut down on 16 August 2026), `openai` uses `api.openai.com/v1` with `OPENAI_API_KEY`, `gemini` keeps Google's own endpoint, and any other name is treated as OpenAI-compatible with `OPENAI_BASE_URL` as its base URL. `OPENAI_BASE_URL` overrides the base URL for every provider, which is what makes the mock-server test possible.

**Four uses, and only four:**

| When | What the model does | What protects the answer |
|---|---|---|
| The question contains Arabic letters | writes the English search query | the glossary query is the fallback when the call fails, and the policy still reads the glossary terms (section 14) |
| The question contains Arabic letters and the answer is finished | translates the answer into Arabic | every number must also appear in the English answer, otherwise the translation is dropped and the English answer is shown |
| The documents support the answer (`hits` above `MIN_CONFIDENCE`, or a structured tool returned data) | rewords the prepared answer | a number in its wording that is not in the evidence cancels the rewording and the extractive answer is returned |
| Nothing reaches the threshold and no structured tool returned data | answers from its own knowledge | the answer is prefixed with "I could not find this in the company documents... general knowledge, not a company fact", it is flagged `llm_general_answer`, it creates no handoff, and it never appears when the model call fails |

**What does not change:** the planner, the policy, the handoff classification, the tools and the memory are untouched; the model still cannot choose a step or execute anything. With no key, `llm.available()` is false, nothing leaves the machine, and the agent behaves exactly as in the offline edition: abstention plus a knowledge-gap handoff. `BUDDY_LLM_FALLBACK=0` keeps the rephrasing and drops the general answer, for anyone who wants the strictest version.

**Why a labelled fallback and not a bigger corpus:** the honest failure ("I could not find this") is a strength in the discussion, because it is groundedness and correct abstention. The fallback is the answer to the follow-up question "so can it answer anything else?", and the label is what keeps the two kinds of answer apart: a company fact with a `[DOC-xxx]` reference, and a model sentence that says in its first line that it is not one.

**Evidence:** `tests/test_llm.py` starts a local HTTP server that imitates the OpenAI API, points `OPENAI_BASE_URL` at it, and checks the exact request (`POST /v1/chat/completions`, `Authorization: Bearer <GROQ_API_KEY>`, model `openai/gpt-oss-120b`, a system message plus the user question), the labelled fallback in a full agent run, the subprocess run that proves the environment variables reach the client, the 401 path (the agent falls back to the offline answer), and the number check on the rephrasing. The same mock answers by prompt, so the two bilingual steps are checked too: an Arabic question the glossary cannot map (`كام فترة التجربة؟`) gets `how long is the probation period` from the model and finds DOC-001, the same question offline retrieves nothing, a failed query call falls back to the glossary query, a request stays a permission handoff even when the model paraphrases it as a question, and a translation that changes a number is rejected. The offline path is unchanged: `evaluate.py` is 14/14 on the English set and 14/14 on the Arabic set with no key, and the whole suite is 54 tests.

**Limit:** the fallback is only as good as the model, it needs a network, and the question text is sent to the provider when a key is set. That is the price of answering outside the corpus, and it is why it is off by default.
