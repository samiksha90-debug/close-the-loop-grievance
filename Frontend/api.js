/* Close the Loop — Central Frontend API Service */
(function () {
  var DEFAULT_API_BASE = 'http://127.0.0.1:8000/api/v1';
  var TOKEN_KEY = 'ctl_token';
  var USER_KEY = 'ctl_user';

  function getApiBase() {
    if (window.CTL_API_BASE) return window.CTL_API_BASE.replace(/\/+$/, '');
    try {
      var custom = localStorage.getItem('ctl_api_base');
      if (custom) return custom.replace(/\/+$/, '');
    } catch (e) {}
    return DEFAULT_API_BASE;
  }

  function getBackendOrigin() {
    return getApiBase().replace(/\/api\/v1$/, '');
  }

  function getToken() {
    try {
      return localStorage.getItem(TOKEN_KEY) || '';
    } catch (e) {
      return '';
    }
  }

  function getUser() {
    try {
      var raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (e) {
      return null;
    }
  }

  function saveSession(token, user) {
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token);
      if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
    } catch (e) {}
  }

  function clearSession() {
    var keys = [TOKEN_KEY, USER_KEY, 'ctl_preview_role', 'authToken', 'userRole', 'ctl_last_grievance'];
    keys.forEach(function (k) {
      try { localStorage.removeItem(k); } catch (e) {}
    });
  }

  function isMobilePage() {
    var path = (window.location.pathname || '').toLowerCase();
    if (path.indexOf('desktop') !== -1) return false;
    return true;
  }

  function getLoginUrl() {
    var path = (window.location.pathname || '').toLowerCase();
    var inSubdir =
      path.indexOf('/citizen/') !== -1 ||
      path.indexOf('/officer/') !== -1 ||
      path.indexOf('/admin/') !== -1;
    var prefix = inSubdir ? '../' : '';
    return prefix + (isMobilePage() ? 'login_registration_mobile_linked.html' : 'login_registration_desktop_linked.html');
  }

  function getDashboardUrl(role) {
    var r = (role || 'citizen').toLowerCase();
    var mobile = isMobilePage();
    if (r === 'admin') {
      return mobile ? 'admin/admin_dashboard.html' : 'admin/admin_dashboard_desktop.html';
    }
    if (r === 'officer') {
      return mobile ? 'officer/officer_dashboard.html' : 'officer/officer_dashboard_desktop.html';
    }
    return mobile ? 'citizen/citizen_home_dashboard.html' : 'citizen/citizen_home_dashboard_desktop.html';
  }

  function extractError(data, status) {
    if (!data) return 'Request failed (HTTP ' + status + ')';
    if (typeof data.detail === 'string') return data.detail;
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      var first = data.detail[0];
      var field = Array.isArray(first.loc) ? first.loc[first.loc.length - 1] : '';
      return (field ? field + ': ' : '') + (first.msg || 'Validation error');
    }
    if (data.message) return data.message;
    return 'Request failed (HTTP ' + status + ')';
  }

  async function request(endpoint, options) {
    options = options || {};
    var url = getApiBase() + (endpoint.charAt(0) === '/' ? endpoint : '/' + endpoint);
    var headers = Object.assign({}, options.headers || {});
    var token = getToken();
    if (token && !options.skipAuth) {
      headers['Authorization'] = 'Bearer ' + token;
    }

    var isFormData = options.body instanceof FormData;
    if (options.body && !isFormData && !headers['Content-Type']) {
      headers['Content-Type'] = 'application/json';
    }

    var response;
    try {
      response = await fetch(url, {
        method: options.method || 'GET',
        headers: headers,
        body: options.body
          ? isFormData
            ? options.body
            : JSON.stringify(options.body)
          : undefined
      });
    } catch (networkErr) {
      var err = new Error('Cannot reach backend API at ' + getBackendOrigin() + '. Ensure the FastAPI server is running.');
      err.status = 0;
      err.isNetworkError = true;
      throw err;
    }

    var contentType = response.headers.get('content-type') || '';
    var data = null;
    if (contentType.indexOf('application/json') !== -1) {
      data = await response.json().catch(function () { return null; });
    } else {
      var text = await response.text().catch(function () { return ''; });
      data = text ? { detail: text } : null;
    }

    if (!response.ok) {
      if (response.status === 401 && !options.skipAuth && !options.suppressRedirect) {
        clearSession();
        if (window.location.pathname.indexOf('login_registration_') === -1) {
          window.location.href = getLoginUrl() + '?expired=1';
        }
      }
      var apiErr = new Error(extractError(data, response.status));
      apiErr.status = response.status;
      apiErr.data = data;
      throw apiErr;
    }

    return data;
  }

  function showToast(message, type) {
    var existing = document.getElementById('ctl-api-toast');
    if (existing) existing.remove();
    var el = document.createElement('div');
    el.id = 'ctl-api-toast';
    el.setAttribute('role', 'status');
    el.setAttribute('aria-live', 'polite');
    var bg = type === 'error' ? '#B91C1C' : type === 'success' ? '#15803D' : '#0D2B5B';
    el.style.cssText =
      'position:fixed;top:16px;right:16px;z-index:10000;max-width:360px;' +
      'padding:12px 16px;border-radius:10px;color:#FFFFFF;background:' + bg + ';' +
      'font-family:system-ui,-apple-system,sans-serif;font-size:13px;font-weight:500;' +
      'box-shadow:0 8px 24px rgba(0,0,0,0.22);line-height:1.4;';
    el.textContent = message;
    document.body.appendChild(el);
    setTimeout(function () {
      if (el.parentNode) el.remove();
    }, 4500);
  }

  function requireAuth(expectedRoles) {
    var token = getToken();
    var user = getUser();
    if (!token) {
      window.location.href = getLoginUrl() + '?auth=required';
      return null;
    }
    if (expectedRoles && expectedRoles.length && user && user.role) {
      var role = user.role.toLowerCase();
      var allowed = expectedRoles.map(function (r) { return r.toLowerCase(); });
      if (allowed.indexOf(role) === -1 && role !== 'admin') {
        showToast('Access denied for role "' + role + '". Redirecting to login.', 'error');
        setTimeout(function () {
          window.location.href = getLoginUrl();
        }, 900);
        return null;
      }
    }
    return user;
  }

  function resolveFileUrl(fileUrl) {
    if (!fileUrl) return '';
    if (fileUrl.indexOf('http://') === 0 || fileUrl.indexOf('https://') === 0) return fileUrl;
    return getBackendOrigin() + (fileUrl.charAt(0) === '/' ? fileUrl : '/' + fileUrl);
  }

  function getInitials(name) {
    var parts = String(name || '').trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return 'U';
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0].charAt(0) + parts[parts.length - 1].charAt(0)).toUpperCase();
  }

  function hydrateProfileElements(user) {
    if (!user) return;
    var initials = getInitials(user.full_name || user.email || 'U');
    var role = (user.role || 'citizen').toLowerCase();
    var roleLabel = role === 'admin' ? 'Super Admin' : role === 'officer' ? 'Field Officer' : 'Verified Citizen';
    var deptText = user.department_name || (role === 'admin' ? 'Central Nodal Desk' : 'General Civic Desk');
    var wardText = user.ward || 'Not assigned';
    var empText = user.employee_id || ('#' + (role === 'admin' ? 'ADM' : role === 'officer' ? 'EMP' : 'CTZ') + '-' + (user.id || '000'));
    var metaText = role === 'citizen'
      ? (wardText + ' • Citizen ID ' + empText)
      : (empText + ' • ' + deptText + (user.ward ? ' • ' + user.ward : ''));

    function setAll(sel, val) {
      document.querySelectorAll(sel).forEach(function (el) {
        if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') el.value = val;
        else el.textContent = val;
      });
    }

    setAll('[data-ctl-user-name]', user.full_name || 'User');
    setAll('[data-ctl-user-initials]', initials);
    setAll('[data-ctl-user-email]', user.email || '');
    setAll('[data-ctl-user-mobile]', user.mobile || 'Not provided');
    setAll('[data-ctl-user-ward]', wardText);
    setAll('[data-ctl-user-dept]', deptText);
    setAll('[data-ctl-user-empid]', empText);
    setAll('[data-ctl-user-role]', roleLabel);
    setAll('[data-ctl-user-meta]', metaText);
  }

  window.CTL_API = {
    baseUrl: getApiBase,
    backendOrigin: getBackendOrigin,
    getToken: getToken,
    getUser: getUser,
    saveSession: saveSession,
    clearSession: clearSession,
    getLoginUrl: getLoginUrl,
    getDashboardUrl: getDashboardUrl,
    requireAuth: requireAuth,
    resolveFileUrl: resolveFileUrl,
    showToast: showToast,
    request: request,
    getInitials: getInitials,
    hydrateProfileElements: hydrateProfileElements,

    // Auth & OTP
    register: function (payload) {
      return request('/auth/register', { method: 'POST', body: payload, skipAuth: true });
    },
    login: function (email, password) {
      return request('/auth/login', { method: 'POST', body: { email: email, password: password }, skipAuth: true });
    },
    sendOtp: function (email, purpose) {
      return request('/auth/otp/send', { method: 'POST', body: { email: email, purpose: purpose || 'login' }, skipAuth: true });
    },
    verifyOtp: function (email, code, purpose) {
      return request('/auth/otp/verify', { method: 'POST', body: { email: email, code: code, purpose: purpose || 'login' }, skipAuth: true });
    },
    resetPassword: function (email, code, newPassword) {
      return request('/auth/password/reset', { method: 'POST', body: { email: email, code: code, new_password: newPassword }, skipAuth: true });
    },
    getMe: function () {
      return request('/auth/me');
    },
    updateMe: function (payload) {
      return request('/auth/me', { method: 'PATCH', body: payload }).then(function (updated) {
        if (updated && updated.id) {
          saveSession(getToken(), updated);
          hydrateProfileElements(updated);
        }
        return updated;
      });
    },

    // Public reference
    getDepartments: function () {
      return request('/departments', { skipAuth: true });
    },
    getPublicStats: function () {
      return request('/public/stats', { skipAuth: true });
    },

    // Grievances
    createGrievance: function (payload) {
      return request('/grievances', { method: 'POST', body: payload });
    },
    listGrievances: function (params) {
      var qs = [];
      if (params && params.status_filter) qs.push('status_filter=' + encodeURIComponent(params.status_filter));
      if (params && params.category) qs.push('category=' + encodeURIComponent(params.category));
      return request('/grievances' + (qs.length ? '?' + qs.join('&') : ''));
    },
    getGrievance: function (ref) {
      return request('/grievances/' + encodeURIComponent(ref));
    },
    trackGrievance: function (trackingId) {
      return request('/grievances/track/' + encodeURIComponent(trackingId), { skipAuth: true });
    },
    updateGrievanceStatus: function (ref, status, note) {
      return request('/grievances/' + encodeURIComponent(ref) + '/status', {
        method: 'PATCH',
        body: { status: status, note: note || '' }
      });
    },
    assignGrievance: function (ref, officerId, note) {
      return request('/grievances/' + encodeURIComponent(ref) + '/assign', {
        method: 'PATCH',
        body: { officer_id: officerId, note: note || '' }
      });
    },
    uploadEvidence: function (ref, file, evidenceType) {
      var fd = new FormData();
      fd.append('evidence_type', evidenceType || 'supporting');
      fd.append('file', file);
      return request('/grievances/' + encodeURIComponent(ref) + '/evidence', {
        method: 'POST',
        body: fd
      });
    },
    confirmResolution: function (ref, resolved, feedback, photoFile) {
      var fd = new FormData();
      fd.append('resolved', resolved ? 'true' : 'false');
      fd.append('feedback', feedback || '');
      if (photoFile) fd.append('photo', photoFile);
      return request('/grievances/' + encodeURIComponent(ref) + '/confirm', {
        method: 'POST',
        body: fd
      });
    },

    // Dashboards & Queues
    citizenDashboard: function () {
      return request('/citizen/dashboard');
    },
    officerDashboard: function () {
      return request('/officer/dashboard');
    },
    officerVerifications: function () {
      return request('/officer/verifications');
    },

    // Notifications
    listNotifications: function (unreadOnly) {
      return request('/notifications' + (unreadOnly ? '?unread_only=true' : ''));
    },
    markNotificationRead: function (id) {
      return request('/notifications/' + encodeURIComponent(id) + '/read', { method: 'PATCH' });
    },
    markAllNotificationsRead: function () {
      return request('/notifications/read-all', { method: 'PATCH' });
    },

    // Admin
    adminDashboard: function () {
      return request('/admin/dashboard');
    },
    adminAnalytics: function () {
      return request('/admin/analytics');
    },
    adminGetSLA: function () {
      return request('/admin/sla');
    },
    adminUpdateSLA: function (category, payload) {
      return request('/admin/sla/' + encodeURIComponent(category), { method: 'PUT', body: payload });
    },
    adminRunEscalations: function () {
      return request('/admin/sla/run-escalations', { method: 'POST' });
    },
    adminListUsers: function (role) {
      return request('/admin/users' + (role ? '?role=' + encodeURIComponent(role) : ''));
    },
    adminUpdateUserRole: function (userId, payload) {
      return request('/admin/users/' + encodeURIComponent(userId) + '/role', { method: 'PATCH', body: payload });
    },
    adminAuditLogs: function (limit) {
      return request('/admin/audit-logs?limit=' + encodeURIComponent(limit || 100));
    },
    adminVerifyLedger: function () {
      return request('/admin/audit-logs/verify');
    },
    adminExportAuditProof: function () {
      return request('/admin/audit-logs/export');
    },
    adminGrievanceAuditTrail: function (grievanceId) {
      return request('/admin/audit-logs/grievance/' + encodeURIComponent(grievanceId));
    },

    // AI (Google Gemini), Semantic Search & OpenStreetMap Location Intelligence
    aiStatus: function () {
      return request('/ai/status', { skipAuth: true });
    },
    aiAnalyze: function (payload) {
      return request('/ai/analyze', { method: 'POST', body: payload, skipAuth: true });
    },
    aiSimilar: function (query, limit) {
      return request('/ai/similar?q=' + encodeURIComponent(query) + '&limit=' + encodeURIComponent(limit || 5), { skipAuth: true });
    },
    aiChat: function (message, trackingId) {
      return request('/ai/chat', {
        method: 'POST',
        body: { message: message, tracking_id: trackingId || null },
        skipAuth: true
      });
    },
    aiReviewEvidence: function (evidenceId) {
      return request('/ai/evidence/' + encodeURIComponent(evidenceId) + '/review', { method: 'POST' });
    },
    osmGeocode: function (query) {
      return request('/ai/location/geocode?q=' + encodeURIComponent(query), { skipAuth: true });
    },
    osmReverseGeocode: function (lat, lon) {
      return request('/ai/location/reverse?lat=' + encodeURIComponent(lat) + '&lon=' + encodeURIComponent(lon), { skipAuth: true });
    }
  };

  document.addEventListener('click', function (e) {
    var link = e.target && e.target.closest ? e.target.closest('a[href*="login_registration_"]') : null;
    if (!link) return;
    var text = (link.textContent || '').toLowerCase();
    if (text.indexOf('logout') !== -1 || link.hasAttribute('data-ctl-logout')) {
      clearSession();
    }
  });
})();
