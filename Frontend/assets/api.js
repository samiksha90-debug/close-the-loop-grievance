/**
 * Incursion Frontend API Client
 * Shared fetch wrapper for FastAPI /api/v1 endpoints.
 */
(function (global) {
  const DEFAULT_BASE =
    global.location && global.location.origin && global.location.origin.startsWith("http")
      ? global.location.origin + "/api/v1"
      : "http://127.0.0.1:8000/api/v1";

  const TOKEN_KEY = "incursion_access_token";
  const ROLE_KEY = "incursion_actor_role";
  const ACTOR_TYPE_KEY = "incursion_actor_type";

  function getToken() {
    return global.localStorage ? global.localStorage.getItem(TOKEN_KEY) : null;
  }

  function getRole() {
    return global.localStorage ? global.localStorage.getItem(ROLE_KEY) : null;
  }

  function setSession(tokenData) {
    if (!global.localStorage) return;
    global.localStorage.setItem(TOKEN_KEY, tokenData.access_token);
    global.localStorage.setItem(ROLE_KEY, tokenData.role);
    global.localStorage.setItem(ACTOR_TYPE_KEY, tokenData.actor_type);
  }

  function clearSession() {
    if (!global.localStorage) return;
    global.localStorage.removeItem(TOKEN_KEY);
    global.localStorage.removeItem(ROLE_KEY);
    global.localStorage.removeItem(ACTOR_TYPE_KEY);
  }

  async function request(path, options) {
    const opts = options || {};
    const headers = Object.assign({}, opts.headers || {});
    const token = getToken();
    if (token) {
      headers["Authorization"] = "Bearer " + token;
    }
    if (opts.body && !(opts.body instanceof FormData) && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    const response = await fetch(DEFAULT_BASE + path, Object.assign({}, opts, { headers }));
    let data = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      data = await response.json();
    }
    if (!response.ok) {
      const msg = (data && data.detail) ? data.detail : ("Request failed (" + response.status + ")");
      throw new Error(msg);
    }
    return data;
  }

  global.IncursionAPI = {
    baseUrl: DEFAULT_BASE,
    getToken: getToken,
    getRole: getRole,
    setSession: setSession,
    clearSession: clearSession,
    request: request,
    loginCitizen: function (email, password) {
      return request("/auth/citizens/login", {
        method: "POST",
        body: JSON.stringify({ email: email, password: password }),
      }).then(function (data) { setSession(data); return data; });
    },
    registerCitizen: function (fullName, email, password) {
      return request("/auth/citizens/register", {
        method: "POST",
        body: JSON.stringify({ full_name: fullName, email: email, password: password }),
      });
    },
    loginStaff: function (email, password) {
      return request("/auth/staff/login", {
        method: "POST",
        body: JSON.stringify({ email: email, password: password }),
      }).then(function (data) { setSession(data); return data; });
    },
    getCitizenProfile: function () { return request("/citizen/me"); },
    updateCitizenProfile: function (fullName) {
      return request("/citizen/me", {
        method: "PATCH",
        body: JSON.stringify({ full_name: fullName }),
      });
    },
    getDistricts: function () { return request("/grievances/reference/districts"); },
    getDepartments: function (districtId) {
      return request("/grievances/reference/departments" + (districtId ? "?district_id=" + districtId : ""));
    },
    getCategories: function (departmentId) {
      return request("/grievances/reference/categories" + (departmentId ? "?department_id=" + departmentId : ""));
    },
    createGrievance: function (payload) {
      return request("/grievances", { method: "POST", body: JSON.stringify(payload) });
    },
    trackGrievance: function (trackingNumber) {
      var num = String(trackingNumber).replace(/[^0-9]/g, "");
      return request("/grievances/track/" + num);
    },
    getGrievanceHistory: function (grievanceId) {
      return request("/grievances/" + grievanceId + "/history");
    },
    listResolutions: function (grievanceId) {
      return request("/grievances/" + grievanceId + "/resolutions");
    },
    respondResolution: function (resolutionId, response, details) {
      return request("/grievances/resolutions/" + resolutionId + "/respond", {
        method: "POST",
        body: JSON.stringify({ response: response, response_details: details || null }),
      });
    },
    submitResolution: function (grievanceId, details) {
      return request("/grievances/" + grievanceId + "/resolutions", {
        method: "POST",
        body: JSON.stringify({ resolution_details: details }),
      });
    },
    updateGrievanceStatus: function (grievanceId, newStatus, reason) {
      return request("/grievances/" + grievanceId + "/status", {
        method: "PATCH",
        body: JSON.stringify({ new_status: newStatus, reason: reason || null }),
      });
    },
    assignGrievance: function (grievanceId, officerId, reason) {
      return request("/grievances/" + grievanceId + "/assign", {
        method: "POST",
        body: JSON.stringify({ officer_id: officerId, reason: reason || null }),
      });
    },
    uploadEvidence: function (grievanceId, file, evidenceType) {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("evidence_type", evidenceType || "GENERAL");
      return request("/grievances/" + grievanceId + "/evidence", { method: "POST", body: fd });
    },
    listCitizenGrievances: function () { return request("/citizen/grievances"); },
    listOfficerGrievances: function () { return request("/officer/grievances"); },
    getNotifications: function () { return request("/notifications"); },
    markNotificationRead: function (id) {
      return request("/notifications/" + id + "/read", { method: "POST" });
    },
    getAdminSummary: function () { return request("/admin/analytics/summary"); },
    getAdminGrievances: function () { return request("/admin/grievances"); },
    getAdminOfficers: function () { return request("/admin/officers"); },
    verifyOfficer: function (officerId) {
      return request("/admin/officers/" + officerId + "/verify", { method: "POST" });
    },
    getAuditLogs: function () { return request("/admin/audit-logs"); },
    getSlaPolicies: function () { return request("/admin/sla-policies"); },
    createSlaPolicy: function (payload) {
      return request("/admin/sla-policies", { method: "POST", body: JSON.stringify(payload) });
    },
    getEscalations: function () { return request("/admin/escalations"); },
  };
})(window);
