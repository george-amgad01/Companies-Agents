/* Customer Complaints (Agent 03) dedicated frontend page.
   Pure vanilla DOM construction using createElement + textContent only
   (no innerHTML or insertAdjacentHTML), zero console calls, and in-memory
   session state only (language choice alone may use localStorage). */

import "./styles.css";
import {
  ALLOWED_CHANNELS,
  ALLOWED_TRANSITIONS,
  FORBIDDEN_APPROVER_IDS,
  SCHEMA_LIMITS,
  SESSION_CATEGORIES,
  SESSION_PRIORITIES,
  SESSION_STATUSES,
  submitAgent03Task,
} from "./api.js";
import { TRANSLATIONS } from "./translations.js";

const LANG_STORAGE_KEY = "cc_agent_03_lang";
const FONT_LINK_ID = "cc-ibm-plex-arabic-font";
const FONT_STYLESHEET_URL =
  "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&display=swap";

function loadSavedLanguage() {
  try {
    const saved = window.localStorage.getItem(LANG_STORAGE_KEY);
    return saved === "ar" ? "ar" : "en";
  } catch (_err) {
    return "en";
  }
}

function saveLanguage(lang) {
  try {
    window.localStorage.setItem(LANG_STORAGE_KEY, lang);
  } catch (_err) {
    // Ignore storage failures when storage is disabled.
  }
}

function ensureFontLoaded() {
  if (document.getElementById(FONT_LINK_ID)) return;
  const link = document.createElement("link");
  link.id = FONT_LINK_ID;
  link.rel = "stylesheet";
  link.href = FONT_STYLESHEET_URL;
  document.head.appendChild(link);
}

function el(tag, options = {}, children = []) {
  const node = document.createElement(tag);
  if (options.className) node.className = options.className;
  if (options.id) node.id = options.id;
  if (options.type) node.type = options.type;
  if (options.text !== undefined) node.textContent = String(options.text);
  if (options.attrs) {
    Object.entries(options.attrs).forEach(([k, v]) => {
      if (v !== undefined && v !== null) node.setAttribute(k, String(v));
    });
  }
  const childList = Array.isArray(children) ? children : [children];
  childList.forEach((child) => {
    if (child === null || child === undefined) return;
    if (typeof child === "string") {
      node.appendChild(document.createTextNode(child));
    } else {
      node.appendChild(child);
    }
  });
  return node;
}

function isValidIsoDate(value) {
  const trimmed = value.trim();
  const match = trimmed.match(
    /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})?)?$/
  );
  if (!match) return false;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  if (month < 1 || month > 12 || day < 1 || day > 31) return false;
  const check = new Date(Date.UTC(year, month - 1, day));
  if (
    check.getUTCFullYear() !== year ||
    check.getUTCMonth() !== month - 1 ||
    check.getUTCDate() !== day
  ) {
    return false;
  }
  if (match[4] !== undefined) {
    const hour = Number(match[4]);
    const minute = Number(match[5]);
    const second = match[6] !== undefined ? Number(match[6]) : 0;
    if (hour > 23 || minute > 59 || second > 59) return false;
  }
  return true;
}

function labelFrom(map, key) {
  if (!key) return "";
  return map && Object.prototype.hasOwnProperty.call(map, key) ? map[key] : key;
}

