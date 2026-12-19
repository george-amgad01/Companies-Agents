/* Translations dictionary and pluralization helpers for Agent 04 (CV Screening) UI.
   All UI copy lives here so components contain zero hardcoded user-facing strings.
   Only the language choice ("en" | "ar") may be stored in localStorage. */

export const TRANSLATIONS = {
  en: {
    pageTitle: "CV & Role Screening",
    pageSubtitle: "Screen and compare candidates deterministically against a role profile.",
    langToggleLabel: "العربية",
    langToggleAria: "Switch interface language to Arabic",
    clearAllBtn: "Clear all data",
    privacyNotice: "Use fake data until platform authentication exists.",

    step1Short: "1. Job Requirements",
    step2Short: "2. CVs",
    step3Short: "3. Results",
    stepperAria: "CV screening workflow steps",

    // Step 1: Role & Job Level
    jobSectionTitle: "Role Details",
    jobLevelLabel: "Job level preset (optional)",
    jobLevelNone: "Custom / No preset selected",
    jobLevelJunior: "Junior",
    jobLevelProfessional: "Professional",
    jobLevelSenior: "Senior",
    jobLevelHint: "Suggested values only. The level never rejects a candidate.",
    jobLevelCustomizedSuffix: "(customized)",

    jobTitleLabel: "Job title",
    jobTitlePlaceholder: "e.g. Backend Python Developer",
    jobDescLabel: "Job description",
    jobDescPlaceholder: "Describe the responsibilities, domain, and tools used in this role.",
    requiredSkillsLabel: "Required skills (at least 1)",
    niceSkillsLabel: "Nice-to-have skills (optional)",
    skillPlaceholder: "Type a skill and press Enter or Add",
    addSkillBtn: "Add",
    removeSkillAria: "Remove skill",
    skillDuplicateNote: "\"{skill}\" is already listed (duplicates ignored).",
    minYearsLabel: "Minimum years of experience (0–50)",
    minThresholdLabel: "Minimum score threshold (0–100, optional)",
    minThresholdHint: "Used only to label interview recommendations. Never rejects candidates automatically.",

    // Step 1: Skills Review
    skillsReviewTitle: "Skills Summary to Be Sent",
    skillsReviewIntro: "Review the exact skills that will be sent with this screening request:",
    skillsReviewRequiredLabel: "Required skills",
    skillsReviewNiceLabel: "Nice-to-have skills",
    skillsReviewNone: "None added yet",

    // Step 1: Weights
    weightsSectionTitle: "Scoring Weights",
    weightsIntro: "Customize how criteria are weighted. Total must equal 100%.",
    resetWeightsBtn: "Reset to defaults",
    weightTotalLabel: "Total weight",
    weightValidMsg: "Weights sum to 100%.",
    weightInvalidMsg: "Weights must total exactly 100% (currently {total}%).",
    weightRequiredLabel: "Required skills (%)",
    weightRequiredHelp: "Share of mandatory skills found in the CV (token-aware matching).",
    weightExpLabel: "Experience (%)",
    weightExpHelp: "Estimated work years compared to the role minimum. Unknown experience is excluded rather than scored as 0.",
    weightNiceLabel: "Nice-to-have skills (%)",
    weightNiceHelp: "Share of optional bonus skills found in the CV.",
    weightRelevanceLabel: "Role relevance (%)",
    weightRelevanceHelp: "Keyword overlap between the CV and job title/description (may be 0%).",

    nextToCvsBtn: "Next: Add CVs",
    backToJobBtn: "Back: Job Requirements",
    submitScreeningBtn: "Screen CVs",
    submittingBtn: "Screening...",

    // Step 1 validation errors
    errTitleRequired: "Job title is required.",
    errDescRequired: "Job description is required.",
    errReqSkillsMin: "Add at least one required skill.",
    errMinYearsRange: "Minimum years of experience must be between 0 and 50.",
    errThresholdRange: "Minimum score threshold must be empty or between 0 and 100.",
    errWeightsSum: "Scoring weights must sum to 100% (currently {total}%).",
    errWeightNegative: "Each weight must be between 0 and 100.",

    // Step 2: CVs
    cvsSectionTitle: "Candidate CVs (1 to 10)",
    cvsLimitsSummary: "Allowed formats: .pdf, .docx, .txt · Max 5 MB per CV · Max 20 MB total · Up to 10 CVs.",
    dropzoneTitle: "Drag and drop CV files here, or choose files",
    dropzoneSub: "PDF, DOCX, or TXT up to 5 MB each. Adding files always creates new candidate cards.",
    chooseFilesBtn: "Choose files",
    readingFilesBtn: "Reading files...",
    addPastedBtn: "Add pasted text CV",
    totalSizeLabel: "Total batch size",
    candidatesCountLabel: "Candidates",
    candidateCardTitle: "Candidate #{num}",
    candidateLabelField: "Candidate label (optional)",
    candidateLabelPlaceholder: "e.g. Candidate A",
    candidateLabelHint: "Do not put sensitive personal data in the label.",
    modeFileBtn: "Upload file",
    modeTextBtn: "Paste text",
    chooseSingleFileBtn: "Select file",
    selectedFileLabel: "Selected file",
    noFileSelected: "No file selected",
    pastedTextLabel: "CV text",
    pastedTextPlaceholder: "Paste extracted CV text (English or Arabic)...",
    removeCandidateBtn: "Remove",
    clearedFromMemoryBadge: "CV data cleared from browser memory after submission",

    // Step 2 validation errors
    errNoCandidates: "Add at least 1 CV (and up to 10) before screening.",
    errTooManyCandidates: "Maximum 10 CVs per request. Remove extra entries before adding more.",
    errUnsupportedExt: "Unsupported file type for \"{name}\". Allowed extensions: .pdf, .docx, .txt.",
    errFileTooLarge: "\"{name}\" exceeds the 5 MB per-CV limit ({size}).",
    errFileEmpty: "\"{name}\" is empty (0 bytes).",
    errTotalTooLarge: "Total decoded size exceeds the 20 MB batch limit ({size} / 20 MB).",
    errCandidateMissingContent: "Candidate #{num}: select a file or paste CV text.",
    errCandidateTextTooLarge: "Candidate #{num}: pasted text exceeds 5 MB.",
    errFileReadFailed: "Could not read \"{name}\" in the browser.",

    // Step 3: Loading & Errors
    loadingTitle: "Screening CVs...",
    loadingSubtitle: "Analyzing files, matching skills, and calculating explainable scores.",
    errorBannerTitle: "Screening Error",
    retryBtn: "Retry",
    techDetailsToggle: "Technical details",
    errTimeout: "Request timed out after 90 seconds. The server may be busy — you can retry.",
    errNetwork: "Network error: could not reach the backend API. Check that Flask is running.",
    errPayloadTooLarge: "Request rejected (HTTP 413): payload exceeds the 32 MB server limit.",
    errUnexpected: "The screening request could not be completed.",

    // Friendly backend error mappings
    friendlyInvalidPdf: "{name} is not a valid PDF. Upload a real PDF, or use .txt or .docx.",
    friendlyCorruptPdf: "{name} could not be read because the PDF file appears damaged.",
    friendlyLockedPdf: "{name} is password-protected. Remove the password and upload it again.",
    friendlyScannedPdf: "{name} contains no selectable text (it appears scanned or image-only). Upload a text-based PDF, .docx, or .txt.",
    friendlyInvalidDocx: "{name} is not a valid Word (.docx) file. Re-save it as .docx, .pdf, or .txt.",
    friendlyEmptyFile: "{name} has no readable CV text.",
    friendlyBadTxtEncoding: "{name} could not be read as plain text. Save it as UTF-8 .txt, .pdf, or .docx.",
    friendlyUnsupportedFile: "{name} has an unsupported format. Use .pdf, .docx, or .txt.",
    friendlyAllCvsFailed: "None of the uploaded CVs could be processed. Review the file errors below and try again.",
    friendlyBadJobDesc: "Please check the job requirements in Step 1 (title, description, and at least one required skill).",
    friendlyBadWeights: "Scoring weights must add up to 100%.",
    friendlyGenericFileError: "{name} could not be processed. Check the file format and content.",

    // Step 3: Results & Weights Used
    advisoryTitle: "Advisory Screening Notice",
    advisoryFallback: "Automated screening scores and recommendations are advisory only. Final hiring decisions belong to a human reviewer.",
    statsSubmitted: "Submitted",
    statsEvaluated: "Evaluated",
    statsFailed: "Failed",
    statsJobTitle: "Role",

    configSummaryTitle: "Screening Configuration Used",
    configWeightsSourceDefault: "Default weights",
    configWeightsSourceCustom: "Customized weights",
    configThresholdLabel: "Minimum score threshold",
    configThresholdNone: "None set (using standard advisory bands)",
    configJobLevelLabel: "Selected job level",
    aiToggleLabel: "Use AI summary (optional)",
    aiToggleHint: "When enabled, the CV text (with email, phone and links removed) is sent to an external AI service. Score, ranking and skill matching are never affected.",
    aiSummaryHeading: "AI summary",
    aiAdvisoryLabel: "AI-generated, advisory only. Review before use.",
    aiStrengthsHeading: "Strengths (AI)",
    aiUnavailable: "The AI summary was unavailable, so the normal result is shown.",

    rankedSectionTitle: "Ranked Candidates",
    sortLabel: "Sort",
    sortScoreDesc: "Score: Highest first",
    sortScoreAsc: "Score: Lowest first",
    filterRecLabel: "Recommendation",
    filterAll: "All recommendations",
    filterMinScoreLabel: "Min score",
    noMatchingFilter: "No candidates match the current filter.",

    colRank: "Rank",
    colCandidate: "Candidate",
    colScore: "Score",
    colRecommendation: "Recommendation",
    colSkillsCount: "Skills (Matched / Missing)",
    colAction: "Details",
    viewDetailsBtn: "View report",
    viewingBtn: "Viewing",

    recRecommended: "Recommended for interview",
    recConsider: "Consider with reservations",
    recNeedsReview: "Needs human review",

    detailSectionTitle: "Candidate Evaluation Report",
    detailDisplayOnlyNotice: "Best-effort contact extraction for identification only; never used in scoring.",
    fieldName: "Name",
    fieldEmail: "Email",
    fieldPhone: "Phone",
    fieldLanguage: "Detected language",
    fieldExperience: "Estimated experience",
    expApproxNote: "Approximate estimate derived from dates and experience statements in the CV.",
    expUnknown: "Could not be determined",
    notFoundValue: "Not found",
    langEn: "English",
    langAr: "Arabic",
    langMixed: "Mixed (English & Arabic)",
    langUnknown: "Unknown",

    summaryHeading: "Summary",
    breakdownHeading: "Score Breakdown",
    colCriterion: "Criterion",
    colWeight: "Weight",
    colRawScore: "Raw score",
    colWeightedPts: "Weighted pts",
    colStatus: "Status",
    colExplanation: "Explanation",
    critRequiredSkills: "Required skills",
    critExperience: "Experience",
    critNiceToHave: "Nice-to-have skills",
    critRoleRelevance: "Role relevance",
    statusEvaluated: "Evaluated",
    statusUnknown: "Unknown",
    statusNotApplicable: "Not applicable",

    matchedSkillsHeading: "Matched required skills",
    missingSkillsHeading: "Missing required skills",
    niceMatchedHeading: "Matched nice-to-have skills",
    niceMissingHeading: "Missing nice-to-have skills",
    noneItem: "None",
    strengthsHeading: "Strengths",
    weaknessesHeading: "Gaps & observations",

    failedSectionTitle: "Could Not Be Processed",
    colLabel: "Label",
    colFilename: "Filename",
    colReason: "Reason",
    newScreeningBtn: "Start new screening",
    backToCvsBtn: "Back to CVs",

    plurals: {
      years: {
        one: "{n} year",
        other: "{n} years",
      },
      skills: {
        zero: "0 skills",
        one: "{n} skill",
        other: "{n} skills",
      },
      candidates: {
        zero: "0 candidates",
        one: "{n} candidate",
        other: "{n} candidates",
      },
    },
  },
  ar: {
    pageTitle: "فحص ومطابقة السير الذاتية",
    pageSubtitle: "تقييم ومقارنة المرشحين بطريقة حتمية واضحة وفق متطلبات الوظيفة.",
    langToggleLabel: "English",
    langToggleAria: "التبديل إلى اللغة الإنجليزية",
    clearAllBtn: "مسح جميع البيانات",
    privacyNotice: "استخدم بيانات تجريبية فقط حتى يتم تفعيل المصادقة في المنصة.",

    step1Short: "1. متطلبات الوظيفة",
    step2Short: "2. السير الذاتية",
    step3Short: "3. النتائج",
    stepperAria: "خطوات فحص السير الذاتية",

    // Step 1: Role & Job Level
    jobSectionTitle: "تفاصيل الوظيفة",
    jobLevelLabel: "مستوى الوظيفة المقترح (اختياري)",
    jobLevelNone: "مخصص / بدون مستوى محدد",
    jobLevelJunior: "مبتدئ (Junior)",
    jobLevelProfessional: "متوسط الخبرة (Professional)",
    jobLevelSenior: "خبير (Senior)",
    jobLevelHint: "قيم مقترحة فقط. المستوى الوظيفي لا يرفض أي مرشح أبداً.",
    jobLevelCustomizedSuffix: "(معدّل)",

    jobTitleLabel: "المسمى الوظيفي",
    jobTitlePlaceholder: "مثال: مطور بايثون للأنظمة الخلفية",
    jobDescLabel: "الوصف الوظيفي",
    jobDescPlaceholder: "اكتب المهام والمسؤوليات والأدوات المطلوبة لهذه الوظيفة.",
    requiredSkillsLabel: "المهارات المطلوبة (مهارة واحدة على الأقل)",
    niceSkillsLabel: "مهارات إضافية مفضلة (اختياري)",
    skillPlaceholder: "اكتب المهارة ثم اضغط Enter أو إضافة",
    addSkillBtn: "إضافة",
    removeSkillAria: "إزالة المهارة",
    skillDuplicateNote: "المهارة \"{skill}\" مضافة مسبقاً (تم تجاهل التكرار).",
    minYearsLabel: "الحد الأدنى لسنوات الخبرة (0–50)",
    minThresholdLabel: "الحد الأدنى لدرجة الترشيح (0–100، اختياري)",
    minThresholdHint: "يُستخدم فقط لتصنيف التوصية للمقابلة، ولا يرفض أي مرشح تلقائياً.",

    // Step 1: Skills Review
    skillsReviewTitle: "ملخص المهارات التي سيتم إرسالها",
    skillsReviewIntro: "راجع القائمة النهائية للمهارات قبل الانتقال للخطوة التالية:",
    skillsReviewRequiredLabel: "المهارات المطلوبة",
    skillsReviewNiceLabel: "المهارات الإضافية",
    skillsReviewNone: "لم تتم إضافة مهارات بعد",

    // Step 1: Weights
    weightsSectionTitle: "أوزان التقييم",
    weightsIntro: "خصص وزن كل معيار. يجب أن يكون المجموع 100%.",
    resetWeightsBtn: "إعادة الافتراضي",
    weightTotalLabel: "مجموع الأوزان",
    weightValidMsg: "الأوزان تساوي 100%.",
    weightInvalidMsg: "يجب أن يساوي مجموع الأوزان 100% (المجموع الحالي {total}%).",
    weightRequiredLabel: "المهارات المطلوبة (%)",
    weightRequiredHelp: "نسبة المهارات الأساسية الموجودة في السيرة الذاتية (مطابقة دقيقة للكلمات).",
    weightExpLabel: "الخبرة (%)",
    weightExpHelp: "مقارنة سنوات الخبرة المقدرة بالحد الأدنى المطلوب. إذا تعذر تحديدها تُستبعد ولا تُحسب صفراً.",
    weightNiceLabel: "المهارات الإضافية (%)",
    weightNiceHelp: "نسبة المهارات المفضلة الاختيارية الموجودة في السيرة الذاتية.",
    weightRelevanceLabel: "ملاءمة الدور الوظيفي (%)",
    weightRelevanceHelp: "تطابق الكلمات المفتاحية بين السيرة الذاتية وعنوان ووصف الوظيفة (يمكن أن يكون 0%).",

    nextToCvsBtn: "التالي: إضافة السير الذاتية",
    backToJobBtn: "السابق: متطلبات الوظيفة",
    submitScreeningBtn: "بدء فحص السير الذاتية",
    submittingBtn: "جارٍ الفحص...",

    // Step 1 validation errors
    errTitleRequired: "المسمى الوظيفي مطلوب.",
    errDescRequired: "الوصف الوظيفي مطلوب.",
    errReqSkillsMin: "أضف مهارة مطلوبة واحدة على الأقل.",
    errMinYearsRange: "الحد الأدنى لسنوات الخبرة يجب أن يكون بين 0 و 50.",
    errThresholdRange: "الحد الأدنى لدرجة الترشيح يجب أن يكون فارغاً أو بين 0 و 100.",
    errWeightsSum: "يجب أن يساوي مجموع أوزان التقييم 100% (الحالي {total}%).",
    errWeightNegative: "يجب أن يكون كل وزن بين 0 و 100.",

    // Step 2: CVs
    cvsSectionTitle: "السير الذاتية للمرشحين (من 1 إلى 10)",
    cvsLimitsSummary: "الصيغ المسموحة: ‎.pdf, .docx, .txt · الحد الأقصى 5 ميجابايت للملف · 20 ميجابايت إجمالي · حتى 10 سير ذاتية.",
    dropzoneTitle: "اسحب ملفات السير الذاتية وأفلتها هنا، أو اختر ملفات",
    dropzoneSub: "PDF أو DOCX أو TXT بحد أقصى 5 ميجابايت لكل ملف. اختيار الملفات ينشئ بطاقات جديدة دائماً.",
    chooseFilesBtn: "اختيار ملفات",
    readingFilesBtn: "جارٍ قراءة الملفات...",
    addPastedBtn: "إضافة سيرة ذاتية كنص",
    totalSizeLabel: "الحجم الإجمالي",
    candidatesCountLabel: "المرشحون",
    candidateCardTitle: "مرشح #{num}",
    candidateLabelField: "تسمية المرشح (اختياري)",
    candidateLabelPlaceholder: "مثال: مرشح أ",
    candidateLabelHint: "لا تضع بيانات شخصية حساسة في التسمية.",
    modeFileBtn: "رفع ملف",
    modeTextBtn: "لصق نص",
    chooseSingleFileBtn: "اختر ملفاً",
    selectedFileLabel: "الملف المحدد",
    noFileSelected: "لم يتم اختيار ملف",
    pastedTextLabel: "نص السيرة الذاتية",
    pastedTextPlaceholder: "الصق نص السيرة الذاتية هنا (عربي أو إنجليزي)...",
    removeCandidateBtn: "حذف",
    clearedFromMemoryBadge: "تم مسح محتوى السيرة الذاتية من ذاكرة المتصفح بعد الإرسال",

    // Step 2 validation errors
    errNoCandidates: "أضف سيرة ذاتية واحدة على الأقل (وحتى 10 كحد أقصى) قبل الفحص.",
    errTooManyCandidates: "الحد الأقصى 10 سير ذاتية في الطلب الواحد.",
    errUnsupportedExt: "صيغة الملف \"{name}\" غير مدعومة. الصيغ المسموحة: ‎.pdf, .docx, .txt.",
    errFileTooLarge: "حجم الملف \"{name}\" يتجاوز الحد الأقصى 5 ميجابايت ({size}).",
    errFileEmpty: "الملف \"{name}\" فارغ (0 بايت).",
    errTotalTooLarge: "إجمالي حجم الملفات يتجاوز الحد الأقصى 20 ميجابايت ({size} / 20 ميجابايت).",
    errCandidateMissingContent: "مرشح #{num}: اختر ملفاً أو الصق نص السيرة الذاتية.",
    errCandidateTextTooLarge: "مرشح #{num}: النص الملصق يتجاوز 5 ميجابايت.",
    errFileReadFailed: "تعذرت قراءة الملف \"{name}\" في المتصفح.",

    // Step 3: Loading & Errors
    loadingTitle: "جارٍ فحص السير الذاتية...",
    loadingSubtitle: "استخراج النصوص، مطابقة المهارات، وحساب الدرجات التفصيلية.",
    errorBannerTitle: "تعذر إكمال الفحص",
    retryBtn: "إعادة المحاولة",
    techDetailsToggle: "التفاصيل التقنية",
    errTimeout: "انتهت مهلة الطلب بعد 90 ثانية. قد يكون الخادم مشغولاً — يمكنك إعادة المحاولة.",
    errNetwork: "خطأ في الشبكة: تعذر الاتصال بالخادم. تأكد من تشغيل Flask.",
    errPayloadTooLarge: "تم رفض الطلب (HTTP 413): الحجم يتجاوز حد الخادم البالغ 32 ميجابايت.",
    errUnexpected: "تعذر إتمام طلب فحص السير الذاتية.",

    // Friendly backend error mappings
    friendlyInvalidPdf: "الملف {name} ليس ملف PDF صالحاً. ارفع ملف PDF حقيقياً أو استخدم ‎.txt أو ‎.docx.",
    friendlyCorruptPdf: "تعذرت قراءة {name} لأن ملف PDF يبدو تالفاً.",
    friendlyLockedPdf: "الملف {name} محمي بكلمة مرور. أزل الحماية ثم أعد رفعه.",
    friendlyScannedPdf: "الملف {name} لا يحتوي على نص قابل للاستخراج (يبدو ممسوحاً ضوئياً كصورة). ارفع ملف PDF نصياً أو ‎.docx أو ‎.txt.",
    friendlyInvalidDocx: "الملف {name} ليس مستند Word (‎.docx) صالحاً. أعد حفظه بصيغة ‎.docx أو ‎.pdf أو ‎.txt.",
    friendlyEmptyFile: "الملف {name} لا يحتوي على نص سيرة ذاتية مقروء.",
    friendlyBadTxtEncoding: "تعذرت قراءة {name} كنص عادي. احفظه بترميز UTF-8 أو بصيغة ‎.pdf أو ‎.docx.",
    friendlyUnsupportedFile: "صيغة الملف {name} غير مدعومة. استخدم ‎.pdf أو ‎.docx أو ‎.txt.",
    friendlyAllCvsFailed: "تعذرت معالجة جميع السير الذاتية المرسلة. راجع حالة الملفات وحاول مجدداً.",
    friendlyBadJobDesc: "يرجى مراجعة متطلبات الوظيفة في الخطوة 1 (العنوان، الوصف، ومهارة مطلوبة واحدة على الأقل).",
    friendlyBadWeights: "يجب أن يكون مجموع أوزان التقييم 100%.",
    friendlyGenericFileError: "تعذرت معالجة {name}. تحقق من صيغة الملف ومحتواه.",

    // Step 3: Results & Weights Used
    advisoryTitle: "تنبيه استرشادي مهم",
    advisoryFallback: "نتائج الفحص والتوصيات استرشادية فقط. القرار النهائي يعود للمراجع البشري.",
    statsSubmitted: "المُرسَل",
    statsEvaluated: "تم تقييمها",
    statsFailed: "تعذرت معالجتها",
    statsJobTitle: "الوظيفة",

    configSummaryTitle: "إعدادات التقييم المستخدمة",
    configWeightsSourceDefault: "الأوزان الافتراضية",
    configWeightsSourceCustom: "أوزان مخصصة",
    configThresholdLabel: "الحد الأدنى لدرجة الترشيح",
    configThresholdNone: "غير محدد (استخدام الحدود الاسترشادية القياسية)",
    configJobLevelLabel: "مستوى الوظيفة المختار",
    aiToggleLabel: "استخدام ملخص بالذكاء الاصطناعي (اختياري)",
    aiToggleHint: "عند التفعيل يُرسل نص السيرة الذاتية (بعد إزالة البريد والهاتف والروابط) إلى خدمة ذكاء اصطناعي خارجية. الدرجة والترتيب والمهارات لا تتأثر أبدًا.",
    aiSummaryHeading: "ملخص بالذكاء الاصطناعي",
    aiAdvisoryLabel: "مُولَّد بالذكاء الاصطناعي، استرشادي فقط. راجعه قبل الاعتماد.",
    aiStrengthsHeading: "نقاط القوة (ذكاء اصطناعي)",
    aiUnavailable: "خدمة الملخص بالذكاء الاصطناعي غير متاحة حاليًا، وتم عرض النتيجة العادية.",

    rankedSectionTitle: "ترتيب المرشحين",
    sortLabel: "الترتيب",
    sortScoreDesc: "الدرجة: من الأعلى إلى الأقل",
    sortScoreAsc: "الدرجة: من الأقل إلى الأعلى",
    filterRecLabel: "التوصية",
    filterAll: "جميع التوصيات",
    filterMinScoreLabel: "الحد الأدنى للدرجة",
    noMatchingFilter: "لا يوجد مرشحون يطابقون التصفية الحالية.",

    colRank: "الترتيب",
    colCandidate: "المرشح",
    colScore: "الدرجة",
    colRecommendation: "التوصية",
    colSkillsCount: "المهارات (مطابقة / مفقودة)",
    colAction: "التفاصيل",
    viewDetailsBtn: "عرض التقرير",
    viewingBtn: "قيد العرض",

    recRecommended: "موصى به للمقابلة",
    recConsider: "يُنظر فيه مع تحفظات",
    recNeedsReview: "يحتاج مراجعة بشرية",

    detailSectionTitle: "تقرير تقييم المرشح",
    detailDisplayOnlyNotice: "استخراج بيانات التواصل تقريبي للعرض فقط ولا يدخل في حساب الدرجة.",
    fieldName: "الاسم",
    fieldEmail: "البريد الإلكتروني",
    fieldPhone: "الهاتف",
    fieldLanguage: "اللغة المكتشفة",
    fieldExperience: "الخبرة المقدرة",
    expApproxNote: "تقدير تقريبي مستخلص من التواريخ وعبارات الخبرة الواردة في السيرة الذاتية.",
    expUnknown: "تعذر تحديدها",
    notFoundValue: "غير متوفر",
    langEn: "الإنجليزية",
    langAr: "العربية",
    langMixed: "مختلط (عربي وإنجليزي)",
    langUnknown: "غير معروفة",

    summaryHeading: "الملخص",
    breakdownHeading: "تفصيل الدرجة",
    colCriterion: "المعيار",
    colWeight: "الوزن",
    colRawScore: "الدرجة الخام",
    colWeightedPts: "النقاط الموزونة",
    colStatus: "الحالة",
    colExplanation: "التوضيح",
    critRequiredSkills: "المهارات المطلوبة",
    critExperience: "الخبرة",
    critNiceToHave: "المهارات الإضافية",
    critRoleRelevance: "ملاءمة الدور",
    statusEvaluated: "مُقيَّم",
    statusUnknown: "غير محدد",
    statusNotApplicable: "غير منطبق",

    matchedSkillsHeading: "المهارات المطلوبة المطابقة",
    missingSkillsHeading: "المهارات المطلوبة المفقودة",
    niceMatchedHeading: "المهارات الإضافية المطابقة",
    niceMissingHeading: "المهارات الإضافية المفقودة",
    noneItem: "لا يوجد",
    strengthsHeading: "نقاط القوة",
    weaknessesHeading: "الفجوات والملاحظات",

    failedSectionTitle: "ملفات تعذرت معالجتها",
    colLabel: "التسمية",
    colFilename: "اسم الملف",
    colReason: "السبب",
    newScreeningBtn: "بدء فحص جديد",
    backToCvsBtn: "العودة إلى السير الذاتية",

    plurals: {
      years: {
        zero: "0 سنوات",
        one: "سنة واحدة",
        two: "سنتان",
        few: "{n} سنوات",
        many: "{n} سنة",
        other: "{n} سنة",
      },
      skills: {
        zero: "0 مهارات",
        one: "مهارة واحدة",
        two: "مهارتان",
        few: "{n} مهارات",
        many: "{n} مهارة",
        other: "{n} مهارة",
      },
      candidates: {
        zero: "0 مرشحين",
        one: "مرشح واحد",
        two: "مرشحان",
        few: "{n} مرشحين",
        many: "{n} مرشحاً",
        other: "{n} مرشح",
      },
    },
  },
};

