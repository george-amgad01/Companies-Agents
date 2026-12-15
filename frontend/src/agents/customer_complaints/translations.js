/* Bilingual (English LTR / Arabic RTL) copy and label mappings for Agent 03.
   All visible UI strings live here — no hardcoded strings in components. */

export const TRANSLATIONS = {
  en: {
    dir: "ltr",
    lang: "en",
    pageTitle: "Customer Complaints",
    pageSubtitle: "Agent 03 · Intake, Triage, Routing & Human-Gated Escalation",
    switchLanguage: "العربية",
    switchLanguageAria: "Switch interface language to Arabic",
    clearAllData: "Clear all data",
    clearAllNotice: "Session cleared. No complaint data remains in this browser view.",

    advisoryTitle: "Human Review Advisory",
    advisoryBody:
      "Category, priority, and department routing are automated suggestions only. Every decision, escalation, and approval belongs to a human reviewer.",
    fakeDataNotice: "Use fake data until platform authentication exists.",
    freeTextPrivacyHint:
      "Do not enter real personal data in free-text fields (subject, message, or notes).",

    newComplaintTitle: "New Complaint",
    channelLabel: "Channel",
    subjectLabel: "Subject (optional)",
    subjectPlaceholder: "Short summary without personal data",
    messageLabel: "Complaint message (required)",
    messagePlaceholder: "Describe the issue clearly...",
    customerNameLabel: "Customer name (optional)",
    customerNamePlaceholder: "Fake name only",
    customerContactLabel: "Customer contact (optional)",
    customerContactPlaceholder: "Fake email or phone only",
    dateLabel: "Received date (optional, ISO-8601)",
    datePlaceholder: "YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ",
    submitComplaintBtn: "Submit complaint",
    submittingBtn: "Submitting...",

    channels: {
      web: "Web",
      email: "Email",
      phone: "Phone",
      chat: "Chat",
      social: "Social",
      in_person: "In person",
      other: "Other",
    },

    categories: {
      safety_and_health: "Safety & Health",
      privacy_and_security: "Privacy & Security",
      legal_and_regulatory: "Legal & Regulatory",
      billing_and_payment: "Billing & Payment",
      delivery_and_logistics: "Delivery & Logistics",
      product_quality: "Product Quality",
      service_and_account: "Service & Account",
      other: "Other (Needs Human Review)",
    },

    departments: {
      quality_and_safety: "Quality & Safety",
      security_and_compliance: "Security & Compliance",
      legal_and_compliance: "Legal & Compliance",
      billing_support: "Billing Support",
      logistics_and_fulfillment: "Logistics & Fulfillment",
      quality_and_assurance: "Quality Assurance",
      customer_support: "Customer Support",
    },

    priorities: {
      low: "Low",
      medium: "Medium",
      high: "High",
      urgent: "Urgent",
    },

    statuses: {
      new: "New",
      classified: "Classified",
      assigned: "Assigned",
      escalated: "Escalated",
      pending_approval: "Pending Approval",
      resolved: "Resolved",
      closed: "Closed",
    },

    languages: {
      en: "English",
      ar: "Arabic",
      mixed: "Mixed (Arabic & English)",
      unknown: "Unknown",
    },

    decisions: {
      approved: "Approved",
      rejected: "Rejected",
      pending: "Pending",
    },

    resultTitle: "Complaint Assessment Result",
    noResultSelected: "Submit a complaint or select one from the session list to inspect details.",
    fieldComplaintId: "Complaint ID",
    fieldStatus: "Lifecycle Status",
    fieldCategory: "Suggested Category",
    fieldPriority: "Suggested Priority",
    fieldDepartment: "Suggested Department",
    fieldLanguage: "Detected Language",
    fieldChannel: "Channel",
    fieldReceivedDate: "Received Date",
    fieldSource: "Analysis Source",
    fieldSuggestedAction: "Suggested Next Action (For Human Review)",
    fieldEscalation: "Escalation Recommendation",
    fieldHumanReview: "Human Review Flag",
    fieldAbusive: "Abusive Language Flag",
    fieldDuplicate: "Duplicate Hint",
    fieldApprovalRecord: "Human Approval Record",
    fieldApprovedBy: "Reviewer",
    fieldDecision: "Decision",
    fieldRecordedAt: "Recorded At",
    fieldNote: "Reviewer Note",
    timelineTitle: "Status History Timeline",
    timelineByPrefix: "By:",
    noneLabel: "None",
    notProvided: "Not provided",
    yesFlag: "Yes",
    noFlag: "No",
    escalationRequiredText: "Escalation recommended — human approval required",
    escalationNotRequiredText: "No escalation recommended",
    humanReviewRequiredText: "Flagged for human review",
    humanReviewStandardText: "Standard triage suggestion",
    abusiveDetectedText: "Abusive language detected (terms withheld)",
    abusiveNotDetectedText: "None detected",
    sourceDeterministic: "Deterministic rules",

    actionsTitle: "Human Reviewer Actions",
    selectComplaintPrompt: "Select or submit a complaint to manage its status or approval.",
    transitionTitle: "Change Status",
    targetStatusLabel: "Next allowed status",
    actorLabel: "Operator / Staff ID (optional)",
    actorPlaceholder: "e.g. ops.coordinator",
    transitionNoteLabel: "Transition note (optional)",
    notePlaceholder: "Audit note without customer personal data",
    applyTransitionBtn: "Update status",
    noTransitionsAvailable: "No manual status transitions are available from this state.",
    pendingApprovalBlockHint:
      "This complaint is waiting for a human escalation decision. Use Record Approval below before changing status.",
    terminalClosedHint: "This complaint is closed (terminal state).",

    approvalTitle: "Record Escalation Approval",
    approvedByLabel: "Human reviewer ID (required)",
    approvedByPlaceholder: "e.g. sara.manager",
    decisionLabel: "Decision",
    approvalNoteLabel: "Approval note (optional)",
    submitApprovalBtn: "Record decision",
    approvalOnlyPendingHint:
      "Approval can only be recorded when the complaint status is Pending Approval.",

    identityAuthWarning:
      "The reviewer identity is recorded, not authenticated, until platform login exists.",
    noteAuditWarning:
      "Notes are free text and are kept for audit. Do not write customer personal data here.",

    sessionListTitle: "Session Complaints",
    sessionMemoryNotice:
      "This session list is kept in browser memory only and disappears when you refresh the page.",
    filterStatusLabel: "Filter by status",
    filterPriorityLabel: "Filter by priority",
    filterCategoryLabel: "Filter by category",
    filterAllOption: "All",
    resetFiltersBtn: "Reset filters",
    tableColId: "Complaint ID",
    tableColCategory: "Category",
    tableColPriority: "Priority",
    tableColDepartment: "Department",
    tableColStatus: "Status",
    emptySessionList: "No complaints submitted in this session yet.",
    emptyFilteredList: "No session complaints match the selected filters.",
    openRowHint: "Select complaint",

    validationSummary: "Please fix the highlighted fields before submitting.",
    errMessageRequired: "Complaint message is required and cannot be empty.",
    errMessageTooLong: "Complaint message must not exceed 10,000 characters.",
    errSubjectTooLong: "Subject must not exceed 300 characters.",
    errNameTooLong: "Customer name must not exceed 200 characters.",
    errContactTooLong: "Customer contact must not exceed 200 characters.",
    errDateInvalid:
      "Date must be valid ISO-8601 (for example 2026-12-07 or 2026-12-07T10:30:00Z).",
    errActorTooLong: "Operator ID must not exceed 120 characters.",
    errNoteTooLong: "Note must not exceed 1,000 characters.",
    errApprovedByRequired: "Human reviewer ID is required.",
    errApprovedByTooLong: "Reviewer ID must not exceed 120 characters.",
    errSelfApproval:
      "Automated IDs (such as agent_03, system, ai, bot) cannot approve escalations. Enter a human reviewer ID.",
    errTargetStatusRequired: "Select a valid next status.",

    errorBannerTitle: "Request could not be completed",
    retryBtn: "Retry",
    technicalDetailsToggle: "Technical details",
    successSubmitBanner: "Complaint submitted and classified for human review.",
    successTransitionBanner: "Complaint status updated.",
    successApprovalBanner: "Human escalation decision recorded.",

    friendlyErrors: {
      timeout: "The server took too long to respond (60-second timeout). Please try again.",
      network: "Could not reach the backend server. Check that Flask is running and try again.",
      payloadTooLarge: "The submitted payload is too large for the server to accept.",
      validation: "The server rejected one or more fields. Check your input values and try again.",
      notFound: "This complaint record was not found in the backend session store.",
      pendingApprovalBlock:
        "This complaint requires a human escalation decision before its status can move forward.",
      invalidTransition: "That status change is not allowed from the current complaint status.",
      selfApproval: "Automated identifiers cannot approve escalations; enter a human reviewer ID.",
      wrongApprovalStatus: "Approval can only be recorded while the complaint is Pending Approval.",
      storeCapacity:
        "The temporary backend complaint store is full. Close resolved complaints before adding new ones.",
      serverError: "The backend encountered an unexpected error while processing this request.",
      unknown: "An unexpected error occurred while communicating with the server.",
    },

    formatCharCounter(count, max) {
      const noun = count === 1 ? "character" : "characters";
      return `${count.toLocaleString("en-US")} / ${max.toLocaleString("en-US")} ${noun}`;
    },

    formatComplaintCount(count) {
      const noun = count === 1 ? "complaint" : "complaints";
      return `${count.toLocaleString("en-US")} ${noun} in session`;
    },
  },

  ar: {
    dir: "rtl",
    lang: "ar",
    pageTitle: "شكاوى العملاء",
    pageSubtitle: "الوكيل 03 · الاستقبال والتصنيف والتوجيه والتصعيد الخاضع للمراجعة البشرية",
    switchLanguage: "English",
    switchLanguageAria: "تبديل لغة الواجهة إلى الإنجليزية",
    clearAllData: "مسح جميع البيانات",
    clearAllNotice: "تم مسح الجلسة. لا توجد بيانات شكاوى متبقية في هذه الواجهة.",

    advisoryTitle: "تنبيه المراجعة البشرية",
    advisoryBody:
      "التصنيف والأولوية وتوجيه القسم هي اقتراحات آلية فقط. كل قرار أو تصعيد أو اعتماد يعود إلى المراجع البشري.",
    fakeDataNotice: "استخدم بيانات وهمية حتى تتوفر مصادقة المنصة.",
    freeTextPrivacyHint:
      "لا تكتب بيانات شخصية حقيقية في الحقول النصية الحرة (الموضوع أو الرسالة أو الملاحظات).",

    newComplaintTitle: "شكوى جديدة",
    channelLabel: "القناة",
    subjectLabel: "الموضوع (اختياري)",
    subjectPlaceholder: "ملخص قصير دون بيانات شخصية",
    messageLabel: "نص الشكوى (مطلوب)",
    messagePlaceholder: "صف المشكلة بوضوح...",
    customerNameLabel: "اسم العميل (اختياري)",
    customerNamePlaceholder: "اسم وهمي فقط",
    customerContactLabel: "بيانات التواصل (اختياري)",
    customerContactPlaceholder: "بريد إلكتروني أو هاتف وهمي فقط",
    dateLabel: "تاريخ الاستلام (اختياري، ISO-8601)",
    datePlaceholder: "YYYY-MM-DD أو YYYY-MM-DDTHH:MM:SSZ",
    submitComplaintBtn: "إرسال الشكوى",
    submittingBtn: "جارٍ الإرسال...",

    channels: {
      web: "الموقع الإلكتروني",
      email: "البريد الإلكتروني",
      phone: "الهاتف",
      chat: "المحادثة الفورية",
      social: "التواصل الاجتماعي",
      in_person: "حضوري",
      other: "أخرى",
    },

    categories: {
      safety_and_health: "السلامة والصحة",
      privacy_and_security: "الخصوصية والأمن",
      legal_and_regulatory: "القانونية والتنظيمية",
      billing_and_payment: "الفواتير والدفع",
      delivery_and_logistics: "التوصيل واللوجستيات",
      product_quality: "جودة المنتج",
      service_and_account: "الخدمة والحساب",
      other: "أخرى (تحتاج مراجعة بشرية)",
    },

    departments: {
      quality_and_safety: "الجودة والسلامة",
      security_and_compliance: "الأمن والامتثال",
      legal_and_compliance: "الشؤون القانونية والامتثال",
      billing_support: "دعم الفواتير",
      logistics_and_fulfillment: "اللوجستيات والتسليم",
      quality_and_assurance: "ضمان الجودة",
      customer_support: "دعم العملاء",
    },

    priorities: {
      low: "منخفضة",
      medium: "متوسطة",
      high: "عالية",
      urgent: "عاجلة",
    },

    statuses: {
      new: "جديدة",
      classified: "مصنفة",
      assigned: "معينة",
      escalated: "مصعدة",
      pending_approval: "بانتظار الاعتماد",
      resolved: "محلولة",
      closed: "مغلقة",
    },

    languages: {
      en: "الإنجليزية",
      ar: "العربية",
      mixed: "مختلطة (عربية وإنجليزية)",
      unknown: "غير محددة",
    },

    decisions: {
      approved: "معتمد",
      rejected: "مرفوض",
      pending: "قيد الانتظار",
    },

    resultTitle: "نتيجة تقييم الشكوى",
    noResultSelected: "أرسل شكوى أو اختر واحدة من قائمة الجلسة لعرض التفاصيل.",
    fieldComplaintId: "معرف الشكوى",
    fieldStatus: "حالة دورة الحياة",
    fieldCategory: "التصنيف المقترح",
    fieldPriority: "الأولوية المقترحة",
    fieldDepartment: "القسم المقترح",
    fieldLanguage: "اللغة المكتشفة",
    fieldChannel: "القناة",
    fieldReceivedDate: "تاريخ الاستلام",
    fieldSource: "مصدر التحليل",
    fieldSuggestedAction: "الإجراء التالي المقترح (للمراجعة البشرية)",
    fieldEscalation: "توصية التصعيد",
    fieldHumanReview: "علامة المراجعة البشرية",
    fieldAbusive: "علامة الألفاظ المسيئة",
    fieldDuplicate: "تنبيه التكرار المحتمل",
    fieldApprovalRecord: "سجل الاعتماد البشري",
    fieldApprovedBy: "المراجع",
    fieldDecision: "القرار",
    fieldRecordedAt: "وقت التسجيل",
    fieldNote: "ملاحظة المراجع",
    timelineTitle: "الخط الزمني لتاريخ الحالات",
    timelineByPrefix: "بواسطة:",
    noneLabel: "لا يوجد",
    notProvided: "غير محدد",
    yesFlag: "نعم",
    noFlag: "لا",
    escalationRequiredText: "موصى بالتصعيد — يتطلب اعتماداً بشرياً",
    escalationNotRequiredText: "لا يوصى بالتصعيد",
    humanReviewRequiredText: "محددة للمراجعة البشرية",
    humanReviewStandardText: "اقتراح فرز قياسي",
    abusiveDetectedText: "تم رصد ألفاظ مسيئة (تم حجب الألفاظ)",
    abusiveNotDetectedText: "لم يتم الرصد",
    sourceDeterministic: "قواعد حتمية",

    actionsTitle: "إجراءات المراجع البشري",
    selectComplaintPrompt: "اختر شكوى أو أرسل شكوى جديدة لإدارة حالتها أو اعتمادها.",
    transitionTitle: "تغيير الحالة",
    targetStatusLabel: "الحالة التالية المسموحة",
    actorLabel: "معرف المشغل / الموظف (اختياري)",
    actorPlaceholder: "مثال: ops.coordinator",
    transitionNoteLabel: "ملاحظة الانتقال (اختياري)",
    notePlaceholder: "ملاحظة تدقيق دون بيانات شخصية للعميل",
    applyTransitionBtn: "تحديث الحالة",
    noTransitionsAvailable: "لا توجد انتقالات يدوية متاحة من هذه الحالة.",
    pendingApprovalBlockHint:
      "هذه الشكوى بانتظار قرار التصعيد البشري. استخدم قسم تسجيل الاعتماد أدناه قبل تغيير الحالة.",
    terminalClosedHint: "هذه الشكوى مغلقة (حالة نهائية).",

    approvalTitle: "تسجيل اعتماد التصعيد",
    approvedByLabel: "معرف المراجع البشري (مطلوب)",
    approvedByPlaceholder: "مثال: sara.manager",
    decisionLabel: "القرار",
    approvalNoteLabel: "ملاحظة الاعتماد (اختياري)",
    submitApprovalBtn: "تسجيل القرار",
    approvalOnlyPendingHint:
      "لا يمكن تسجيل الاعتماد إلا عندما تكون حالة الشكوى بانتظار الاعتماد.",

    identityAuthWarning:
      "يتم تسجيل هوية المراجع دون مصادقة حتى يتوفر تسجيل الدخول في المنصة.",
    noteAuditWarning:
      "الملاحظات نص حر يُحفظ للتدقيق. لا تكتب بيانات شخصية للعميل هنا.",

    sessionListTitle: "شكاوى الجلسة الحالية",
    sessionMemoryNotice:
      "تُحفظ قائمة هذه الجلسة في ذاكرة المتصفح فقط وتختفي عند تحديث الصفحة.",
    filterStatusLabel: "تصفية حسب الحالة",
    filterPriorityLabel: "تصفية حسب الأولوية",
    filterCategoryLabel: "تصفية حسب التصنيف",
    filterAllOption: "الكل",
    resetFiltersBtn: "إعادة ضبط التصفية",
    tableColId: "معرف الشكوى",
    tableColCategory: "التصنيف",
    tableColPriority: "الأولوية",
    tableColDepartment: "القسم",
    tableColStatus: "الحالة",
    emptySessionList: "لم يتم إرسال أي شكاوى في هذه الجلسة بعد.",
    emptyFilteredList: "لا توجد شكاوى في الجلسة تطابق عوامل التصفية المختارة.",
    openRowHint: "عرض الشكوى",

    validationSummary: "يرجى تصحيح الحقول المحددة قبل الإرسال.",
    errMessageRequired: "نص الشكوى مطلوب ولا يمكن أن يكون فارغاً.",
    errMessageTooLong: "يجب ألا يتجاوز نص الشكوى 10,000 حرف.",
    errSubjectTooLong: "يجب ألا يتجاوز الموضوع 300 حرف.",
    errNameTooLong: "يجب ألا يتجاوز اسم العميل 200 حرف.",
    errContactTooLong: "يجب ألا تتجاوز بيانات التواصل 200 حرف.",
    errDateInvalid:
      "يجب أن يكون التاريخ بصيغة ISO-8601 صالحة (مثل 2026-12-07 أو 2026-12-07T10:30:00Z).",
    errActorTooLong: "يجب ألا يتجاوز معرف المشغل 120 حرفاً.",
    errNoteTooLong: "يجب ألا تتجاوز الملاحظة 1,000 حرف.",
    errApprovedByRequired: "معرف المراجع البشري مطلوب.",
    errApprovedByTooLong: "يجب ألا يتجاوز معرف المراجع 120 حرفاً.",
    errSelfApproval:
      "المعرفات الآلية (مثل agent_03 أو system أو ai أو bot) لا يمكنها اعتماد التصعيد. أدخل معرف مراجع بشري.",
    errTargetStatusRequired: "اختر حالة تالية صالحة.",

    errorBannerTitle: "تعذر إتمام الطلب",
    retryBtn: "إعادة المحاولة",
    technicalDetailsToggle: "التفاصيل التقنية",
    successSubmitBanner: "تم إرسال الشكوى وتصنيفها للمراجعة البشرية.",
    successTransitionBanner: "تم تحديث حالة الشكوى.",
    successApprovalBanner: "تم تسجيل قرار التصعيد البشري.",

    friendlyErrors: {
      timeout: "استغرق الخادم وقتاً أطول من 60 ثانية للاستجابة. يرجى المحاولة مرة أخرى.",
      network: "تعذر الوصول إلى الخادم الخلفي. تأكد من تشغيل Flask وحاول مرة أخرى.",
      payloadTooLarge: "حجم البيانات المرسلة أكبر مما يقبله الخادم.",
      validation: "رفض الخادم بعض الحقول المدخلة. راجع القيم وحاول مرة أخرى.",
      notFound: "لم يتم العثور على سجل هذه الشكوى في الخادم.",
      pendingApprovalBlock:
        "تتطلب هذه الشكوى قرار تصعيد بشرياً قبل نقلها إلى حالة أخرى.",
      invalidTransition: "هذا الانتقال غير مسموح به من الحالة الحالية للشكوى.",
      selfApproval: "المعرفات الآلية لا يمكنها اعتماد التصعيد؛ أدخل معرف مراجع بشري.",
      wrongApprovalStatus: "لا يمكن تسجيل الاعتماد إلا عندما تكون الحالة بانتظار الاعتماد.",
      storeCapacity:
        "امتلأ سجل الشكاوى المؤقت في الخادم. أغلق الشكاوى المحلولة قبل إرسال شكاوى جديدة.",
      serverError: "واجه الخادم خطأ غير متوقع أثناء معالجة هذا الطلب.",
      unknown: "حدث خطأ غير متوقع أثناء التواصل مع الخادم.",
    },

    formatCharCounter(count, max) {
      const num = count.toLocaleString("ar-EG");
      const maxStr = max.toLocaleString("ar-EG");
      if (count === 1) return `${num} / ${maxStr} حرف`;
      if (count === 2) return `${num} / ${maxStr} حرفان`;
      if (count >= 3 && count <= 10) return `${num} / ${maxStr} أحرف`;
      return `${num} / ${maxStr} حرفاً`;
    },

    formatComplaintCount(count) {
      const num = count.toLocaleString("ar-EG");
      if (count === 0) return "لا توجد شكاوى في الجلسة";
      if (count === 1) return "شكوى واحدة في الجلسة";
      if (count === 2) return "شكوتان في الجلسة";
      if (count >= 3 && count <= 10) return `${num} شكاوى في الجلسة`;
      return `${num} شكوى في الجلسة`;
    },
  },
};

export function mapBackendErrorToKey(status, rawMessage) {
  const msg = String(rawMessage || "").toLowerCase();
  if (status === 413) return "payloadTooLarge";
  if (status === 404 || msg.includes("complaint not found")) return "notFound";
  if (msg.includes("pending human escalation approval")) return "pendingApprovalBlock";
  if (msg.includes("invalid status transition")) return "invalidTransition";
  if (msg.includes("self-approval")) return "selfApproval";
  if (msg.includes("not 'pending_approval'")) return "wrongApprovalStatus";
  if (msg.includes("capacity reached")) return "storeCapacity";
  if (status === 400 || msg.includes("invalid complaint input") || msg.includes("validation")) {
    return "validation";
  }
  if (status >= 500) return "serverError";
  return "unknown";
}