export async function renderCustomerComplaintsPage(outlet) {
  ensureFontLoaded();

  const state = {
    lang: loadSavedLanguage(),
    sessionComplaints: [],
    selectedComplaintId: null,
    filters: {
      status: "",
      priority: "",
      category: "",
    },
    busy: false,
    feedbackBanner: null, // { kind: "error"|"success"|"info", title, message, rawDetails?, retryFn? }
  };

  function getT() {
    return TRANSLATIONS[state.lang] || TRANSLATIONS.en;
  }

  function getSelectedComplaint() {
    if (!state.selectedComplaintId) return null;
    return (
      state.sessionComplaints.find(
        (c) => c.complaint_id === state.selectedComplaintId
      ) || null
    );
  }

  function upsertSessionComplaint(output) {
    const idx = state.sessionComplaints.findIndex(
      (c) => c.complaint_id === output.complaint_id
    );
    if (idx >= 0) {
      state.sessionComplaints[idx] = output;
    } else {
      state.sessionComplaints.unshift(output);
    }
    state.selectedComplaintId = output.complaint_id;
  }

  function snapshotFormInputs(root) {
    if (!root) return null;
    const readVal = (id) => {
      const node = root.querySelector(`#${id}`);
      return node ? node.value : "";
    };
    return {
      channel: readVal("cc-channel") || "web",
      subject: readVal("cc-subject"),
      message: readVal("cc-message"),
      customer_name: readVal("cc-customer-name"),
      customer_contact: readVal("cc-customer-contact"),
      date: readVal("cc-date"),
      target_status: readVal("cc-target-status"),
      actor: readVal("cc-actor"),
      transition_note: readVal("cc-transition-note"),
      approved_by: readVal("cc-approved-by"),
      decision: readVal("cc-decision") || "approved",
      approval_note: readVal("cc-approval-note"),
    };
  }

  function restoreFormInputs(root, draft) {
    if (!root || !draft) return;
    const setVal = (id, val) => {
      const node = root.querySelector(`#${id}`);
      if (node && val !== undefined && val !== null && val !== "") {
        node.value = val;
      }
    };
    setVal("cc-channel", draft.channel);
    setVal("cc-subject", draft.subject);
    setVal("cc-message", draft.message);
    setVal("cc-customer-name", draft.customer_name);
    setVal("cc-customer-contact", draft.customer_contact);
    setVal("cc-date", draft.date);
    setVal("cc-target-status", draft.target_status);
    setVal("cc-actor", draft.actor);
    setVal("cc-transition-note", draft.transition_note);
    setVal("cc-approved-by", draft.approved_by);
    setVal("cc-decision", draft.decision);
    setVal("cc-approval-note", draft.approval_note);
  }

  function buildBanner(t) {
    if (!state.feedbackBanner) return null;
    const fb = state.feedbackBanner;
    const kindClass =
      fb.kind === "error"
        ? "cc-banner cc-banner--error"
        : fb.kind === "success"
          ? "cc-banner cc-banner--success"
          : "cc-banner";

    const children = [
      el("div", { className: "cc-banner-title", text: fb.title }),
      el("div", { text: fb.message }),
    ];

    if (fb.kind === "error" && fb.retryFn) {
      const retryBtn = el("button", {
        type: "button",
        className: "cc-btn cc-btn--secondary",
        text: t.retryBtn,
      });
      retryBtn.disabled = state.busy;
      retryBtn.addEventListener("click", () => {
        if (!state.busy) fb.retryFn();
      });
      children.push(el("div", { className: "cc-banner-actions" }, [retryBtn]));
    }

    if (fb.rawDetails) {
      const details = el("details", { className: "cc-tech-details" }, [
        el("summary", { text: t.technicalDetailsToggle }),
        el("pre", { className: "cc-tech-pre", text: fb.rawDetails }),
      ]);
      children.push(details);
    }

    return el(
      "div",
      {
        className: kindClass,
        attrs: {
          role: fb.kind === "error" ? "alert" : "status",
          "aria-live": "polite",
        },
      },
      children
    );
  }

  function buildNewComplaintSection(t, preservedDraft) {
    const channelSelect = el(
      "select",
      { id: "cc-channel", className: "cc-select", attrs: { name: "channel" } },
      ALLOWED_CHANNELS.map((ch) =>
        el("option", {
          attrs: { value: ch },
          text: labelFrom(t.channels, ch),
        })
      )
    );
    channelSelect.value =
      preservedDraft && preservedDraft.channel ? preservedDraft.channel : "web";

    const subjectInput = el("input", {
      id: "cc-subject",
      type: "text",
      className: "cc-input",
      attrs: {
        name: "subject",
        placeholder: t.subjectPlaceholder,
        "aria-describedby": "cc-subject-error",
      },
    });
    const subjectError = el("div", {
      id: "cc-subject-error",
      className: "cc-field-error",
      attrs: { "aria-live": "polite" },
    });

    const messageInput = el("textarea", {
      id: "cc-message",
      className: "cc-textarea",
      attrs: {
        name: "message",
        required: "required",
        placeholder: t.messagePlaceholder,
        "aria-describedby": "cc-message-counter cc-message-error",
      },
    });
    const counterNode = el("div", {
      id: "cc-message-counter",
      className: "cc-field-meta",
      text: t.formatCharCounter(0, SCHEMA_LIMITS.message),
    });
    const messageError = el("div", {
      id: "cc-message-error",
      className: "cc-field-error",
      attrs: { "aria-live": "polite" },
    });

    function updateMessageCounter() {
      const len = messageInput.value.length;
      counterNode.textContent = t.formatCharCounter(len, SCHEMA_LIMITS.message);
      counterNode.classList.toggle(
        "cc-field-meta--over",
        len > SCHEMA_LIMITS.message
      );
    }
    messageInput.addEventListener("input", updateMessageCounter);

    const nameInput = el("input", {
      id: "cc-customer-name",
      type: "text",
      className: "cc-input",
      attrs: {
        name: "customer_name",
        autocomplete: "off",
        placeholder: t.customerNamePlaceholder,
        "aria-describedby": "cc-name-error",
      },
    });
    const nameError = el("div", {
      id: "cc-name-error",
      className: "cc-field-error",
      attrs: { "aria-live": "polite" },
    });

    const contactInput = el("input", {
      id: "cc-customer-contact",
      type: "text",
      className: "cc-input",
      attrs: {
        name: "customer_contact",
        autocomplete: "off",
        placeholder: t.customerContactPlaceholder,
        "aria-describedby": "cc-contact-error",
      },
    });
    const contactError = el("div", {
      id: "cc-contact-error",
      className: "cc-field-error",
      attrs: { "aria-live": "polite" },
    });

    const dateInput = el("input", {
      id: "cc-date",
      type: "text",
      className: "cc-input",
      attrs: {
        name: "date",
        placeholder: t.datePlaceholder,
        "aria-describedby": "cc-date-error",
      },
    });
    const dateError = el("div", {
      id: "cc-date-error",
      className: "cc-field-error",
      attrs: { "aria-live": "polite" },
    });
    const llmCheckbox = el("input", {
      id: "cc-use-llm",
      type: "checkbox",
      attrs: { name: "use_llm" },
    });
    const llmLabel = el("label", {
      className: "cc-checkbox-label",
      attrs: { for: "cc-use-llm" },
      text: "Use AI assist (summary and draft reply, advisory only)",
    });

    const submitBtn = el("button", {
      type: "submit",
      className: "cc-btn",
      text: state.busy ? t.submittingBtn : t.submitComplaintBtn,
    });
    submitBtn.disabled = state.busy;

    function clearInlineValidation() {
      [
        [subjectInput, subjectError],
        [messageInput, messageError],
        [nameInput, nameError],
        [contactInput, contactError],
        [dateInput, dateError],
      ].forEach(([inputNode, errNode]) => {
        inputNode.removeAttribute("aria-invalid");
        errNode.textContent = "";
      });
    }

    function validateComplaintForm() {
      clearInlineValidation();
      let valid = true;
      let firstInvalid = null;

      const markInvalid = (inputNode, errNode, errText) => {
        inputNode.setAttribute("aria-invalid", "true");
        errNode.textContent = errText;
        if (!firstInvalid) firstInvalid = inputNode;
        valid = false;
      };

      const trimmedSubject = subjectInput.value.trim();
      if (trimmedSubject.length > SCHEMA_LIMITS.subject) {
        markInvalid(subjectInput, subjectError, t.errSubjectTooLong);
      }

      const trimmedMsg = messageInput.value.trim();
      if (!trimmedMsg) {
        markInvalid(messageInput, messageError, t.errMessageRequired);
      } else if (trimmedMsg.length > SCHEMA_LIMITS.message) {
        markInvalid(messageInput, messageError, t.errMessageTooLong);
      }

      const trimmedName = nameInput.value.trim();
      if (trimmedName.length > SCHEMA_LIMITS.customer_name) {
        markInvalid(nameInput, nameError, t.errNameTooLong);
      }

      const trimmedContact = contactInput.value.trim();
      if (trimmedContact.length > SCHEMA_LIMITS.customer_contact) {
        markInvalid(contactInput, contactError, t.errContactTooLong);
      }

      const trimmedDate = dateInput.value.trim();
      if (trimmedDate && !isValidIsoDate(trimmedDate)) {
        markInvalid(dateInput, dateError, t.errDateInvalid);
      }

      if (!valid && firstInvalid) firstInvalid.focus();
      return valid;
    }

    async function performSubmit() {
      if (!validateComplaintForm()) {
        state.feedbackBanner = {
          kind: "error",
          title: t.errorBannerTitle,
          message: t.validationSummary,
        };
        render(snapshotFormInputs(outlet.querySelector(".cc-page")));
        return;
      }

      const payload = {
        action: "submit",
        channel: channelSelect.value,
        subject: subjectInput.value.trim(),
        message: messageInput.value.trim(),
      };
      if (nameInput.value.trim()) payload.customer_name = nameInput.value.trim();
      if (contactInput.value.trim()) {
        payload.customer_contact = contactInput.value.trim();
      }
      if (dateInput.value.trim()) payload.date = dateInput.value.trim();
      if (llmCheckbox.checked) payload.use_llm = true;

      state.busy = true;
      state.feedbackBanner = null;
      submitBtn.disabled = true;
      submitBtn.textContent = t.submittingBtn;

      let draftToRestore = null;
      try {
        const output = await submitAgent03Task(payload);
        // Clear sensitive inputs immediately after request completes.
        channelSelect.value = "web";
        subjectInput.value = "";
        messageInput.value = "";
        nameInput.value = "";
        contactInput.value = "";
        dateInput.value = "";
        updateMessageCounter();

        upsertSessionComplaint(output);
        state.feedbackBanner = {
          kind: "success",
          title: t.successSubmitBanner,
          message: `${t.fieldComplaintId}: ${output.complaint_id}`,
        };
      } catch (err) {
        const errorKey = err && err.errorKey ? err.errorKey : "unknown";
        const friendly =
          t.friendlyErrors[errorKey] || t.friendlyErrors.unknown;
        state.feedbackBanner = {
          kind: "error",
          title: t.errorBannerTitle,
          message: friendly,
          rawDetails: err && err.rawMessage ? err.rawMessage : "",
          retryFn: () => performSubmit(),
        };
        draftToRestore = snapshotFormInputs(outlet.querySelector(".cc-page"));
      } finally {
        state.busy = false;
      }
      render(draftToRestore);
    }

    const form = el("form", { className: "cc-form", attrs: { novalidate: "novalidate" } }, [
      el("div", { className: "cc-notice-inline" }, [
        el("strong", { text: t.fakeDataNotice }),
        el("span", { text: t.freeTextPrivacyHint }),
      ]),
      el("div", { className: "cc-field-row" }, [
        el("div", { className: "cc-field" }, [
          el("label", {
            className: "cc-label",
            attrs: { for: "cc-channel" },
            text: t.channelLabel,
          }),
          channelSelect,
        ]),
        el("div", { className: "cc-field" }, [
          el("label", {
            className: "cc-label",
            attrs: { for: "cc-date" },
            text: t.dateLabel,
          }),
          dateInput,
          dateError,
        ]),
      ]),
      el("div", { className: "cc-field" }, [
        el("label", {
          className: "cc-label",
          attrs: { for: "cc-subject" },
          text: t.subjectLabel,
        }),
        subjectInput,
        subjectError,
      ]),
      el("div", { className: "cc-field" }, [
        el("label", {
          className: "cc-label",
          attrs: { for: "cc-message" },
          text: t.messageLabel,
        }),
        messageInput,
        counterNode,
        messageError,
      ]),
      el("div", { className: "cc-field-row" }, [
        el("div", { className: "cc-field" }, [
          el("label", {
            className: "cc-label",
            attrs: { for: "cc-customer-name" },
            text: t.customerNameLabel,
          }),
          nameInput,
          nameError,
        ]),
        el("div", { className: "cc-field" }, [
          el("label", {
            className: "cc-label",
            attrs: { for: "cc-customer-contact" },
            text: t.customerContactLabel,
          }),
          contactInput,
          contactError,
        ]),
      ]),
      el("div", { className: "cc-field" }, [llmCheckbox, llmLabel]),
      el("div", {}, [submitBtn]),
    ]);

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!state.busy) performSubmit();
    });

    const section = el("section", { className: "cc-panel" }, [
      el("h2", { className: "cc-panel-title", text: t.newComplaintTitle }),
      form,
    ]);

    // Update counter once restored draft values are applied.
    queueMicrotask(updateMessageCounter);
    return section;
  }

  function buildKvCard(label, valueText, reasonText = "", badgeClass = "") {
    const valueNode = badgeClass
      ? el("span", { className: `cc-badge ${badgeClass}`, text: valueText })
      : el("span", { text: valueText });

    const children = [
      el("div", { className: "cc-kv-label", text: label }),
      el("div", { className: "cc-kv-value" }, [valueNode]),
    ];
    if (reasonText) {
      children.push(el("div", { className: "cc-reason-text", text: reasonText }));
    }
    return el("div", { className: "cc-kv-item" }, children);
  }

  function buildResultSection(t) {
    const selected = getSelectedComplaint();
    if (!selected) {
      return el("section", { className: "cc-panel" }, [
        el("h2", { className: "cc-panel-title", text: t.resultTitle }),
        el("p", { className: "cc-empty", text: t.noResultSelected }),
      ]);
    }

    const kvGrid = el("div", { className: "cc-kv-grid" }, [
      el("div", { className: "cc-kv-item" }, [
        el("div", { className: "cc-kv-label", text: t.fieldComplaintId }),
        el("div", {
          className: "cc-kv-value cc-mono",
          text: selected.complaint_id,
        }),
      ]),
      buildKvCard(
        t.fieldStatus,
        labelFrom(t.statuses, selected.status),
        "",
        `cc-badge--${selected.status}`
      ),
      buildKvCard(
        t.fieldCategory,
        labelFrom(t.categories, selected.category),
        selected.category_reason || ""
      ),
      buildKvCard(
        t.fieldPriority,
        labelFrom(t.priorities, selected.priority),
        selected.priority_reason || "",
        `cc-badge--${selected.priority}`
      ),
      buildKvCard(
        t.fieldDepartment,
        labelFrom(t.departments, selected.department),
        selected.department_reason || ""
      ),
      buildKvCard(
        t.fieldLanguage,
        labelFrom(t.languages, selected.language_detected)
      ),
      buildKvCard(t.fieldChannel, labelFrom(t.channels, selected.channel)),
      buildKvCard(
        t.fieldReceivedDate,
        selected.received_date || t.notProvided
      ),
      buildKvCard(
        t.fieldEscalation,
        selected.escalation_required
          ? `${t.yesFlag} — ${t.escalationRequiredText}`
          : `${t.noFlag} — ${t.escalationNotRequiredText}`,
        selected.escalation_reason || "",
        selected.escalation_required ? "cc-badge--warning" : ""
      ),
      buildKvCard(
        t.fieldHumanReview,
        selected.needs_human_review
          ? `${t.yesFlag} — ${t.humanReviewRequiredText}`
          : `${t.noFlag} — ${t.humanReviewStandardText}`,
        "",
        selected.needs_human_review ? "cc-badge--warning" : ""
      ),
      buildKvCard(
        t.fieldAbusive,
        selected.abusive_language_detected
          ? `${t.yesFlag} — ${t.abusiveDetectedText}`
          : `${t.noFlag} — ${t.abusiveNotDetectedText}`,
        "",
        selected.abusive_language_detected ? "cc-badge--danger" : ""
      ),
      buildKvCard(
        t.fieldDuplicate,
        selected.duplicate_hint || t.noneLabel,
        "",
        selected.duplicate_hint ? "cc-badge--warning" : ""
      ),
      buildKvCard(
        t.fieldSource,
        selected.analysis_source === "deterministic_rules"
          ? t.sourceDeterministic
          : selected.analysis_source || t.sourceDeterministic
      ),
    ]);

    const nextActionBox = el("div", { className: "cc-notice-inline" }, [
      el("strong", { text: t.fieldSuggestedAction }),
      el("span", { text: selected.suggested_next_action || "" }),
    ]);
    let aiBox = null;
    if (selected.llm_status === "used" && selected.ai_summary) {
      aiBox = el("div", { className: "cc-notice-inline" }, [
        el("strong", { text: "AI summary" }),
        el("span", { text: selected.ai_summary }),
        el("strong", { text: "AI draft reply" }),
        el("span", { text: selected.ai_draft_reply || "" }),
        el("em", { text: selected.ai_advisory_notice || "" }),
      ]);
    }

    const contentNodes = [
      el("h2", { className: "cc-panel-title", text: t.resultTitle }),
      kvGrid,
      nextActionBox,
    ];
    if (aiBox) contentNodes.push(aiBox);


    if (selected.approval_record) {
      const rec = selected.approval_record;
      const approvalGrid = el("div", { className: "cc-kv-grid" }, [
        buildKvCard(
          t.fieldDecision,
          labelFrom(t.decisions, rec.status || rec.decision),
          "",
          `cc-badge--${rec.status || "pending"}`
        ),
        buildKvCard(t.fieldApprovedBy, rec.approved_by || t.notProvided),
        buildKvCard(t.fieldRecordedAt, rec.recorded_at || t.notProvided),
        buildKvCard(t.fieldNote, rec.note || t.noneLabel),
      ]);
      contentNodes.push(
        el("h3", {
          className: "cc-subsection-title",
          text: t.fieldApprovalRecord,
        }),
        approvalGrid
      );
    }

    const timelineItems = (selected.status_history || []).map((entry) => {
      const itemChildren = [
        el("div", { className: "cc-timeline-head" }, [
          el("span", {
            className: `cc-badge cc-badge--${entry.status}`,
            text: labelFrom(t.statuses, entry.status),
          }),
          el("span", {
            className: "cc-timeline-meta",
            text: `${entry.at} · ${t.timelineByPrefix} ${entry.by}`,
          }),
        ]),
      ];
      if (entry.note) {
        itemChildren.push(
          el("div", { className: "cc-timeline-note", text: entry.note })
        );
      }
      return el("li", { className: "cc-timeline-item" }, itemChildren);
    });

    contentNodes.push(
      el("h3", { className: "cc-subsection-title", text: t.timelineTitle }),
      el("ol", { className: "cc-timeline" }, timelineItems)
    );

    return el("section", { className: "cc-panel" }, contentNodes);
  }

  function buildActionsSection(t) {
    const selected = getSelectedComplaint();
    if (!selected) {
      return el("section", { className: "cc-panel" }, [
        el("h2", { className: "cc-panel-title", text: t.actionsTitle }),
        el("p", { className: "cc-empty", text: t.selectComplaintPrompt }),
      ]);
    }

    const allowedNext = ALLOWED_TRANSITIONS[selected.status] || [];

    // --- Change Status card ---
    const transitionCardChildren = [el("h3", { text: t.transitionTitle })];
    if (selected.status === "pending_approval") {
      transitionCardChildren.push(
        el("p", { className: "cc-empty", text: t.pendingApprovalBlockHint })
      );
    } else if (allowedNext.length === 0) {
      transitionCardChildren.push(
        el("p", {
          className: "cc-empty",
          text:
            selected.status === "closed"
              ? t.terminalClosedHint
              : t.noTransitionsAvailable,
        })
      );
    } else {
      const targetSelect = el(
        "select",
        {
          id: "cc-target-status",
          className: "cc-select",
          attrs: { name: "target_status", "aria-describedby": "cc-target-error" },
        },
        allowedNext.map((st) =>
          el("option", {
            attrs: { value: st },
            text: labelFrom(t.statuses, st),
          })
        )
      );
      const targetError = el("div", {
        id: "cc-target-error",
        className: "cc-field-error",
      });

      const actorInput = el("input", {
        id: "cc-actor",
        type: "text",
        className: "cc-input",
        attrs: {
          name: "actor",
          placeholder: t.actorPlaceholder,
          "aria-describedby": "cc-actor-warn cc-actor-error",
        },
      });
      const actorWarn = el("div", {
        id: "cc-actor-warn",
        className: "cc-field-warning",
        text: t.identityAuthWarning,
      });
      const actorError = el("div", {
        id: "cc-actor-error",
        className: "cc-field-error",
        attrs: { "aria-live": "polite" },
      });

      const transNoteInput = el("textarea", {
        id: "cc-transition-note",
        className: "cc-textarea",
        attrs: {
          name: "note",
          placeholder: t.notePlaceholder,
          "aria-describedby": "cc-trans-note-warn cc-trans-note-error",
        },
      });
      const transNoteWarn = el("div", {
        id: "cc-trans-note-warn",
        className: "cc-field-warning",
        text: t.noteAuditWarning,
      });
      const transNoteError = el("div", {
        id: "cc-trans-note-error",
        className: "cc-field-error",
        attrs: { "aria-live": "polite" },
      });

      const applyBtn = el("button", {
        type: "submit",
        className: "cc-btn",
        text: t.applyTransitionBtn,
      });
      applyBtn.disabled = state.busy;

      async function runTransition(payloadOverride) {
        actorInput.removeAttribute("aria-invalid");
        transNoteInput.removeAttribute("aria-invalid");
        targetSelect.removeAttribute("aria-invalid");
        actorError.textContent = "";
        transNoteError.textContent = "";
        targetError.textContent = "";

        let payload = payloadOverride;
        if (!payload) {
          let valid = true;
          const nextStatus = targetSelect.value;
          if (!allowedNext.includes(nextStatus)) {
            targetSelect.setAttribute("aria-invalid", "true");
            targetError.textContent = t.errTargetStatusRequired;
            valid = false;
          }
          const trimmedActor = actorInput.value.trim();
          if (trimmedActor.length > SCHEMA_LIMITS.actor) {
            actorInput.setAttribute("aria-invalid", "true");
            actorError.textContent = t.errActorTooLong;
            valid = false;
          }
          const trimmedNote = transNoteInput.value.trim();
          if (trimmedNote.length > SCHEMA_LIMITS.note) {
            transNoteInput.setAttribute("aria-invalid", "true");
            transNoteError.textContent = t.errNoteTooLong;
            valid = false;
          }
          if (!valid) return;

          payload = {
            action: "transition_status",
            complaint_id: selected.complaint_id,
            target_status: nextStatus,
          };
          if (trimmedActor) payload.actor = trimmedActor;
          if (trimmedNote) payload.note = trimmedNote;
        }

        state.busy = true;
        state.feedbackBanner = null;
        applyBtn.disabled = true;
        let draftToRestore = null;
        try {
          const output = await submitAgent03Task(payload);
          upsertSessionComplaint(output);
          state.feedbackBanner = {
            kind: "success",
            title: t.successTransitionBanner,
            message: `${output.complaint_id} -> ${labelFrom(
              t.statuses,
              output.status
            )}`,
          };
        } catch (err) {
          const errorKey = err && err.errorKey ? err.errorKey : "unknown";
          state.feedbackBanner = {
            kind: "error",
            title: t.errorBannerTitle,
            message: t.friendlyErrors[errorKey] || t.friendlyErrors.unknown,
            rawDetails: err && err.rawMessage ? err.rawMessage : "",
            retryFn: () => runTransition(payload),
          };
          draftToRestore = snapshotFormInputs(outlet.querySelector(".cc-page"));
        } finally {
          state.busy = false;
        }
        render(draftToRestore);
      }

      const transForm = el("form", { className: "cc-form", attrs: { novalidate: "novalidate" } }, [
        el("div", { className: "cc-field" }, [
          el("label", {
            className: "cc-label",
            attrs: { for: "cc-target-status" },
            text: t.targetStatusLabel,
          }),
          targetSelect,
          targetError,
        ]),
        el("div", { className: "cc-field" }, [
          el("label", {
            className: "cc-label",
            attrs: { for: "cc-actor" },
            text: t.actorLabel,
          }),
          actorInput,
          actorWarn,
          actorError,
        ]),
        el("div", { className: "cc-field" }, [
          el("label", {
            className: "cc-label",
            attrs: { for: "cc-transition-note" },
            text: t.transitionNoteLabel,
          }),
          transNoteInput,
          transNoteWarn,
          transNoteError,
        ]),
        el("div", {}, [applyBtn]),
      ]);
      transForm.addEventListener("submit", (event) => {
        event.preventDefault();
        if (!state.busy) runTransition(null);
      });
      transitionCardChildren.push(transForm);
    }

    // --- Record Approval card ---
    const approvalCardChildren = [el("h3", { text: t.approvalTitle })];
    if (selected.status !== "pending_approval") {
      approvalCardChildren.push(
        el("p", { className: "cc-empty", text: t.approvalOnlyPendingHint })
      );
    } else {
      const approvedByInput = el("input", {
        id: "cc-approved-by",
        type: "text",
        className: "cc-input",
        attrs: {
          name: "approved_by",
          required: "required",
          placeholder: t.approvedByPlaceholder,
          "aria-describedby": "cc-approved-by-warn cc-approved-by-error",
        },
      });
      const approvedByWarn = el("div", {
        id: "cc-approved-by-warn",
        className: "cc-field-warning",
        text: t.identityAuthWarning,
      });
      const approvedByError = el("div", {
        id: "cc-approved-by-error",
        className: "cc-field-error",
        attrs: { "aria-live": "polite" },
      });

      const decisionSelect = el(
        "select",
        {
          id: "cc-decision",
          className: "cc-select",
          attrs: { name: "decision" },
        },
        [
          el("option", {
            attrs: { value: "approved" },
            text: t.decisions.approved,
          }),
          el("option", {
            attrs: { value: "rejected" },
            text: t.decisions.rejected,
          }),
        ]
      );

      const approvalNoteInput = el("textarea", {
        id: "cc-approval-note",
        className: "cc-textarea",
        attrs: {
          name: "note",
          placeholder: t.notePlaceholder,
          "aria-describedby": "cc-approval-note-warn cc-approval-note-error",
        },
      });
      const approvalNoteWarn = el("div", {
        id: "cc-approval-note-warn",
        className: "cc-field-warning",
        text: t.noteAuditWarning,
      });
      const approvalNoteError = el("div", {
        id: "cc-approval-note-error",
        className: "cc-field-error",
        attrs: { "aria-live": "polite" },
      });

      const approvalBtn = el("button", {
        type: "submit",
        className: "cc-btn",
        text: t.submitApprovalBtn,
      });
      approvalBtn.disabled = state.busy;

      async function runApproval(payloadOverride) {
        approvedByInput.removeAttribute("aria-invalid");
        approvalNoteInput.removeAttribute("aria-invalid");
        approvedByError.textContent = "";
        approvalNoteError.textContent = "";

        let payload = payloadOverride;
        if (!payload) {
          let valid = true;
          const reviewer = approvedByInput.value.trim();
          if (!reviewer) {
            approvedByInput.setAttribute("aria-invalid", "true");
            approvedByError.textContent = t.errApprovedByRequired;
            valid = false;
          } else if (reviewer.length > SCHEMA_LIMITS.approved_by) {
            approvedByInput.setAttribute("aria-invalid", "true");
            approvedByError.textContent = t.errApprovedByTooLong;
            valid = false;
          } else if (FORBIDDEN_APPROVER_IDS.has(reviewer.toLowerCase())) {
            approvedByInput.setAttribute("aria-invalid", "true");
            approvedByError.textContent = t.errSelfApproval;
            valid = false;
          }

          const noteVal = approvalNoteInput.value.trim();
          if (noteVal.length > SCHEMA_LIMITS.note) {
            approvalNoteInput.setAttribute("aria-invalid", "true");
            approvalNoteError.textContent = t.errNoteTooLong;
            valid = false;
          }

          if (!valid) return;

          payload = {
            action: "record_approval",
            complaint_id: selected.complaint_id,
            approved_by: reviewer,
            decision: decisionSelect.value,
          };
          if (noteVal) payload.note = noteVal;
        }

        state.busy = true;
        state.feedbackBanner = null;
        approvalBtn.disabled = true;
        let draftToRestore = null;
        try {
          const output = await submitAgent03Task(payload);
          upsertSessionComplaint(output);
          state.feedbackBanner = {
            kind: "success",
            title: t.successApprovalBanner,
            message: `${output.complaint_id} -> ${labelFrom(
              t.statuses,
              output.status
            )}`,
          };
        } catch (err) {
          const errorKey = err && err.errorKey ? err.errorKey : "unknown";
          state.feedbackBanner = {
            kind: "error",
            title: t.errorBannerTitle,
            message: t.friendlyErrors[errorKey] || t.friendlyErrors.unknown,
            rawDetails: err && err.rawMessage ? err.rawMessage : "",
            retryFn: () => runApproval(payload),
          };
          draftToRestore = snapshotFormInputs(outlet.querySelector(".cc-page"));
        } finally {
          state.busy = false;
        }
        render(draftToRestore);
      }

      const approvalForm = el("form", { className: "cc-form", attrs: { novalidate: "novalidate" } }, [
        el("div", { className: "cc-field" }, [
          el("label", {
            className: "cc-label",
            attrs: { for: "cc-approved-by" },
            text: t.approvedByLabel,
          }),
          approvedByInput,
          approvedByWarn,
          approvedByError,
        ]),
        el("div", { className: "cc-field" }, [
          el("label", {
            className: "cc-label",
            attrs: { for: "cc-decision" },
            text: t.decisionLabel,
          }),
          decisionSelect,
        ]),
        el("div", { className: "cc-field" }, [
          el("label", {
            className: "cc-label",
            attrs: { for: "cc-approval-note" },
            text: t.approvalNoteLabel,
          }),
          approvalNoteInput,
          approvalNoteWarn,
          approvalNoteError,
        ]),
        el("div", {}, [approvalBtn]),
      ]);
      approvalForm.addEventListener("submit", (event) => {
        event.preventDefault();
        if (!state.busy) runApproval(null);
      });
      approvalCardChildren.push(approvalForm);
    }

    return el("section", { className: "cc-panel" }, [
      el("h2", { className: "cc-panel-title", text: t.actionsTitle }),
      el("div", { className: "cc-actions-grid" }, [
        el("div", { className: "cc-action-card" }, transitionCardChildren),
        el("div", { className: "cc-action-card" }, approvalCardChildren),
      ]),
    ]);
  }

  function buildSessionListSection(t) {
    const buildSelect = (id, labelText, values, labelMap, currentVal, onChange) => {
      const select = el(
        "select",
        { id, className: "cc-select" },
        [
          el("option", { attrs: { value: "" }, text: t.filterAllOption }),
          ...values.map((v) =>
            el("option", { attrs: { value: v }, text: labelFrom(labelMap, v) })
          ),
        ]
      );
      select.value = currentVal;
      select.addEventListener("change", () => onChange(select.value));
      return el("div", { className: "cc-field" }, [
        el("label", { className: "cc-label", attrs: { for: id }, text: labelText }),
        select,
      ]);
    };

    const resetBtn = el("button", {
      type: "button",
      className: "cc-btn cc-btn--secondary",
      text: t.resetFiltersBtn,
    });
    resetBtn.addEventListener("click", () => {
      state.filters.status = "";
      state.filters.priority = "";
      state.filters.category = "";
      render(snapshotFormInputs(outlet.querySelector(".cc-page")));
    });

    const filtersBar = el("div", { className: "cc-filters" }, [
      buildSelect(
        "cc-filter-status",
        t.filterStatusLabel,
        SESSION_STATUSES,
        t.statuses,
        state.filters.status,
        (val) => {
          state.filters.status = val;
          render(snapshotFormInputs(outlet.querySelector(".cc-page")));
        }
      ),
      buildSelect(
        "cc-filter-priority",
        t.filterPriorityLabel,
        SESSION_PRIORITIES,
        t.priorities,
        state.filters.priority,
        (val) => {
          state.filters.priority = val;
          render(snapshotFormInputs(outlet.querySelector(".cc-page")));
        }
      ),
      buildSelect(
        "cc-filter-category",
        t.filterCategoryLabel,
        SESSION_CATEGORIES,
        t.categories,
        state.filters.category,
        (val) => {
          state.filters.category = val;
          render(snapshotFormInputs(outlet.querySelector(".cc-page")));
        }
      ),
      el("div", {}, [resetBtn]),
    ]);

    const filtered = state.sessionComplaints.filter((item) => {
      if (state.filters.status && item.status !== state.filters.status) {
        return false;
      }
      if (state.filters.priority && item.priority !== state.filters.priority) {
        return false;
      }
      if (state.filters.category && item.category !== state.filters.category) {
        return false;
      }
      return true;
    });

    let listContent;
    if (state.sessionComplaints.length === 0) {
      listContent = el("p", { className: "cc-empty", text: t.emptySessionList });
    } else if (filtered.length === 0) {
      listContent = el("p", { className: "cc-empty", text: t.emptyFilteredList });
    } else {
      const rows = filtered.map((item) => {
        const isSelected = item.complaint_id === state.selectedComplaintId;
        const row = el(
          "tr",
          {
            attrs: {
              tabindex: "0",
              role: "button",
              "aria-selected": isSelected ? "true" : "false",
              "aria-label": `${t.openRowHint}: ${item.complaint_id}`,
            },
          },
          [
            el("td", { className: "cc-mono", text: item.complaint_id }),
            el("td", { text: labelFrom(t.categories, item.category) }),
            el("td", {}, [
              el("span", {
                className: `cc-badge cc-badge--${item.priority}`,
                text: labelFrom(t.priorities, item.priority),
              }),
            ]),
            el("td", { text: labelFrom(t.departments, item.department) }),
            el("td", {}, [
              el("span", {
                className: `cc-badge cc-badge--${item.status}`,
                text: labelFrom(t.statuses, item.status),
              }),
            ]),
          ]
        );
        const openRow = () => {
          state.selectedComplaintId = item.complaint_id;
          render(snapshotFormInputs(outlet.querySelector(".cc-page")));
        };
        row.addEventListener("click", openRow);
        row.addEventListener("keydown", (event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            openRow();
          }
        });
        return row;
      });

      listContent = el("div", { className: "cc-table-wrap" }, [
        el("table", { className: "cc-table" }, [
          el("thead", {}, [
            el("tr", {}, [
              el("th", { text: t.tableColId }),
              el("th", { text: t.tableColCategory }),
              el("th", { text: t.tableColPriority }),
              el("th", { text: t.tableColDepartment }),
              el("th", { text: t.tableColStatus }),
            ]),
          ]),
          el("tbody", {}, rows),
        ]),
      ]);
    }

    return el("section", { className: "cc-panel" }, [
      el("h2", { className: "cc-panel-title", text: t.sessionListTitle }),
      el("div", { className: "cc-notice-inline" }, [
        el("strong", { text: t.formatComplaintCount(filtered.length) }),
        el("span", { text: t.sessionMemoryNotice }),
      ]),
      filtersBar,
      listContent,
    ]);
  }

  function render(preservedDraft = null) {
    const t = getT();

    const langBtn = el("button", {
      type: "button",
      className: "cc-btn cc-btn--secondary",
      text: t.switchLanguage,
      attrs: { "aria-label": t.switchLanguageAria },
    });
    langBtn.addEventListener("click", () => {
      const draft = snapshotFormInputs(outlet.querySelector(".cc-page"));
      state.lang = state.lang === "en" ? "ar" : "en";
      saveLanguage(state.lang);
      render(draft);
    });

    const clearBtn = el("button", {
      type: "button",
      className: "cc-btn cc-btn--danger-outline",
      text: t.clearAllData,
    });
    clearBtn.disabled = state.busy;
    clearBtn.addEventListener("click", () => {
      state.sessionComplaints = [];
      state.selectedComplaintId = null;
      state.filters = { status: "", priority: "", category: "" };
      state.feedbackBanner = {
        kind: "info",
        title: t.clearAllData,
        message: t.clearAllNotice,
      };
      render(null);
    });

    const header = el("header", { className: "cc-header" }, [
      el("div", {}, [
        el("h1", { className: "cc-title", text: t.pageTitle }),
        el("p", { className: "cc-subtitle", text: t.pageSubtitle }),
      ]),
      el("div", { className: "cc-header-actions" }, [langBtn, clearBtn]),
    ]);

    const advisory = el(
      "div",
      {
        className: "cc-banner cc-banner--advisory",
        attrs: { role: "note" },
      },
      [
        el("div", { className: "cc-banner-title", text: t.advisoryTitle }),
        el("div", { text: t.advisoryBody }),
      ]
    );

    const feedback = buildBanner(t);

    const mainColumns = el("div", { className: "cc-layout" }, [
      el("div", {}, [buildNewComplaintSection(t, preservedDraft)]),
      el("div", {}, [buildResultSection(t), buildActionsSection(t)]),
    ]);

    const pageRoot = el(
      "div",
      {
        className: "cc-page",
        attrs: { dir: t.dir, lang: t.lang },
      },
      [header, advisory, feedback, mainColumns, buildSessionListSection(t)]
    );

    outlet.replaceChildren(pageRoot);
    if (preservedDraft) {
      restoreFormInputs(pageRoot, preservedDraft);
    }
  }

  render(null);
}
