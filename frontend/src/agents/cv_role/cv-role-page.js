/* Dedicated 3-step CV Screening interface for Agent 04 (cv_role).
   - Connects strictly to the real POST /api/tasks endpoint (agent_id: "agent_04").
   - Zero innerHTML/insertAdjacentHTML (DOM constructed via document.createElement + textContent).
   - Never persists CV data or results; clears CV text/base64 from memory once sent.
   - Never logs CV content or results to console. */

import "./cv-role.css";
import { TRANSLATIONS, formatMessage, formatPlural } from "./cv-role-i18n.js";

const AGENT_ID = "agent_04";
const LANG_STORAGE_KEY = "cv_role_lang";
const FONT_LINK_ID = "cv-role-font-link";
const FONT_STYLESHEET_URL =
  "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&display=swap";

const MAX_CANDIDATES = 10;
const MAX_CV_BYTES = 5 * 1024 * 1024;
const MAX_TOTAL_BYTES = 20 * 1024 * 1024;
const ALLOWED_EXTENSIONS = [".pdf", ".docx", ".txt"];
const REQUEST_TIMEOUT_MS = 90_000;

const DEFAULT_WEIGHTS = Object.freeze({
  required_skills_weight: 55,
  experience_weight: 25,
  nice_to_have_skills_weight: 10,
  role_relevance_weight: 10,
});

/* Suggested job level presets (placeholders pending team approval). */
const JOB_LEVEL_PRESETS = Object.freeze({
  junior: {
    labelKey: "jobLevelJunior",
    min_years_experience: 0,
    weights: {
      required_skills_weight: 55,
      experience_weight: 15,
      nice_to_have_skills_weight: 15,
      role_relevance_weight: 15,
    },
  },
  professional: {
    labelKey: "jobLevelProfessional",
    min_years_experience: 3,
    weights: {
      required_skills_weight: 55,
      experience_weight: 25,
      nice_to_have_skills_weight: 10,
      role_relevance_weight: 10,
    },
  },
  senior: {
    labelKey: "jobLevelSenior",
    min_years_experience: 6,
    weights: {
      required_skills_weight: 45,
      experience_weight: 35,
      nice_to_have_skills_weight: 10,
      role_relevance_weight: 10,
    },
  },
});

const TEXT_ENCODER = new TextEncoder();

function ensureFontLink() {
  if (document.getElementById(FONT_LINK_ID)) return;
  const link = document.createElement("link");
  link.id = FONT_LINK_ID;
  link.rel = "stylesheet";
  link.href = FONT_STYLESHEET_URL;
  document.head.appendChild(link);
}

function getApiBase() {
  const configured = document.documentElement.dataset.apiBaseUrl;
  return configured ? configured.replace(/\/$/, "") : "/api";
}

function loadSavedLang() {
  try {
    return localStorage.getItem(LANG_STORAGE_KEY) === "ar" ? "ar" : "en";
  } catch {
    return "en";
  }
}

function saveLang(lang) {
  try {
    localStorage.setItem(LANG_STORAGE_KEY, lang);
  } catch {
    // Ignore storage unavailability
  }
}

/* Safe DOM helper: all string children become Text nodes (no innerHTML). */
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  let deferredValue;
  if (attrs) {
    for (const [key, val] of Object.entries(attrs)) {
      if (val === undefined || val === null || val === false) continue;
      if (key === "className") {
        node.className = val;
      } else if (key === "style" && typeof val === "object") {
        Object.assign(node.style, val);
      } else if (key.startsWith("on") && typeof val === "function") {
        node.addEventListener(key.slice(2).toLowerCase(), val);
      } else if (key === "disabled" || key === "selected" || key === "multiple") {
        node[key] = Boolean(val);
      } else if (key === "value") {
        deferredValue = String(val);
      } else {
        node.setAttribute(key, String(val));
      }
    }
  }
  for (const child of children.flat()) {
    if (child === undefined || child === null || child === false) continue;
    if (child instanceof Node) {
      node.appendChild(child);
    } else {
      node.appendChild(document.createTextNode(String(child)));
    }
  }
  if (deferredValue !== undefined) {
    node.value = deferredValue;
  }
  return node;
}

function formatBytes(bytes) {
  if (!bytes || bytes <= 0) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function getFileExtension(name) {
  const idx = String(name || "").lastIndexOf(".");
  return idx >= 0 ? name.slice(idx).toLowerCase() : "";
}

function candidateByteSize(cand) {
  if (cand.cleared) return 0;
  if (cand.mode === "file") return cand.fileBytes || 0;
  return cand.cvText ? TEXT_ENCODER.encode(cand.cvText).length : 0;
}

function readFileAsBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const res = typeof reader.result === "string" ? reader.result : "";
      const commaIdx = res.indexOf(",");
      const b64 = commaIdx >= 0 ? res.slice(commaIdx + 1) : res;
      resolve(b64);
    };
    reader.onerror = () => reject(new Error("file_read_failed"));
    reader.readAsDataURL(file);
  });
}

function areWeightsEqual(a, b) {
  return (
    Math.abs(Number(a.required_skills_weight) - Number(b.required_skills_weight)) < 0.01 &&
    Math.abs(Number(a.experience_weight) - Number(b.experience_weight)) < 0.01 &&
    Math.abs(Number(a.nice_to_have_skills_weight) - Number(b.nice_to_have_skills_weight)) < 0.01 &&
    Math.abs(Number(a.role_relevance_weight) - Number(b.role_relevance_weight)) < 0.01
  );
}

function sanitizeTechnicalText(raw) {
  const text = String(raw || "").trim();
  if (!text) return "";
  const noTrace = text.split(/Traceback\s*\(most recent call last\):/i)[0].trim();
  return noTrace.length > 400 ? `${noTrace.slice(0, 400)}...` : noTrace;
}

function createFreshState(lang) {
  return {
    lang,
    step: 1,
    nextCandId: 1,
    jobLevel: "",
    jobLevelEdited: false,
    useAi: false,
    aiRequested: false,
    job: {
      title: "",
      description: "",
      required_skills: [],
      nice_to_have_skills: [],
      min_years_experience: "0",
      min_score_threshold: "",
    },
    weights: { ...DEFAULT_WEIGHTS },
    skillNotes: {
      required_skills: null,
      nice_to_have_skills: null,
    },
    step1Errors: {},
    candidates: [],
    readingFiles: false,
    step2Error: null,
    loading: false,
    apiError: null,
    output: null,
    selectedCandidateId: null,
    sortBy: "score_desc",
    filterRec: "all",
    filterMinScore: "",
  };
}

