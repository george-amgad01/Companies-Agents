/* Onboarding Portal frontend
   Connects to /api/* backend which wraps OnboardingBuddy.
*/
(function () {
  'use strict';

  var messagesEl = document.getElementById('messages');
  var composerForm = document.getElementById('composerForm');
  var questionInput = document.getElementById('questionInput');
  var sendBtn = document.getElementById('sendBtn');
  var charCount = document.getElementById('charCount');
  var traceToggle = document.getElementById('traceToggle');
  var detailsBody = document.getElementById('detailsBody');
  var detailsMeta = document.getElementById('detailsMeta');
  var detailsBadge = document.getElementById('detailsBadge');
  var profileCard = document.getElementById('profileCard');
  var statusDot = document.getElementById('statusDot');
  var statusText = document.getElementById('statusText');
  var llmMode = document.getElementById('llmMode');
  var welcomeTime = document.getElementById('welcomeTime');
  var handoffsBody = document.getElementById('handoffsBody');
  var refreshHandoffsBtn = document.getElementById('refreshHandoffsBtn');
  var userSelect = document.getElementById('userSelect');

  var currentUserId = localStorage.getItem('onboarding_user_id') || '';

  var selectedDetails = null;
  var isSending = false;

  function escapeHtml(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function fmtTime(d) {
    try {
      return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    } catch (e) {
      return '';
    }
  }

  function nowTime() { return fmtTime(new Date()); }

  function setStatus(ok, text) {
    statusDot.className = 'status-dot ' + (ok ? 'ok' : 'error');
    statusText.textContent = text;
  }

  function autoGrow() {
    questionInput.style.height = 'auto';
    var h = Math.min(questionInput.scrollHeight, 180);
    questionInput.style.height = h + 'px';
  }

  function updateCharCount() {
    charCount.textContent = questionInput.value.length + ' / 2000';
  }

  function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function formatAnswer(text) {
    // Escape first, then add light formatting (paragraphs + bold markers).
    var safe = escapeHtml(text || '');
    // Bold **text**
    safe = safe.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    // Split into paragraphs on double newlines, keep single newlines as <br>
    var parts = safe.split(/\n{2,}/).map(function (p) {
      return '<p>' + p.replace(/\n/g, '<br>') + '</p>';
    });
    return parts.join('');
  }

  function confidenceClass(v) {
    if (v >= 0.7) return '';
    if (v >= 0.4) return 'low';
    return 'very-low';
  }

  function confidenceLabel(v) {
    if (v >= 0.75) return 'High';
    if (v >= 0.45) return 'Moderate';
    if (v > 0) return 'Low';
    return 'None';
  }

  function renderProfile(profile) {
    if (!profile) {
      profileCard.innerHTML = '<div class="profile-loading">Profile unavailable.</div>';
      return;
    }
    var mgr = profile.manager || {};
    var prev = profile.previous_owner || {};
    var buddy = profile.buddy || null;
    var html = '';
    html += '<div class="profile-name">' + escapeHtml(profile.name || 'Employee') + '</div>';
    html += '<div class="profile-role">' + escapeHtml(profile.role || '') + '</div>';
    html += '<div class="profile-meta">';
    html += metaRow('Team', profile.team || '—');
    html += metaRow('Start date', profile.start_date || '—');
    html += metaRow('Manager', (mgr.name || '—') + (mgr.email ? ' (' + mgr.email + ')' : ''));
    if (prev.name) {
      html += metaRow('Previous owner', prev.name + (prev.left_date ? ' (left ' + prev.left_date + ')' : ''));
    }
    if (buddy && buddy.name) {
      html += metaRow('Buddy', buddy.name + (buddy.email ? ' (' + buddy.email + ')' : ''));
    }
    html += '</div>';
    profileCard.innerHTML = html;
  }

  function metaRow(label, value) {
    return '<div class="profile-meta-row">' +
      '<div class="profile-meta-label">' + escapeHtml(label) + '</div>' +
      '<div class="profile-meta-value">' + escapeHtml(value) + '</div>' +
    '</div>';
  }

  function addUserMessage(text) {
    var wrap = document.createElement('div');
    wrap.className = 'message user';
    wrap.innerHTML =
      '<div class="message-avatar" aria-hidden="true">ME</div>' +
      '<div class="message-body">' +
        '<div class="message-meta">' +
          '<span class="message-author">You</span>' +
          '<span class="message-time">' + escapeHtml(nowTime()) + '</span>' +
        '</div>' +
        '<div class="message-content"><p>' + escapeHtml(text).replace(/\n/g, '<br>') + '</p></div>' +
      '</div>';
    messagesEl.appendChild(wrap);
    scrollToBottom();
  }

  function addTypingMessage() {
    var wrap = document.createElement('div');
    wrap.className = 'message assistant';
    wrap.id = 'typingMessage';
    wrap.innerHTML =
      '<div class="message-avatar" aria-hidden="true">OB</div>' +
      '<div class="message-body">' +
        '<div class="message-meta">' +
          '<span class="message-author">Onboarding Buddy</span>' +
          '<span class="message-time">' + escapeHtml(nowTime()) + '</span>' +
        '</div>' +
        '<div class="message-content"><div class="typing" aria-label="Assistant is typing"><span></span><span></span><span></span></div></div>' +
      '</div>';
    messagesEl.appendChild(wrap);
    scrollToBottom();
    return wrap;
  }

  function removeTypingMessage() {
    var el = document.getElementById('typingMessage');
    if (el && el.parentNode) el.parentNode.removeChild(el);
  }

  function addAssistantMessage(result, isError) {
    var wrap = document.createElement('div');
    wrap.className = 'message assistant';
    var contentHtml = '';
    var footerHtml = '';

    if (isError) {
      contentHtml = '<div class="inline-error">' + escapeHtml(result.error || 'Something went wrong.') + '</div>';
    } else {
      contentHtml = formatAnswer(result.answer || '');
      footerHtml = buildFooter(result);
    }

    var detailsId = 'details-' + Date.now() + '-' + Math.floor(Math.random() * 10000);
    wrap.innerHTML =
      '<div class="message-avatar" aria-hidden="true">OB</div>' +
      '<div class="message-body">' +
        '<div class="message-meta">' +
          '<span class="message-author">Onboarding Buddy</span>' +
          '<span class="message-time">' + escapeHtml(nowTime()) + '</span>' +
        '</div>' +
        '<div class="message-content">' + contentHtml + '</div>' +
        (footerHtml ? '<div class="message-footer">' + footerHtml +
          '<button class="link-btn" data-details-id="' + escapeHtml(detailsId) + '">View details</button>' +
        '</div>' : '') +
      '</div>';

    // Store details payload on the button via closure by mapping.
    messagesEl.appendChild(wrap);
    if (!isError) {
      var btn = wrap.querySelector('[data-details-id]');
      if (btn) {
        btn._details = result;
        btn.addEventListener('click', function () {
          renderDetails(btn._details);
          switchView('details');
        });
      }
      // Store details for the details page (no auto-switch; keeps chat clean)
      renderDetails(result);
      if (detailsBadge) detailsBadge.style.display = 'inline-flex';
    }
    scrollToBottom();
  }

  function buildFooter(result) {
    var badges = [];
    var conf = typeof result.confidence === 'number' ? result.confidence : 0;
    var confPct = Math.round(conf * 100);
    var confCls = conf >= 0.7 ? 'badge-ok' : (conf >= 0.4 ? 'badge-warn' : 'badge-danger');
    badges.push('<span class="badge ' + confCls + '">Confidence ' + confPct + '%</span>');

    var sources = result.sources || [];
    if (sources.length > 0) {
      badges.push('<span class="badge badge-source">' + sources.length + ' source' + (sources.length === 1 ? '' : 's') + '</span>');
    } else {
      badges.push('<span class="badge badge-neutral">No document sources</span>');
    }

    var handoffs = result.handoffs || [];
    if (handoffs.length > 0) {
      badges.push('<span class="badge badge-warn">Handoff required</span>');
    }

    if (result.grounded === false) {
      badges.push('<span class="badge badge-danger">Not fully grounded</span>');
    }

    return badges.join('');
  }

  function renderDetails(result) {
    selectedDetails = result;
    if (!result) {
      if (detailsMeta) detailsMeta.textContent = 'No response selected';
      detailsBody.innerHTML = '<div class="empty-details"><p class="empty-title">No response selected yet</p><p class="empty-text">Ask a question in the chat, then open this page to see the supporting sources, confidence, and any required handoff.</p></div>';
      return;
    }

    if (detailsMeta) {
      var shortQ = (result.question || 'Response').toString();
      if (shortQ.length > 70) shortQ = shortQ.slice(0, 67) + '...';
      detailsMeta.textContent = 'Latest: ' + shortQ;
    }
    if (detailsBadge) detailsBadge.style.display = 'none';

    var conf = typeof result.confidence === 'number' ? result.confidence : 0;
    var confPct = Math.round(conf * 100);
    var fillClass = confidenceClass(conf);
    var html = '<div class="details-grid">';

    // Confidence
    html += '<div class="detail-section">';
    html += '<span class="detail-label">Confidence</span>';
    html += '<div class="confidence-row">';
    html +=   '<div class="confidence-bar"><div class="confidence-fill ' + fillClass + '" style="width:' + confPct + '%"></div></div>';
    html +=   '<div class="confidence-num">' + confPct + '%</div>';
    html += '</div>';
    html += '<div style="margin-top:8px;font-size:12px;color:#6a7a89;">' + escapeHtml(confidenceLabel(conf)) + ' confidence based on retrieval match.</div>';
    html += '</div>';

    // Meta
    html += '<div class="detail-section">';
    html += '<span class="detail-label">Answer info</span>';
    html += '<div class="kv-list">';
    html += kv('Grounded', result.grounded ? 'Yes' : 'No');
    html += kv('Language', result.answer_language || '?');
    html += kv('Query source', result.query_source || '?');
    html += kv('General answer', result.general_answer ? 'Yes' : 'No');
    html += '</div>';
    html += '</div>';

    // Intents
    html += '<div class="detail-section">';
    html += '<span class="detail-label">Detected intents</span>';
    var intents = result.intents || [];
    if (intents.length) {
      html += '<div class="pill-list">' + intents.map(function (i) { return '<span class="pill">' + escapeHtml(i) + '</span>'; }).join('') + '</div>';
    } else {
      html += '<div class="muted-note">No intents reported.</div>';
    }
    html += '</div>';

    // Flags
    html += '<div class="detail-section">';
    html += '<span class="detail-label">Flags</span>';
    var flags = result.flags || [];
    if (flags.length) {
      html += '<div class="pill-list">' + flags.map(function (f) { return '<span class="pill warn">' + escapeHtml(String(f)) + '</span>'; }).join('') + '</div>';
    } else {
      html += '<div class="muted-note">No flags.</div>';
    }
    html += '</div>';

    // Sources
    html += '<div class="detail-section full-width">';
    html += '<span class="detail-label">Sources</span>';
    var sources = result.sources || [];
    if (sources.length) {
      html += '<div class="source-list">' + sources.map(function (s) { return '<div class="source-item">' + escapeHtml(s) + '</div>'; }).join('') + '</div>';
    } else {
      html += '<div class="muted-note">No document sources were used for this answer.</div>';
    }
    html += '</div>';

    // Handoffs
    html += '<div class="detail-section full-width">';
    html += '<span class="detail-label">Handoffs</span>';
    var handoffs = result.handoffs || [];
    if (handoffs.length) {
      html += handoffs.map(function (h) {
        var hType = h.type || h.category || 'handoff';
        var hTarget = h.target || (Array.isArray(h.recipients) ? h.recipients.map(function(r){ return (r && (r.name || r.email)) ? (r.name || r.email) : String(r); }).join(', ') : '?');
        var hReason = h.reason || h.summary || '';
        return '<div class="handoff-card">' +
          '<div class="handoff-type">' + escapeHtml(String(hType)) + '</div>' +
          '<div class="handoff-target"><strong>Route to:</strong> ' + escapeHtml(String(hTarget)) + '</div>' +
          (hReason ? '<div class="handoff-reason">' + escapeHtml(String(hReason)) + '</div>' : '') +
          (h.note ? '<div class="handoff-note">' + escapeHtml(String(h.note)) + '</div>' : '') +
        '</div>';
      }).join('');
    } else {
      html += '<div class="muted-note">No handoff required.</div>';
    }
    html += '</div>';

    // English query / mapping
    if (result.english_query && result.english_query !== result.question) {
      html += '<div class="detail-section full-width">';
      html += '<span class="detail-label">Interpreted query (EN)</span>';
      html += '<div class="detail-value mono">' + escapeHtml(result.english_query) + '</div>';
      html += '</div>';
    }
    var mapping = result.mapping || [];
    if (mapping.length) {
      html += '<div class="detail-section full-width">';
      html += '<span class="detail-label">Query mapping</span>';
      html += '<div class="detail-value mono">' + escapeHtml(mapping.join('\n')) + '</div>';
      html += '</div>';
    }

    // Trace
    var trace = result.trace || [];
    if (trace.length) {
      html += '<div class="detail-section full-width">';
      html += '<span class="detail-label">Reasoning trace</span>';
      html += '<div class="trace-list">' + trace.map(function (t) {
        var kind = (t.kind || 'step').toLowerCase();
        return '<div class="trace-item kind-' + escapeHtml(kind) + '">' +
          '<div class="trace-kind">' + escapeHtml(kind) + '</div>' +
          '<div class="trace-text">' + escapeHtml(t.text || '') + '</div>' +
        '</div>';
      }).join('') + '</div>';
      html += '</div>';
    }

    html += '</div>';
    detailsBody.innerHTML = html;
  }

  function kv(k, v) {
    return '<div class="kv"><span class="kv-k">' + escapeHtml(k) + '</span><span class="kv-v">' + escapeHtml(String(v)) + '</span></div>';
  }
  async function askQuestion(question) {
    var q = (question || '').trim();
    if (!q || isSending) return;

    isSending = true;
    sendBtn.disabled = true;
    addUserMessage(q);
    questionInput.value = '';
    updateCharCount();
    autoGrow();
    addTypingMessage();

    try {
      var resp = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question: q,
          include_trace: !!traceToggle.checked,
          user_id: currentUserId || null
        })
      });

      var payload = null;
      var text = await resp.text();
      try { payload = JSON.parse(text); } catch (e) { payload = null; }

      removeTypingMessage();

      if (!resp.ok) {
        var msg = (payload && (payload.detail || payload.error)) || ('Request failed (' + resp.status + ')');
        addAssistantMessage({ error: msg }, true);
        return;
      }

      var result = payload && payload.result ? payload.result : null;
      if (!result) {
        addAssistantMessage({ error: 'Empty response from server.' }, true);
        return;
      }
      addAssistantMessage(result, false);
    } catch (err) {
      removeTypingMessage();
      addAssistantMessage({ error: 'Could not reach the backend. Make sure the server is running. (' + (err && err.message ? err.message : 'network error') + ')' }, true);
    } finally {
      isSending = false;
      sendBtn.disabled = false;
      questionInput.focus();
    }
  }

  async function loadHealth() {
    try {
      var resp = await fetch('/api/health', { cache: 'no-store' });
      var data = await resp.json();
      if (data && data.agent_ready) {
        setStatus(true, 'Agent ready');
      } else {
        setStatus(false, 'Agent unavailable');
      }
      var mode = (data && data.llm_provider) ? data.llm_provider : 'offline';
      llmMode.textContent = mode === 'offline' ? 'Offline' : mode;
      return data;
    } catch (e) {
      setStatus(false, 'Backend offline');
      llmMode.textContent = '—';
      return null;
    }
  }

  async function loadProfile() {
    try {
      var url = '/api/profile';
      if (currentUserId) url += '?user_id=' + encodeURIComponent(currentUserId);
      var resp = await fetch(url, { cache: 'no-store' });
      var data = await resp.json();
      if (data && data.ok && data.profile) {
        renderProfile(data.profile);
        if (data.user_id) currentUserId = data.user_id;
      } else {
        renderProfile(null);
      }
    } catch (e) {
      renderProfile(null);
    }
  }

  async function loadUsers() {
    if (!userSelect) return;
    try {
      var resp = await fetch('/api/users', { cache: 'no-store' });
      var data = await resp.json();
      var users = (data && data.users) ? data.users : [];
      if (!users.length) {
        userSelect.innerHTML = '<option value="">No employees found</option>';
        return;
      }
      var stored = localStorage.getItem('onboarding_user_id') || '';
      var defaultId = (data && data.current_user_id) ? data.current_user_id : users[0].id;
      var selected = stored && users.some(function(u){ return u.id === stored; }) ? stored : defaultId;
      currentUserId = selected;
      localStorage.setItem('onboarding_user_id', selected);
      userSelect.innerHTML = users.map(function(u){
        var label = u.name + ' ? ' + (u.role || 'Employee');
        if (u.department) label += ' (' + u.department + ')';
        return '<option value="' + escapeHtml(u.id) + '"' + (u.id === selected ? ' selected' : '') + '>' + escapeHtml(label) + '</option>';
      }).join('');
    } catch (e) {
      userSelect.innerHTML = '<option value="">Could not load employees</option>';
    }
  }

  function renderHandoffs(items) {
    if (!items || !items.length) {
      handoffsBody.innerHTML =
        '<div class="empty-details" style="padding:30px 10px;">' +
          '<div class="empty-icon" aria-hidden="true"><svg width="28" height="28" viewBox="0 0 24 24" fill="none"><path d="M8 7h8M8 12h8M8 17h5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><path d="M4 7h.01M4 12h.01M4 17h.01" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg></div>' +
          '<p class="empty-title">No handoff requests</p>' +
          '<p class="empty-text">When a request needs human action (access, approvals, formal emails), it will be logged here.</p>' +
        '</div>';
      return;
    }

    var html = '<div class="handoff-log-list">';
    items.forEach(function (item) {
      if (item.raw) {
        html += '<div class="handoff-log-item"><div class="detail-value mono">' + escapeHtml(item.raw) + '</div></div>';
        return;
      }
      var title = (item.request && item.request.type) ? item.request.type : 'Handoff';
      var ts = item.timestamp || '—';
      var req = item.request || {};
      html += '<div class="handoff-log-item">';
      html +=   '<div class="handoff-log-top">';
      html +=     '<div class="handoff-log-title">' + escapeHtml(title) + '</div>';
      html +=     '<div class="handoff-log-time">' + escapeHtml(ts) + '</div>';
      html +=   '</div>';
      html +=   '<div class="handoff-log-grid">';
      html +=     row('Target', req.target || '—');
      html +=     row('Reason', req.reason || '—');
      html +=     row('Question', item.question || '—');
      html +=     row('User', item.user || '—');
      if (req.note) html += row('Note', req.note);
      html +=   '</div>';
      html += '</div>';
    });
    html += '</div>';
    handoffsBody.innerHTML = html;
  }

  function row(k, v) {
    return '<div class="handoff-log-k">' + escapeHtml(k) + '</div>' +
           '<div class="handoff-log-v">' + escapeHtml(v) + '</div>';
  }

  async function loadHandoffs() {
    handoffsBody.innerHTML = '<div class="empty-details"><p class="empty-title">Loading…</p><p class="empty-text">Fetching handoff log.</p></div>';
    try {
      var resp = await fetch('/api/handoffs?limit=50', { cache: 'no-store' });
      var data = await resp.json();
      if (data && data.ok) {
        renderHandoffs(data.items || []);
      } else {
        handoffsBody.innerHTML = '<div class="empty-details"><p class="empty-title">Could not load handoffs</p><p class="empty-text">' + escapeHtml((data && data.detail) || 'Unknown error') + '</p></div>';
      }
    } catch (e) {
      handoffsBody.innerHTML = '<div class="empty-details"><p class="empty-title">Could not load handoffs</p><p class="empty-text">' + escapeHtml(e.message || 'Network error') + '</p></div>';
    }
  }

  function switchView(name) {
    var navItems = document.querySelectorAll('.nav-item[data-view]');
    navItems.forEach(function (btn) {
      btn.classList.toggle('active', btn.getAttribute('data-view') === name);
    });
    document.querySelectorAll('.view').forEach(function (v) {
      v.classList.toggle('active', v.id === 'view-' + name);
    });

    var title = document.getElementById('pageTitle');
    var sub = document.getElementById('pageSubtitle');
    if (name === 'handoffs') {
      title.textContent = 'Handoff Requests';
      sub.textContent = 'Review actions that were routed for human approval or execution.';
      loadHandoffs();
    } else if (name === 'details') {
      title.textContent = 'Response Details';
      sub.textContent = 'Sources, confidence, handoff status, and reasoning trace for the selected answer.';
      if (detailsBadge) detailsBadge.style.display = 'none';
    } else {
      title.textContent = 'Onboarding Assistant';
      sub.textContent = 'Ask about your role, first-week plan, access, policies, projects, and who to contact.';
    }
  }

  function bindEvents() {
    composerForm.addEventListener('submit', function (e) {
      e.preventDefault();
      askQuestion(questionInput.value);
    });

    questionInput.addEventListener('input', function () {
      updateCharCount();
      autoGrow();
    });

    questionInput.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        askQuestion(questionInput.value);
      }
    });

    document.querySelectorAll('.suggestion[data-q]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var q = btn.getAttribute('data-q') || '';
        questionInput.value = q;
        updateCharCount();
        autoGrow();
        askQuestion(q);
      });
    });

    document.querySelectorAll('.nav-item[data-view]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        switchView(btn.getAttribute('data-view'));
      });
    });

    refreshHandoffsBtn.addEventListener('click', function () {
      loadHandoffs();
    });

    if (userSelect) {
      userSelect.addEventListener('change', function () {
        currentUserId = userSelect.value || '';
        localStorage.setItem('onboarding_user_id', currentUserId);
        loadProfile();
        // clear details panel context (it belonged to previous user/session view)
        renderDetails(null);
        if (detailsBadge) detailsBadge.style.display = 'none';
      });
    }
  }

  function init() {
    welcomeTime.textContent = nowTime();
    updateCharCount();
    autoGrow();
    bindEvents();
    loadHealth();
    loadUsers().then(function(){ return loadProfile(); });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

})();