export function formatMessage(template, vars = {}) {
  return String(template).replace(/\{(\w+)\}/g, (_, key) =>
    Object.prototype.hasOwnProperty.call(vars, key) ? String(vars[key]) : ""
  );
}

/**
 * Resolve English (one / other) and Arabic (0, 1, 2, 3-10, 11-99, 100+) plural forms.
 */
export function selectPluralCategory(lang, count) {
  const num = Number(count);
  if (lang === "ar") {
    if (!Number.isInteger(num) || num < 0) return "other";
    if (num === 0) return "zero";
    if (num === 1) return "one";
    if (num === 2) return "two";
    const mod100 = num % 100;
    if (mod100 >= 3 && mod100 <= 10) return "few";
    if (mod100 >= 11 && mod100 <= 99) return "many";
    return "other";
  }
  if (num === 0) return "zero";
  if (num === 1) return "one";
  return "other";
}

export function formatPlural(lang, domain, count) {
  const dict = TRANSLATIONS[lang] || TRANSLATIONS.en;
  const forms = dict.plurals?.[domain] || TRANSLATIONS.en.plurals?.[domain];
  if (!forms) return String(count);
  const category = selectPluralCategory(lang, count);
  const template = forms[category] ?? forms.other ?? "{n}";
  return formatMessage(template, { n: count });
}