export async function renderCvRolePage(outlet) {
  ensureFontLink();
  let state = createFreshState(loadSavedLang());
  let activeAbortController = null;
  let clearBtnEl = null;

  function syncClearBtn() {
    if (clearBtnEl) {
      clearBtnEl.disabled = isStatePristine() && !state.loading && !state.readingFiles;
    }
  }

  function t(key, vars) {
    const dict = TRANSLATIONS[state.lang] || TRANSLATIONS.en;
    const raw = dict[key] ?? TRANSLATIONS.en[key] ?? key;
    return vars ? formatMessage(raw, vars) : raw;
  }

  function p(domain, count) {
    return formatPlural(state.lang, domain, count);
  }

  function weightsTotal() {
    return (
      Number(state.weights.required_skills_weight || 0) +
      Number(state.weights.experience_weight || 0) +
      Number(state.weights.nice_to_have_skills_weight || 0) +
      Number(state.weights.role_relevance_weight || 0)
    );
  }

  function isStatePristine() {
    return (
      state.step === 1 &&
      !state.loading &&
      !state.readingFiles &&
      state.jobLevel === "" &&
      !state.job.title.trim() &&
      !state.job.description.trim() &&
      state.job.required_skills.length === 0 &&
      state.job.nice_to_have_skills.length === 0 &&
      String(state.job.min_years_experience) === "0" &&
      String(state.job.min_score_threshold) === "" &&
      areWeightsEqual(state.weights, DEFAULT_WEIGHTS) &&
      state.candidates.length === 0 &&
      !state.output &&
      !state.apiError
    );
  }

  function friendlyErrorMessage(rawMessage, targetName) {
    const raw = sanitizeTechnicalText(rawMessage);
    const lower = raw.toLowerCase();
    const displayName = targetName || (state.lang === "ar" ? "الملف" : "The file");

    if (lower.includes("missing %pdf- header") || lower.includes("does not match .pdf")) {
      return t("friendlyInvalidPdf", { name: displayName });
    }
    if (lower.includes("password-protected")) {
      return t("friendlyLockedPdf", { name: displayName });
    }
    if (lower.includes("scanned") || lower.includes("image-only") || lower.includes("ocr is not enabled")) {
      return t("friendlyScannedPdf", { name: displayName });
    }
    if (lower.includes("unable to read pdf") || lower.includes("unable to extract text from pdf")) {
      return t("friendlyCorruptPdf", { name: displayName });
    }
    if (
      lower.includes(".docx") ||
      lower.includes("word/document.xml") ||
      lower.includes("unable to read docx")
    ) {
      return t("friendlyInvalidDocx", { name: displayName });
    }
    if (
      lower.includes("unable to decode txt") ||
      lower.includes("appears to be binary")
    ) {
      return t("friendlyBadTxtEncoding", { name: displayName });
    }
    if (lower.includes("unsupported file extension")) {
      return t("friendlyUnsupportedFile", { name: displayName });
    }
    if (
      lower.includes("empty (0 bytes)") ||
      lower.includes("no extractable text") ||
      lower.includes("cv text is empty") ||
      lower.includes("no readable text")
    ) {
      return t("friendlyEmptyFile", { name: displayName });
    }
    if (lower.includes("all submitted cvs failed")) {
      return t("friendlyAllCvsFailed");
    }
    if (lower.includes("job_description")) {
      return t("friendlyBadJobDesc");
    }
    if (lower.includes("sum to 100")) {
      return t("friendlyBadWeights");
    }
    if (targetName) {
      return t("friendlyGenericFileError", { name: displayName });
    }
    return t("errUnexpected");
  }

  function renderTechDetails(rawMessage) {
    const sanitized = sanitizeTechnicalText(rawMessage);
    if (!sanitized) return null;
    return el(
      "details",
      { className: "cv-tech-details" },
      el("summary", {}, t("techDetailsToggle")),
      el("code", { className: "cv-tech-code" }, sanitized)
    );
  }

  function validateStep1() {
    const errors = {};
    if (!state.job.title.trim()) errors.title = t("errTitleRequired");
    if (!state.job.description.trim()) errors.description = t("errDescRequired");
    if (state.job.required_skills.length < 1) errors.required_skills = t("errReqSkillsMin");

    const minYrs = Number(state.job.min_years_experience);
    if (
      state.job.min_years_experience === "" ||
      Number.isNaN(minYrs) ||
      minYrs < 0 ||
      minYrs > 50
    ) {
      errors.min_years_experience = t("errMinYearsRange");
    }

    if (String(state.job.min_score_threshold).trim() !== "") {
      const thresh = Number(state.job.min_score_threshold);
      if (Number.isNaN(thresh) || thresh < 0 || thresh > 100) {
        errors.min_score_threshold = t("errThresholdRange");
      }
    }

    const wVals = Object.values(state.weights).map(Number);
    if (wVals.some((w) => Number.isNaN(w) || w < 0 || w > 100)) {
      errors.weights = t("errWeightNegative");
    } else {
      const sum = weightsTotal();
      if (Math.abs(sum - 100) > 0.01) {
        errors.weights = t("errWeightsSum", { total: Number(sum.toFixed(2)) });
      }
    }

    state.step1Errors = errors;
    return Object.keys(errors).length === 0;
  }

  function validateStep2() {
    state.step2Error = null;
    for (const c of state.candidates) c.error = null;

    if (state.candidates.length < 1) {
      state.step2Error = t("errNoCandidates");
      return false;
    }
    if (state.candidates.length > MAX_CANDIDATES) {
      state.step2Error = t("errTooManyCandidates");
      return false;
    }

    let totalBytes = 0;
    let valid = true;

    state.candidates.forEach((cand, idx) => {
      const num = idx + 1;
      if (cand.cleared) {
        cand.error = t("errCandidateMissingContent", { num });
        valid = false;
        return;
      }
      if (cand.mode === "file") {
        if (!cand.fileBase64 || !cand.filename) {
          cand.error = t("errCandidateMissingContent", { num });
          valid = false;
          return;
        }
        const ext = getFileExtension(cand.filename);
        if (!ALLOWED_EXTENSIONS.includes(ext)) {
          cand.error = t("errUnsupportedExt", { name: cand.filename });
          valid = false;
          return;
        }
        if (cand.fileBytes <= 0) {
          cand.error = t("errFileEmpty", { name: cand.filename });
          valid = false;
          return;
        }
        if (cand.fileBytes > MAX_CV_BYTES) {
          cand.error = t("errFileTooLarge", {
            name: cand.filename,
            size: formatBytes(cand.fileBytes),
          });
          valid = false;
          return;
        }
        totalBytes += cand.fileBytes;
      } else {
        const txt = (cand.cvText || "").trim();
        if (!txt) {
          cand.error = t("errCandidateMissingContent", { num });
          valid = false;
          return;
        }
        const txtBytes = TEXT_ENCODER.encode(cand.cvText).length;
        if (txtBytes > MAX_CV_BYTES) {
          cand.error = t("errCandidateTextTooLarge", { num });
          valid = false;
          return;
        }
        totalBytes += txtBytes;
      }
    });

    if (totalBytes > MAX_TOTAL_BYTES) {
      state.step2Error = t("errTotalTooLarge", { size: formatBytes(totalBytes) });
      valid = false;
    }
    return valid;
  }

  function addSkill(listKey, rawSkill) {
    const cleaned = String(rawSkill || "").trim();
    if (!cleaned) return false;
    const list = state.job[listKey];
    if (list.some((s) => s.toLowerCase() === cleaned.toLowerCase())) {
      state.skillNotes[listKey] = t("skillDuplicateNote", { skill: cleaned });
      return false;
    }
    list.push(cleaned);
    state.skillNotes[listKey] = null;
    if (listKey === "required_skills") delete state.step1Errors.required_skills;
    return true;
  }

  async function handleIncomingFiles(fileList) {
    if (state.readingFiles || state.loading) return;
    const files = Array.from(fileList || []);
    if (!files.length) return;

    state.step2Error = null;
    state.readingFiles = true;
    render();

    try {
      for (const file of files) {
        if (state.candidates.length >= MAX_CANDIDATES) {
          state.step2Error = t("errTooManyCandidates");
          break;
        }
        const ext = getFileExtension(file.name);
        if (!ALLOWED_EXTENSIONS.includes(ext)) {
          state.step2Error = t("errUnsupportedExt", { name: file.name });
          continue;
        }
        if (file.size === 0) {
          state.step2Error = t("errFileEmpty", { name: file.name });
          continue;
        }
        if (file.size > MAX_CV_BYTES) {
          state.step2Error = t("errFileTooLarge", {
            name: file.name,
            size: formatBytes(file.size),
          });
          continue;
        }
        try {
          const b64 = await readFileAsBase64(file);
          const currentTotal = state.candidates.reduce((acc, c) => acc + candidateByteSize(c), 0);
          if (currentTotal + file.size > MAX_TOTAL_BYTES) {
            state.step2Error = t("errTotalTooLarge", {
              size: formatBytes(currentTotal + file.size),
            });
            break;
          }
          // Always append a brand-new candidate card; never modify existing cards.
          state.candidates.push({
            id: state.nextCandId++,
            label: "",
            mode: "file",
            filename: file.name,
            fileBase64: b64,
            fileBytes: file.size,
            cvText: "",
            error: null,
            cleared: false,
          });
        } catch {
          state.step2Error = t("errFileReadFailed", { name: file.name });
        }
      }
    } finally {
      state.readingFiles = false;
      render();
    }
  }

  async function replaceCandidateFile(cand, file) {
    if (state.readingFiles || state.loading || !file) return;
    cand.error = null;
    state.step2Error = null;
    const ext = getFileExtension(file.name);
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      cand.error = t("errUnsupportedExt", { name: file.name });
      render();
      return;
    }
    if (file.size === 0) {
      cand.error = t("errFileEmpty", { name: file.name });
      render();
      return;
    }
    if (file.size > MAX_CV_BYTES) {
      cand.error = t("errFileTooLarge", {
        name: file.name,
        size: formatBytes(file.size),
      });
      render();
      return;
    }

    state.readingFiles = true;
    render();
    try {
      const otherBytes = state.candidates.reduce(
        (acc, c) => (c.id === cand.id ? acc : acc + candidateByteSize(c)),
        0
      );
      if (otherBytes + file.size > MAX_TOTAL_BYTES) {
        cand.error = t("errTotalTooLarge", { size: formatBytes(otherBytes + file.size) });
        return;
      }
      const b64 = await readFileAsBase64(file);
      cand.mode = "file";
      cand.filename = file.name;
      cand.fileBase64 = b64;
      cand.fileBytes = file.size;
      cand.cvText = "";
      cand.cleared = false;
    } catch {
      cand.error = t("errFileReadFailed", { name: file.name });
    } finally {
      state.readingFiles = false;
      render();
    }
  }

  function clearCvContentFromMemory() {
    for (const cand of state.candidates) {
      cand.cvText = "";
      cand.fileBase64 = "";
      cand.fileBytes = 0;
      cand.filename = "";
      cand.cleared = true;
    }
  }


  function renderAiToggle() {
    const box = el("input", {
      id: "cv-use-ai",
      type: "checkbox",
      className: "cv-checkbox",
      onChange: (ev) => {
        state.useAi = ev.target.checked;
      },
    });
    box.checked = state.useAi;
    return el(
      "div",
      { className: "cv-field" },
      el("label", { className: "cv-label", for: "cv-use-ai" }, box, " ", t("aiToggleLabel")),
      el("div", { className: "cv-help" }, t("aiToggleHint"))
    );
  }

  function renderAiSummaryBlock(report) {
    if (report.llm_status === "used" && report.ai_summary) {
      const strengths = report.ai_strengths || [];
      return el(
        "div",
        { className: "cv-field" },
        el("h3", { className: "cv-label" }, t("aiSummaryHeading")),
        el("div", { className: "cv-help" }, report.ai_advisory_notice || t("aiAdvisoryLabel")),
        el("p", {}, report.ai_summary),
        strengths.length
          ? el(
              "div",
              {},
              el("h3", { className: "cv-label" }, t("aiStrengthsHeading")),
              el(
                "ul",
                { className: "cv-bullet-list" },
                strengths.map((s) => el("li", {}, s))
              )
            )
          : null
      );
    }
    if (state.aiRequested) {
      return el("div", { className: "cv-field" }, el("div", { className: "cv-help" }, t("aiUnavailable")));
    }
    return null;
  }

  function buildTaskInput() {
    const jd = {
      title: state.job.title.trim(),
      description: state.job.description.trim(),
      required_skills: [...state.job.required_skills],
      nice_to_have_skills: [...state.job.nice_to_have_skills],
      min_years_experience: Number(state.job.min_years_experience),
    };
    if (String(state.job.min_score_threshold).trim() !== "") {
      jd.min_score_threshold = Number(state.job.min_score_threshold);
    }

    const cvs = state.candidates.map((cand) => {
      const entry = {};
      if (cand.label && cand.label.trim()) {
        entry.candidate_label = cand.label.trim();
      }
      if (cand.mode === "file") {
        entry.cv_file_base64 = cand.fileBase64;
        entry.cv_filename = cand.filename;
      } else {
        entry.cv_text = cand.cvText;
      }
      return entry;
    });

    const taskInput = {
      job_description: jd,
      scoring_config: {
        required_skills_weight: Number(state.weights.required_skills_weight),
        experience_weight: Number(state.weights.experience_weight),
        nice_to_have_skills_weight: Number(state.weights.nice_to_have_skills_weight),
        role_relevance_weight: Number(state.weights.role_relevance_weight),
      },
      cvs,
    };
    if (state.useAi) {
      taskInput.use_llm = true;
    }
    return taskInput;
  }

  async function submitScreening() {
    if (state.loading || state.readingFiles) return;
    if (!validateStep1()) {
      state.step = 1;
      render();
      return;
    }
    if (!validateStep2()) {
      state.step = 2;
      render();
      return;
    }

    if (activeAbortController) {
      activeAbortController.abort();
    }
    const controller = new AbortController();
    controller.cvCleared = false;
    activeAbortController = controller;
    const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

    state.step = 3;
    state.loading = true;
    state.apiError = null;
    state.output = null;
    state.selectedCandidateId = null;
    state.aiRequested = state.useAi;
    render();

    try {
      const payload = buildTaskInput();
      const response = await fetch(`${getApiBase()}/tasks`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          agent_id: AGENT_ID,
          input: payload,
          metadata: { source: "cv_role_ui" },
        }),
        signal: controller.signal,
      });

      const body = await response.json().catch(() => null);

      if (!response.ok) {
        const raw = body?.message || `HTTP ${response.status}`;
        const friendly =
          response.status === 413
            ? t("errPayloadTooLarge")
            : friendlyErrorMessage(raw, null);
        state.apiError = { message: friendly, technical: raw, canRetry: true };
        return;
      }

      const out = body?.output;
      const isAgentError =
        !body ||
        body.success === false ||
        Boolean(body.error) ||
        !out ||
        out.error === true ||
        out.result === "error";

      if (isAgentError) {
        const raw = String(out?.message || body?.message || body?.error || "");
        const singleTarget =
          state.candidates.length === 1
            ? state.candidates[0].label || state.candidates[0].filename || null
            : null;
        state.apiError = {
          message: friendlyErrorMessage(raw, singleTarget),
          technical: raw,
          canRetry: true,
        };
        return;
      }

      // Clear raw CV text & base64 bytes from browser memory after successful submission
      clearCvContentFromMemory();
      state.output = out;
      const ranked = Array.isArray(out.ranked_candidates) ? out.ranked_candidates : [];
      state.selectedCandidateId = ranked.length > 0 ? ranked[0].candidate_id : null;
    } catch (err) {
      if (controller.cvCleared) return;
      if (err && err.name === "AbortError") {
        state.apiError = { message: t("errTimeout"), technical: "AbortError (90s timeout)", canRetry: true };
      } else {
        state.apiError = { message: t("errNetwork"), technical: err?.message || "NetworkError", canRetry: true };
      }
    } finally {
      clearTimeout(timeoutId);
      if (activeAbortController === controller) activeAbortController = null;
      if (!controller.cvCleared) {
        state.loading = false;
        render();
      }
    }
  }

  function renderTagSection(listKey, labelKey, inputId, errorMsg) {
    const inputEl = el("input", {
      id: inputId,
      type: "text",
      className: "cv-input",
      placeholder: t("skillPlaceholder"),
    });

    const addBtn = el(
      "button",
      {
        type: "button",
        className: "cv-btn cv-btn-secondary",
        disabled: true,
      },
      t("addSkillBtn")
    );

    const syncAddBtn = () => {
      addBtn.disabled = !inputEl.value.trim();
    };

    const handleAdd = () => {
      const added = addSkill(listKey, inputEl.value);
      if (added) {
        inputEl.value = "";
      }
      render();
      const refocused = document.getElementById(inputId);
      if (refocused) refocused.focus();
    };

    inputEl.addEventListener("input", syncAddBtn);
    inputEl.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        ev.preventDefault();
        if (inputEl.value.trim()) handleAdd();
      }
    });
    addBtn.addEventListener("click", handleAdd);

    const tagsRow = el(
      "div",
      { className: "cv-tags-list" },
      state.job[listKey].map((skill, idx) =>
        el(
          "span",
          { className: "cv-tag cv-tag-has-remove" },
          skill,
          el(
            "button",
            {
              type: "button",
              className: "cv-tag-remove",
              "aria-label": `${t("removeSkillAria")} ${skill}`,
              onClick: () => {
                state.job[listKey].splice(idx, 1);
                state.skillNotes[listKey] = null;
                render();
              },
            },
            "×"
          )
        )
      )
    );

    const noteMsg = state.skillNotes[listKey];

    return el(
      "div",
      { className: "cv-field" },
      el("label", { className: "cv-label", for: inputId }, t(labelKey)),
      el("div", { className: "cv-tag-entry" }, inputEl, addBtn),
      tagsRow,
      noteMsg ? el("div", { className: "cv-field-note", role: "status" }, noteMsg) : null,
      errorMsg ? el("div", { className: "cv-field-error", role: "alert" }, errorMsg) : null
    );
  }

  function renderSkillsReviewBox() {
    const reqList = state.job.required_skills;
    const niceList = state.job.nice_to_have_skills;

    return el(
      "div",
      { className: "cv-skills-review-box" },
      el("h3", { className: "cv-review-subhead" }, t("skillsReviewTitle")),
      el("p", { className: "cv-help-intro" }, t("skillsReviewIntro")),
      el(
        "div",
        { className: "cv-grid-2" },
        el(
          "div",
          {},
          el(
            "div",
            { className: "cv-label" },
            `${t("skillsReviewRequiredLabel")} (${p("skills", reqList.length)})`
          ),
          reqList.length > 0
            ? el(
                "div",
                { className: "cv-tags-list" },
                reqList.map((s) => el("span", { className: "cv-tag" }, s))
              )
            : el("div", { className: "cv-help" }, t("skillsReviewNone"))
        ),
        el(
          "div",
          {},
          el(
            "div",
            { className: "cv-label" },
            `${t("skillsReviewNiceLabel")} (${p("skills", niceList.length)})`
          ),
          niceList.length > 0
            ? el(
                "div",
                { className: "cv-tags-list" },
                niceList.map((s) => el("span", { className: "cv-tag" }, s))
              )
            : el("div", { className: "cv-help" }, t("skillsReviewNone"))
        )
      )
    );
  }

  function renderStep1() {
    const errs = state.step1Errors;
    const totalBox = el("div", { id: "cv-weights-total-box" });
    const resetWeightsBtn = el(
      "button",
      {
        type: "button",
        className: "cv-btn cv-btn-secondary cv-btn-sm",
        disabled: areWeightsEqual(state.weights, DEFAULT_WEIGHTS),
        onClick: () => {
          state.weights = { ...DEFAULT_WEIGHTS };
          if (state.jobLevel) state.jobLevelEdited = true;
          delete state.step1Errors.weights;
          render();
        },
      },
      t("resetWeightsBtn")
    );

    const updateTotalBox = () => {
      const sum = weightsTotal();
      const rounded = Number(sum.toFixed(2));
      const valid = Math.abs(sum - 100) <= 0.01;
      totalBox.className = `cv-weights-total ${valid ? "is-valid" : "is-invalid"}`;
      totalBox.replaceChildren(
        el("strong", {}, `${t("weightTotalLabel")}: ${rounded}%`),
        el(
          "span",
          {},
          valid ? t("weightValidMsg") : t("weightInvalidMsg", { total: rounded })
        )
      );
      resetWeightsBtn.disabled = areWeightsEqual(state.weights, DEFAULT_WEIGHTS);
    };
    updateTotalBox();

    const levelSelect = el(
      "select",
      {
        id: "cv-job-level",
        className: "cv-select",
        value: state.jobLevel,
        onChange: (ev) => {
          const level = ev.target.value;
          state.jobLevel = level;
          state.jobLevelEdited = false;
          if (level && JOB_LEVEL_PRESETS[level]) {
            const preset = JOB_LEVEL_PRESETS[level];
            state.job.min_years_experience = String(preset.min_years_experience);
            state.weights = { ...preset.weights };
            delete state.step1Errors.min_years_experience;
            delete state.step1Errors.weights;
          }
          render();
        },
      },
      el("option", { value: "" }, t("jobLevelNone")),
      ...Object.entries(JOB_LEVEL_PRESETS).map(([key, cfg]) =>
        el("option", { value: key }, t(cfg.labelKey))
      )
    );

    const makeWeightField = (key, labelKey, helpKey) => {
      const id = `cv-w-${key}`;
      const input = el("input", {
        id,
        type: "number",
        min: "0",
        max: "100",
        step: "1",
        className: "cv-input",
        value: String(state.weights[key]),
        onInput: (ev) => {
          state.weights[key] = ev.target.value === "" ? 0 : Number(ev.target.value);
          if (state.jobLevel) state.jobLevelEdited = true;
          delete state.step1Errors.weights;
          updateTotalBox();
          syncClearBtn();
        },
      });
      return el(
        "div",
        { className: "cv-field" },
        el("label", { className: "cv-label", for: id }, t(labelKey)),
        input,
        el("div", { className: "cv-help" }, t(helpKey))
      );
    };

    const jobCard = el(
      "section",
      { className: "cv-card" },
      el("h2", { className: "cv-section-title" }, t("jobSectionTitle")),
      el(
        "div",
        { className: "cv-field" },
        el("label", { className: "cv-label", for: "cv-job-level" }, t("jobLevelLabel")),
        levelSelect,
        el("div", { className: "cv-help" }, t("jobLevelHint"))
      ),
      el(
        "div",
        { className: "cv-field" },
        el("label", { className: "cv-label", for: "cv-job-title" }, t("jobTitleLabel")),
        el("input", {
          id: "cv-job-title",
          type: "text",
          className: "cv-input",
          placeholder: t("jobTitlePlaceholder"),
          value: state.job.title,
          onInput: (ev) => {
            state.job.title = ev.target.value;
            delete state.step1Errors.title;
            syncClearBtn();
          },
        }),
        errs.title ? el("div", { className: "cv-field-error", role: "alert" }, errs.title) : null
      ),
      el(
        "div",
        { className: "cv-field" },
        el("label", { className: "cv-label", for: "cv-job-desc" }, t("jobDescLabel")),
        el(
          "textarea",
          {
            id: "cv-job-desc",
            className: "cv-textarea",
            placeholder: t("jobDescPlaceholder"),
            onInput: (ev) => {
              state.job.description = ev.target.value;
              delete state.step1Errors.description;
              syncClearBtn();
            },
          },
          state.job.description
        ),
        errs.description
          ? el("div", { className: "cv-field-error", role: "alert" }, errs.description)
          : null
      ),
      renderTagSection(
        "required_skills",
        "requiredSkillsLabel",
        "cv-req-skill-input",
        errs.required_skills
      ),
      renderTagSection(
        "nice_to_have_skills",
        "niceSkillsLabel",
        "cv-nice-skill-input",
        null
      ),
      el(
        "div",
        { className: "cv-grid-2" },
        el(
          "div",
          { className: "cv-field" },
          el("label", { className: "cv-label", for: "cv-min-years" }, t("minYearsLabel")),
          el("input", {
            id: "cv-min-years",
            type: "number",
            min: "0",
            max: "50",
            step: "0.5",
            className: "cv-input",
            value: String(state.job.min_years_experience),
            onInput: (ev) => {
              state.job.min_years_experience = ev.target.value;
              if (state.jobLevel) state.jobLevelEdited = true;
              delete state.step1Errors.min_years_experience;
              syncClearBtn();
            },
          }),
          errs.min_years_experience
            ? el("div", { className: "cv-field-error", role: "alert" }, errs.min_years_experience)
            : null
        ),
        el(
          "div",
          { className: "cv-field" },
          el("label", { className: "cv-label", for: "cv-min-threshold" }, t("minThresholdLabel")),
          el("input", {
            id: "cv-min-threshold",
            type: "number",
            min: "0",
            max: "100",
            step: "1",
            className: "cv-input",
            value: String(state.job.min_score_threshold),
            onInput: (ev) => {
              state.job.min_score_threshold = ev.target.value;
              delete state.step1Errors.min_score_threshold;
              syncClearBtn();
            },
          }),
          el("div", { className: "cv-help" }, t("minThresholdHint")),
          errs.min_score_threshold
            ? el("div", { className: "cv-field-error", role: "alert" }, errs.min_score_threshold)
            : null
        )
      ),
      renderSkillsReviewBox(),
      renderAiToggle()
    );

    const weightsCard = el(
      "section",
      { className: "cv-card" },
      el(
        "div",
        { className: "cv-section-head" },
        el("h2", { className: "cv-section-title" }, t("weightsSectionTitle")),
        resetWeightsBtn
      ),
      el("p", { className: "cv-help-intro" }, t("weightsIntro")),
      el(
        "div",
        { className: "cv-grid-4" },
        makeWeightField("required_skills_weight", "weightRequiredLabel", "weightRequiredHelp"),
        makeWeightField("experience_weight", "weightExpLabel", "weightExpHelp"),
        makeWeightField("nice_to_have_skills_weight", "weightNiceLabel", "weightNiceHelp"),
        makeWeightField("role_relevance_weight", "weightRelevanceLabel", "weightRelevanceHelp")
      ),
      totalBox,
      errs.weights ? el("div", { className: "cv-field-error", role: "alert" }, errs.weights) : null
    );

    const actions = el(
      "div",
      { className: "cv-actions-row" },
      el("span", {}),
      el(
        "button",
        {
          type: "button",
          className: "cv-btn cv-btn-primary",
          onClick: () => {
            if (validateStep1()) {
              state.step = 2;
            }
            render();
          },
        },
        t("nextToCvsBtn")
      )
    );

    return el("div", {}, jobCard, weightsCard, actions);
  }

  function renderStep2() {
    const busy = state.loading || state.readingFiles;
    const batchFileInput = el("input", {
      id: "cv-batch-file-input",
      type: "file",
      className: "cv-visually-hidden",
      accept: ALLOWED_EXTENSIONS.join(","),
      multiple: true,
      onChange: async (ev) => {
        const files = ev.target.files ? Array.from(ev.target.files) : [];
        ev.target.value = "";
        await handleIncomingFiles(files);
      },
    });

    const totalSizeNode = el("strong", { id: "cv-batch-total-size" });
    const updateBatchMeta = () => {
      const total = state.candidates.reduce((acc, c) => acc + candidateByteSize(c), 0);
      totalSizeNode.textContent = `${formatBytes(total)} / 20 MB`;
    };
    updateBatchMeta();

    const dropzone = el(
      "div",
      {
        className: "cv-dropzone",
        onDragover: (ev) => {
          ev.preventDefault();
          if (!busy) dropzone.classList.add("is-dragover");
        },
        onDragleave: () => dropzone.classList.remove("is-dragover"),
        onDrop: async (ev) => {
          ev.preventDefault();
          dropzone.classList.remove("is-dragover");
          if (!busy && ev.dataTransfer?.files) {
            await handleIncomingFiles(ev.dataTransfer.files);
          }
        },
      },
      batchFileInput,
      el("div", { className: "cv-dropzone-title" }, t("dropzoneTitle")),
      el("div", { className: "cv-dropzone-sub" }, t("dropzoneSub")),
      el(
        "div",
        { className: "cv-dropzone-actions" },
        el(
          "button",
          {
            type: "button",
            className: "cv-btn cv-btn-primary",
            disabled: busy || state.candidates.length >= MAX_CANDIDATES,
            onClick: () => batchFileInput.click(),
          },
          state.readingFiles
            ? el("span", { className: "cv-btn-spinner", "aria-hidden": "true" })
            : null,
          state.readingFiles ? t("readingFilesBtn") : t("chooseFilesBtn")
        ),
        el(
          "button",
          {
            type: "button",
            className: "cv-btn cv-btn-secondary",
            disabled: busy || state.candidates.length >= MAX_CANDIDATES,
            onClick: () => {
              if (state.candidates.length >= MAX_CANDIDATES) {
                state.step2Error = t("errTooManyCandidates");
                render();
                return;
              }
              state.step2Error = null;
              state.candidates.push({
                id: state.nextCandId++,
                label: "",
                mode: "text",
                filename: "",
                fileBase64: "",
                fileBytes: 0,
                cvText: "",
                error: null,
                cleared: false,
              });
              render();
            },
          },
          t("addPastedBtn")
        )
      )
    );

    const candidateCards = state.candidates.map((cand, idx) => {
      const num = idx + 1;
      const labelId = `cv-cand-label-${cand.id}`;
      const textId = `cv-cand-text-${cand.id}`;
      const singleFileId = `cv-cand-file-${cand.id}`;

      const singleInput = el("input", {
        id: singleFileId,
        type: "file",
        className: "cv-visually-hidden",
        accept: ALLOWED_EXTENSIONS.join(","),
        onChange: async (ev) => {
          const f = ev.target.files?.[0];
          ev.target.value = "";
          if (f) await replaceCandidateFile(cand, f);
        },
      });

      const contentBody = cand.cleared
        ? el("div", { className: "cv-cleared-note" }, t("clearedFromMemoryBadge"))
        : el(
            "div",
            {},
            el(
              "div",
              { className: "cv-mode-tabs", role: "tablist" },
              el(
                "button",
                {
                  type: "button",
                  role: "tab",
                  "aria-selected": String(cand.mode === "file"),
                  className: `cv-mode-tab ${cand.mode === "file" ? "is-active" : ""}`,
                  disabled: busy,
                  onClick: () => {
                    cand.mode = "file";
                    cand.cvText = "";
                    cand.error = null;
                    render();
                  },
                },
                t("modeFileBtn")
              ),
              el(
                "button",
                {
                  type: "button",
                  role: "tab",
                  "aria-selected": String(cand.mode === "text"),
                  className: `cv-mode-tab ${cand.mode === "text" ? "is-active" : ""}`,
                  disabled: busy,
                  onClick: () => {
                    cand.mode = "text";
                    cand.filename = "";
                    cand.fileBase64 = "";
                    cand.fileBytes = 0;
                    cand.error = null;
                    render();
                  },
                },
                t("modeTextBtn")
              )
            ),
            cand.mode === "file"
              ? el(
                  "div",
                  { className: "cv-file-row" },
                  singleInput,
                  el(
                    "button",
                    {
                      type: "button",
                      className: "cv-btn cv-btn-secondary cv-btn-sm",
                      disabled: busy,
                      onClick: () => singleInput.click(),
                    },
                    t("chooseSingleFileBtn")
                  ),
                  el(
                    "span",
                    { className: "cv-file-name" },
                    cand.filename
                      ? `${t("selectedFileLabel")}: ${cand.filename} (${formatBytes(cand.fileBytes)})`
                      : t("noFileSelected")
                  )
                )
              : el(
                  "div",
                  { className: "cv-field cv-field-flush" },
                  el("label", { className: "cv-label", for: textId }, t("pastedTextLabel")),
                  el(
                    "textarea",
                    {
                      id: textId,
                      className: "cv-textarea",
                      placeholder: t("pastedTextPlaceholder"),
                      onInput: (ev) => {
                        cand.cvText = ev.target.value;
                        cand.error = null;
                        updateBatchMeta();
                      },
                    },
                    cand.cvText
                  )
                )
          );

      return el(
        "article",
        { className: "cv-candidate-card" },
        el(
          "div",
          { className: "cv-candidate-head" },
          el("span", { className: "cv-candidate-title" }, t("candidateCardTitle", { num })),
          el(
            "button",
            {
              type: "button",
              className: "cv-btn cv-btn-danger-ghost cv-btn-sm",
              disabled: busy,
              onClick: () => {
                state.candidates.splice(idx, 1);
                state.step2Error = null;
                render();
              },
            },
            t("removeCandidateBtn")
          )
        ),
        el(
          "div",
          { className: "cv-field" },
          el("label", { className: "cv-label", for: labelId }, t("candidateLabelField")),
          el("input", {
            id: labelId,
            type: "text",
            className: "cv-input",
            placeholder: t("candidateLabelPlaceholder"),
            value: cand.label,
            onInput: (ev) => {
              cand.label = ev.target.value;
            },
          }),
          el("div", { className: "cv-help" }, t("candidateLabelHint"))
        ),
        contentBody,
        cand.error ? el("div", { className: "cv-field-error", role: "alert" }, cand.error) : null
      );
    });

    const card = el(
      "section",
      { className: "cv-card" },
      el("h2", { className: "cv-section-title" }, t("cvsSectionTitle")),
      el("p", { className: "cv-help-intro" }, t("cvsLimitsSummary")),
      dropzone,
      el(
        "div",
        { className: "cv-batch-meta" },
        el(
          "span",
          {},
          `${t("candidatesCountLabel")}: ${p("candidates", state.candidates.length)} (${state.candidates.length} / ${MAX_CANDIDATES})`
        ),
        el("span", {}, `${t("totalSizeLabel")}: `, totalSizeNode)
      ),
      state.step2Error
        ? el(
            "div",
            { className: "cv-banner cv-banner-danger", role: "alert" },
            state.step2Error
          )
        : null,
      ...candidateCards
    );

    const actions = el(
      "div",
      { className: "cv-actions-row" },
      el(
        "button",
        {
          type: "button",
          className: "cv-btn cv-btn-secondary",
          disabled: busy,
          onClick: () => {
            state.step = 1;
            render();
          },
        },
        t("backToJobBtn")
      ),
      el(
        "button",
        {
          type: "button",
          className: "cv-btn cv-btn-primary",
          disabled: busy,
          onClick: submitScreening,
        },
        state.loading
          ? el("span", { className: "cv-btn-spinner", "aria-hidden": "true" })
          : null,
        state.loading ? t("submittingBtn") : t("submitScreeningBtn")
      )
    );

    return el("div", {}, card, actions);
  }

  function recommendationText(label) {
    if (label === "recommended_for_interview") return t("recRecommended");
    if (label === "consider_with_reservations") return t("recConsider");
    return t("recNeedsReview");
  }

  function recommendationClass(label) {
    if (label === "recommended_for_interview") return "cv-rec-recommended";
    if (label === "consider_with_reservations") return "cv-rec-consider";
    return "cv-rec-review";
  }

  function languageText(code) {
    if (code === "en") return t("langEn");
    if (code === "ar") return t("langAr");
    if (code === "mixed") return t("langMixed");
    return t("langUnknown");
  }

  function criterionLabel(key) {
    if (key === "required_skills") return t("critRequiredSkills");
    if (key === "experience") return t("critExperience");
    if (key === "nice_to_have_skills") return t("critNiceToHave");
    return t("critRoleRelevance");
  }

  function statusText(status) {
    if (status === "evaluated") return t("statusEvaluated");
    if (status === "unknown") return t("statusUnknown");
    return t("statusNotApplicable");
  }

  function renderSkillPills(items, variantClass) {
    if (!items || items.length === 0) {
      return el("span", { className: "cv-help" }, t("noneItem"));
    }
    return el(
      "div",
      { className: "cv-tags-list" },
      items.map((item) => el("span", { className: `cv-tag ${variantClass || ""}` }, item))
    );
  }

  function renderConfigSummaryCard(out) {
    const weightsUsed = out.scoring_config_used || state.weights;
    const isDefaultWeights = areWeightsEqual(weightsUsed, DEFAULT_WEIGHTS);
    const thresholdDisplay =
      out.min_score_threshold === null || out.min_score_threshold === undefined
        ? t("configThresholdNone")
        : `${out.min_score_threshold} / 100`;

    let jobLevelDisplay = t("jobLevelNone");
    if (state.jobLevel && JOB_LEVEL_PRESETS[state.jobLevel]) {
      const base = t(JOB_LEVEL_PRESETS[state.jobLevel].labelKey);
      jobLevelDisplay = state.jobLevelEdited
        ? `${base} ${t("jobLevelCustomizedSuffix")}`
        : base;
    }

    return el(
      "section",
      { className: "cv-card" },
      el(
        "div",
        { className: "cv-section-head" },
        el("h2", { className: "cv-section-title" }, t("configSummaryTitle")),
        el(
          "span",
          { className: "cv-source-badge" },
          isDefaultWeights ? t("configWeightsSourceDefault") : t("configWeightsSourceCustom")
        )
      ),
      el(
        "div",
        { className: "cv-kv-grid" },
        el(
          "div",
          { className: "cv-kv-item" },
          el("div", { className: "cv-kv-label" }, t("configJobLevelLabel")),
          el("div", { className: "cv-kv-val" }, jobLevelDisplay)
        ),
        el(
          "div",
          { className: "cv-kv-item" },
          el("div", { className: "cv-kv-label" }, t("configThresholdLabel")),
          el("div", { className: "cv-kv-val" }, thresholdDisplay)
        )
      ),
      el(
        "div",
        { className: "cv-config-pills" },
        el("span", { className: "cv-tag" }, `${t("critRequiredSkills")}: ${weightsUsed.required_skills_weight}%`),
        el("span", { className: "cv-tag" }, `${t("critExperience")}: ${weightsUsed.experience_weight}%`),
        el("span", { className: "cv-tag" }, `${t("critNiceToHave")}: ${weightsUsed.nice_to_have_skills_weight}%`),
        el("span", { className: "cv-tag" }, `${t("critRoleRelevance")}: ${weightsUsed.role_relevance_weight}%`)
      )
    );
  }

  function renderCandidateDetail(entry) {
    const report = entry.report;
    const info = report.candidate_info || {};
    const expDisplay =
      report.relevant_experience_years === null || report.relevant_experience_years === undefined
        ? t("expUnknown")
        : p("years", report.relevant_experience_years);

    const breakdownKeys = [
      "required_skills",
      "experience",
      "nice_to_have_skills",
      "role_relevance",
    ];

    const breakdownRows = breakdownKeys.map((key) => {
      const c = report.score_breakdown?.[key] || {};
      return el(
        "tr",
        {},
        el("td", {}, criterionLabel(key)),
        el("td", {}, `${c.weight ?? 0}%`),
        el("td", {}, c.raw_score === null || c.raw_score === undefined ? "—" : `${c.raw_score}%`),
        el("td", {}, `${c.weighted_points ?? 0}`),
        el("td", {}, statusText(c.status)),
        el("td", {}, c.explanation || "")
      );
    });

    return el(
      "section",
      { className: "cv-card", id: "cv-candidate-detail" },
      el(
        "div",
        { className: "cv-section-head" },
        el(
          "h2",
          { className: "cv-section-title" },
          `${t("detailSectionTitle")}: ${entry.candidate_label || entry.candidate_name || entry.candidate_id}`
        ),
        el(
          "span",
          { className: `cv-rec-badge ${recommendationClass(report.recommendation?.label)}` },
          recommendationText(report.recommendation?.label)
        )
      ),
      el("p", { className: "cv-help-intro" }, t("detailDisplayOnlyNotice")),
      el(
        "div",
        { className: "cv-kv-grid" },
        el(
          "div",
          { className: "cv-kv-item" },
          el("div", { className: "cv-kv-label" }, t("fieldName")),
          el("div", { className: "cv-kv-val" }, info.name || t("notFoundValue"))
        ),
        el(
          "div",
          { className: "cv-kv-item" },
          el("div", { className: "cv-kv-label" }, t("fieldEmail")),
          el("div", { className: "cv-kv-val" }, info.email || t("notFoundValue"))
        ),
        el(
          "div",
          { className: "cv-kv-item" },
          el("div", { className: "cv-kv-label" }, t("fieldPhone")),
          el("div", { className: "cv-kv-val" }, info.phone || t("notFoundValue"))
        ),
        el(
          "div",
          { className: "cv-kv-item" },
          el("div", { className: "cv-kv-label" }, t("fieldLanguage")),
          el("div", { className: "cv-kv-val" }, languageText(report.detected_language))
        ),
        el(
          "div",
          { className: "cv-kv-item" },
          el("div", { className: "cv-kv-label" }, t("fieldExperience")),
          el("div", { className: "cv-kv-val" }, expDisplay),
          el("div", { className: "cv-help" }, t("expApproxNote"))
        )
      ),
      el(
        "div",
        { className: "cv-field" },
        el("h3", { className: "cv-label" }, t("summaryHeading")),
        el("p", {}, report.summary || "")
      ),
      renderAiSummaryBlock(report),
      el(
        "div",
        { className: "cv-field" },
        el("h3", { className: "cv-label" }, t("breakdownHeading")),
        el(
          "div",
          { className: "cv-table-wrap" },
          el(
            "table",
            { className: "cv-table" },
            el(
              "thead",
              {},
              el(
                "tr",
                {},
                el("th", {}, t("colCriterion")),
                el("th", {}, t("colWeight")),
                el("th", {}, t("colRawScore")),
                el("th", {}, t("colWeightedPts")),
                el("th", {}, t("colStatus")),
                el("th", {}, t("colExplanation"))
              )
            ),
            el("tbody", {}, breakdownRows)
          )
        )
      ),
      el(
        "div",
        { className: "cv-grid-2" },
        el(
          "div",
          { className: "cv-field" },
          el("h3", { className: "cv-label" }, t("matchedSkillsHeading")),
          renderSkillPills(report.matched_skills, "cv-tag-matched")
        ),
        el(
          "div",
          { className: "cv-field" },
          el("h3", { className: "cv-label" }, t("missingSkillsHeading")),
          renderSkillPills(report.missing_skills, "cv-tag-missing")
        ),
        el(
          "div",
          { className: "cv-field" },
          el("h3", { className: "cv-label" }, t("niceMatchedHeading")),
          renderSkillPills(report.nice_to_have_matched, "cv-tag-matched")
        ),
        el(
          "div",
          { className: "cv-field" },
          el("h3", { className: "cv-label" }, t("niceMissingHeading")),
          renderSkillPills(report.nice_to_have_missing, "")
        )
      ),
      el(
        "div",
        { className: "cv-grid-2" },
        el(
          "div",
          {},
          el("h3", { className: "cv-label" }, t("strengthsHeading")),
          el(
            "ul",
            { className: "cv-bullet-list" },
            (report.strengths || []).map((s) => el("li", {}, s))
          )
        ),
        el(
          "div",
          {},
          el("h3", { className: "cv-label" }, t("weaknessesHeading")),
          el(
            "ul",
            { className: "cv-bullet-list" },
            (report.weaknesses || []).map((w) => el("li", {}, w))
          )
        )
      )
    );
  }

  function renderStep3() {
    if (state.loading) {
      return el(
        "section",
        { className: "cv-card cv-loading-box", "aria-live": "polite" },
        el("div", { className: "cv-spinner", "aria-hidden": "true" }),
        el("strong", {}, t("loadingTitle")),
        el("p", { className: "cv-subtitle" }, t("loadingSubtitle"))
      );
    }

    if (state.apiError) {
      return el(
        "div",
        {},
        el(
          "section",
          { className: "cv-banner cv-banner-danger", role: "alert" },
          el("div", { className: "cv-banner-title" }, t("errorBannerTitle")),
          el("p", {}, state.apiError.message),
          renderTechDetails(state.apiError.technical),
          el(
            "div",
            { className: "cv-actions-row" },
            el(
              "button",
              {
                type: "button",
                className: "cv-btn cv-btn-secondary",
                onClick: () => {
                  state.step = 2;
                  render();
                },
              },
              t("backToCvsBtn")
            ),
            state.apiError.canRetry
              ? el(
                  "button",
                  {
                    type: "button",
                    className: "cv-btn cv-btn-primary",
                    disabled: state.loading || state.readingFiles,
                    onClick: submitScreening,
                  },
                  t("retryBtn")
                )
              : null
          )
        )
      );
    }

    const out = state.output;
    if (!out) return el("div", {});

    const allRanked = Array.isArray(out.ranked_candidates) ? out.ranked_candidates : [];
    const failed = Array.isArray(out.failed_candidates) ? out.failed_candidates : [];

    let filtered = allRanked.filter((entry) => {
      if (state.filterRec !== "all" && entry.recommendation?.label !== state.filterRec) {
        return false;
      }
      if (String(state.filterMinScore).trim() !== "") {
        const minS = Number(state.filterMinScore);
        if (!Number.isNaN(minS) && entry.match_score < minS) return false;
      }
      return true;
    });

    filtered = [...filtered].sort((a, b) =>
      state.sortBy === "score_asc" ? a.match_score - b.match_score : a.rank - b.rank
    );

    const selectedEntry =
      filtered.find((e) => e.candidate_id === state.selectedCandidateId) ||
      allRanked.find((e) => e.candidate_id === state.selectedCandidateId) ||
      filtered[0] ||
      allRanked[0] ||
      null;

    const advisoryBanner = el(
      "section",
      { className: "cv-banner cv-banner-advisory", role: "note" },
      el("div", { className: "cv-banner-title" }, t("advisoryTitle")),
      el("p", {}, out.human_review_notice || t("advisoryFallback"))
    );

    const statsRow = el(
      "div",
      { className: "cv-stats-row" },
      el(
        "div",
        { className: "cv-stat-box" },
        el("div", { className: "cv-stat-label" }, t("statsJobTitle")),
        el("div", { className: "cv-stat-val cv-stat-val-sm" }, out.job_title || "")
      ),
      el(
        "div",
        { className: "cv-stat-box" },
        el("div", { className: "cv-stat-label" }, t("statsSubmitted")),
        el("div", { className: "cv-stat-val" }, p("candidates", out.total_submitted ?? 0))
      ),
      el(
        "div",
        { className: "cv-stat-box" },
        el("div", { className: "cv-stat-label" }, t("statsEvaluated")),
        el("div", { className: "cv-stat-val" }, p("candidates", out.evaluated_count ?? 0))
      ),
      el(
        "div",
        { className: "cv-stat-box" },
        el("div", { className: "cv-stat-label" }, t("statsFailed")),
        el("div", { className: "cv-stat-val" }, p("candidates", out.failed_count ?? 0))
      )
    );

    const sortSelect = el(
      "select",
      {
        id: "cv-sort-select",
        className: "cv-select",
        value: state.sortBy,
        onChange: (ev) => {
          state.sortBy = ev.target.value;
          render();
        },
      },
      el("option", { value: "score_desc" }, t("sortScoreDesc")),
      el("option", { value: "score_asc" }, t("sortScoreAsc"))
    );

    const recSelect = el(
      "select",
      {
        id: "cv-filter-rec",
        className: "cv-select",
        value: state.filterRec,
        onChange: (ev) => {
          state.filterRec = ev.target.value;
          render();
        },
      },
      el("option", { value: "all" }, t("filterAll")),
      el("option", { value: "recommended_for_interview" }, t("recRecommended")),
      el("option", { value: "consider_with_reservations" }, t("recConsider")),
      el("option", { value: "needs_human_review" }, t("recNeedsReview"))
    );

    const minFilterInput = el("input", {
      id: "cv-filter-min-score",
      type: "number",
      min: "0",
      max: "100",
      className: "cv-input",
      placeholder: "0–100",
      value: state.filterMinScore,
      onChange: (ev) => {
        state.filterMinScore = ev.target.value;
        render();
      },
    });

    const tableRows = filtered.map((entry) => {
      const rep = entry.report || {};
      const matchedCount = Array.isArray(rep.matched_skills) ? rep.matched_skills.length : 0;
      const missingCount = Array.isArray(rep.missing_skills) ? rep.missing_skills.length : 0;
      const isSelected = selectedEntry && selectedEntry.candidate_id === entry.candidate_id;
      const recLabel = entry.recommendation?.label;
      const displayName = entry.candidate_label || entry.candidate_name || entry.candidate_id;

      return el(
        "tr",
        { className: isSelected ? "is-selected" : "" },
        el("td", {}, `#${entry.rank}`),
        el("td", {}, displayName),
        el(
          "td",
          { className: "cv-score-cell" },
          el("div", { className: "cv-score-num" }, `${entry.match_score} / 100`),
          el(
            "div",
            { className: "cv-score-bar-track", "aria-hidden": "true" },
            el("div", {
              className: "cv-score-bar-fill",
              style: { width: `${Math.min(100, Math.max(0, Number(entry.match_score) || 0))}%` },
            })
          )
        ),
        el(
          "td",
          {},
          el(
            "span",
            { className: `cv-rec-badge ${recommendationClass(recLabel)}` },
            recommendationText(recLabel)
          )
        ),
        el("td", {}, `${p("skills", matchedCount)} / ${p("skills", missingCount)}`),
        el(
          "td",
          {},
          el(
            "button",
            {
              type: "button",
              className: `cv-btn cv-btn-sm ${isSelected ? "cv-btn-primary" : "cv-btn-secondary"}`,
              onClick: () => {
                state.selectedCandidateId = entry.candidate_id;
                render();
              },
            },
            isSelected ? t("viewingBtn") : t("viewDetailsBtn")
          )
        )
      );
    });

    const rankedCard = el(
      "section",
      { className: "cv-card" },
      el("h2", { className: "cv-section-title" }, t("rankedSectionTitle")),
      el(
        "div",
        { className: "cv-controls-bar" },
        el(
          "div",
          { className: "cv-control-item" },
          el("label", { className: "cv-label", for: "cv-sort-select" }, t("sortLabel")),
          sortSelect
        ),
        el(
          "div",
          { className: "cv-control-item" },
          el("label", { className: "cv-label", for: "cv-filter-rec" }, t("filterRecLabel")),
          recSelect
        ),
        el(
          "div",
          { className: "cv-control-item" },
          el("label", { className: "cv-label", for: "cv-filter-min-score" }, t("filterMinScoreLabel")),
          minFilterInput
        )
      ),
      filtered.length === 0
        ? el("p", { className: "cv-help" }, t("noMatchingFilter"))
        : el(
            "div",
            { className: "cv-table-wrap" },
            el(
              "table",
              { className: "cv-table" },
              el(
                "thead",
                {},
                el(
                  "tr",
                  {},
                  el("th", {}, t("colRank")),
                  el("th", {}, t("colCandidate")),
                  el("th", {}, t("colScore")),
                  el("th", {}, t("colRecommendation")),
                  el("th", {}, t("colSkillsCount")),
                  el("th", {}, t("colAction"))
                )
              ),
              el("tbody", {}, tableRows)
            )
          )
    );

    const failedCard =
      failed.length > 0
        ? el(
            "section",
            { className: "cv-card" },
            el("h2", { className: "cv-section-title" }, t("failedSectionTitle")),
            el(
              "div",
              { className: "cv-table-wrap" },
              el(
                "table",
                { className: "cv-table" },
                el(
                  "thead",
                  {},
                  el(
                    "tr",
                    {},
                    el("th", {}, t("colLabel")),
                    el("th", {}, t("colFilename")),
                    el("th", {}, t("colReason"))
                  )
                ),
                el(
                  "tbody",
                  {},
                  failed.map((f) => {
                    const target = f.cv_filename || f.candidate_label || f.candidate_id;
                    const friendly = friendlyErrorMessage(f.reason || "", target);
                    return el(
                      "tr",
                      {},
                      el("td", {}, f.candidate_label || f.candidate_id || "—"),
                      el("td", {}, f.cv_filename || "—"),
                      el(
                        "td",
                        {},
                        el("div", {}, friendly),
                        renderTechDetails(f.reason)
                      )
                    );
                  })
                )
              )
            )
          )
        : null;

    const footerActions = el(
      "div",
      { className: "cv-actions-row" },
      el(
        "button",
        {
          type: "button",
          className: "cv-btn cv-btn-secondary",
          onClick: () => {
            state.step = 2;
            render();
          },
        },
        t("backToCvsBtn")
      ),
      el(
        "button",
        {
          type: "button",
          className: "cv-btn cv-btn-primary",
          onClick: () => {
            state = createFreshState(state.lang);
            render();
          },
        },
        t("newScreeningBtn")
      )
    );

    return el(
      "div",
      {},
      advisoryBanner,
      statsRow,
      renderConfigSummaryCard(out),
      rankedCard,
      selectedEntry ? renderCandidateDetail(selectedEntry) : null,
      failedCard,
      footerActions
    );
  }

  function render() {
    const isRtl = state.lang === "ar";
    const busy = state.loading || state.readingFiles;
    const canGoStep3 = Boolean(state.output || state.apiError || state.loading);

    const workspace = el(
      "div",
      {
        className: "cv-role-workspace",
        dir: isRtl ? "rtl" : "ltr",
        lang: state.lang,
      },
      el(
        "header",
        { className: "cv-topbar" },
        el(
          "div",
          {},
          el("h1", { className: "cv-title" }, t("pageTitle")),
          el("p", { className: "cv-subtitle" }, t("pageSubtitle"))
        ),
        el(
          "div",
          { className: "cv-toolbar-actions" },
          el(
            "button",
            {
              type: "button",
              className: "cv-btn cv-btn-secondary cv-btn-sm",
              "aria-label": t("langToggleAria"),
              onClick: () => {
                state.lang = state.lang === "en" ? "ar" : "en";
                saveLang(state.lang);
                render();
              },
            },
            t("langToggleLabel")
          ),
          (clearBtnEl = el(
            "button",
            {
              type: "button",
              className: "cv-btn cv-btn-danger-ghost cv-btn-sm",
              disabled: isStatePristine() && !busy,
              onClick: () => {
                if (activeAbortController) {
                  activeAbortController.cvCleared = true;
                  activeAbortController.abort();
                  activeAbortController = null;
                }
                state = createFreshState(state.lang);
                render();
              },
            },
            t("clearAllBtn")
          ))
        )
      ),
      el("div", { className: "cv-banner", role: "note" }, t("privacyNotice")),
      el(
        "nav",
        { className: "cv-stepper", "aria-label": t("stepperAria") },
        el(
          "button",
          {
            type: "button",
            className: `cv-step-btn ${state.step === 1 ? "is-active" : state.step > 1 ? "is-done" : ""}`,
            disabled: busy,
            "aria-current": state.step === 1 ? "step" : undefined,
            onClick: () => {
              if (busy) return;
              state.step = 1;
              render();
            },
          },
          t("step1Short")
        ),
        el(
          "button",
          {
            type: "button",
            className: `cv-step-btn ${state.step === 2 ? "is-active" : state.step > 2 ? "is-done" : ""}`,
            disabled: busy,
            "aria-current": state.step === 2 ? "step" : undefined,
            onClick: () => {
              if (busy) return;
              if (state.step === 1 && !validateStep1()) {
                render();
                return;
              }
              state.step = 2;
              render();
            },
          },
          t("step2Short")
        ),
        el(
          "button",
          {
            type: "button",
            className: `cv-step-btn ${state.step === 3 ? "is-active" : ""}`,
            disabled: busy || !canGoStep3,
            "aria-current": state.step === 3 ? "step" : undefined,
            onClick: () => {
              if (!busy && canGoStep3) {
                state.step = 3;
                render();
              }
            },
          },
          t("step3Short")
        )
      ),
      state.step === 1 ? renderStep1() : state.step === 2 ? renderStep2() : renderStep3()
    );

    outlet.replaceChildren(workspace);
  }

  render();
}
