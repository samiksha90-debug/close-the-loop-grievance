/* Close the Loop — Admin Portal Live API Integration */
(function () {
  if (!window.CTL_API) return;
  var API = window.CTL_API;
  var page = (window.location.pathname || '').split('/').pop().toLowerCase();

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }

  function mountPanel(containerId, title, subtitle) {
    var main = document.querySelector('main') || document.body;
    var existing = document.getElementById(containerId);
    if (existing) return existing;
    var sec = el('section', 'mb-6 bg-light-surface-container-lowest rounded-xl border border-light-outline-variant/60 p-4 sm:p-6 shadow-sm flex flex-col gap-4');
    sec.id = containerId;
    var hdr = el('div', 'flex items-center justify-between gap-3 flex-wrap');
    var left = el('div');
    left.appendChild(el('h2', 'font-headline text-title-lg text-light-on-surface', title));
    if (subtitle) left.appendChild(el('p', 'font-body text-body-sm text-light-on-surface-variant', subtitle));
    hdr.appendChild(left);
    sec.appendChild(hdr);
    var body = el('div', 'flex flex-col gap-3');
    body.id = containerId + '-body';
    sec.appendChild(body);
    main.prepend(sec);
    return sec;
  }

  function renderKVGrid(parent, items) {
    var grid = el('div', 'grid grid-cols-2 sm:grid-cols-4 gap-3');
    items.forEach(function (pair) {
      var card = el('div', 'rounded-lg bg-light-surface-container-low border border-light-outline-variant/50 p-3');
      card.appendChild(el('div', 'text-label-sm text-light-on-surface-variant', pair[0]));
      card.appendChild(el('div', 'font-headline text-headline-sm text-light-primary tabular-nums', String(pair[1])));
      grid.appendChild(card);
    });
    parent.appendChild(grid);
  }

  function initDashboard() {
    var user = API.requireAuth(['admin']);
    if (!user) return;
    var sec = mountPanel('ctl-live-admin-dashboard', 'Live Admin Overview', 'Real-time analytics and audit ledger integrity.');
    var body = sec.querySelector('#ctl-live-admin-dashboard-body');
    body.innerHTML = '<p class="text-body-sm text-light-on-surface-variant">Loading admin metrics...</p>';

    API.adminDashboard().then(function (data) {
      body.innerHTML = '';
      var a = data.analytics || {};
      var l = data.ledger_integrity || {};
      renderKVGrid(body, [
        ['Total Grievances', a.total_grievances || 0],
        ['Open', a.open_count || 0],
        ['Resolution Rate', (a.resolution_rate_percent || 0) + '%'],
        ['SLA Breached', a.sla_breached_count || 0],
        ['Escalated', a.escalated_count || 0],
        ['Reopened', a.reopened_count || 0],
        ['Ledger Blocks', l.total_blocks || 0],
        ['Chain Integrity', l.valid ? 'VALID' : 'BROKEN']
      ]);
    }).catch(function (err) {
      body.innerHTML = '';
      body.appendChild(el('p', 'text-body-sm text-overdue', err.message));
    });
  }

  function initAnalytics() {
    var user = API.requireAuth(['admin']);
    if (!user) return;
    var sec = mountPanel('ctl-live-analytics', 'Live Reports & Analytics', 'Aggregated from /api/v1/admin/analytics.');
    var body = sec.querySelector('#ctl-live-analytics-body');
    body.innerHTML = '<p class="text-body-sm text-light-on-surface-variant">Loading analytics...</p>';

    API.adminAnalytics().then(function (a) {
      body.innerHTML = '';
      renderKVGrid(body, [
        ['Total', a.total_grievances || 0],
        ['Resolved', a.resolved_count || 0],
        ['Open', a.open_count || 0],
        ['Resolution %', (a.resolution_rate_percent || 0) + '%']
      ]);
      function addMapTable(title, mapObj) {
        var box = el('div', 'rounded-lg border border-light-outline-variant/60 p-3');
        box.appendChild(el('h3', 'font-body text-label-lg text-light-on-surface mb-2', title));
        var keys = Object.keys(mapObj || {});
        if (!keys.length) {
          box.appendChild(el('p', 'text-body-sm text-light-on-surface-variant', 'No data yet.'));
        } else {
          var rowWrap = el('div', 'flex flex-wrap gap-2');
          keys.forEach(function (k) {
            rowWrap.appendChild(el('span', 'px-2.5 py-1 rounded-md bg-light-surface-container text-body-sm', k + ': ' + mapObj[k]));
          });
          box.appendChild(rowWrap);
        }
        body.appendChild(box);
      }
      addMapTable('By Status', a.by_status);
      addMapTable('By Category', a.by_category);
      addMapTable('By Department', a.by_department);
      addMapTable('Users by Role', a.users_by_role);
    }).catch(function (err) {
      body.innerHTML = '';
      body.appendChild(el('p', 'text-body-sm text-overdue', err.message));
    });
  }

  function initSLASettings() {
    var user = API.requireAuth(['admin']);
    if (!user) return;
    var sec = mountPanel('ctl-live-sla', 'Live System SLA Settings', 'Configure thresholds and run automatic escalations.');
    var body = sec.querySelector('#ctl-live-sla-body');

    var runBtn = el('button', 'px-3 py-1.5 rounded-md bg-pending text-white text-label-sm hover:opacity-90', 'Run SLA Escalations');
    runBtn.type = 'button';
    runBtn.addEventListener('click', function () {
      API.adminRunEscalations().then(function (r) {
        API.showToast('Checked ' + r.checked + ' open grievance(s); escalated ' + r.escalated_count + '.', 'success');
      }).catch(function (err) { API.showToast(err.message, 'error'); });
    });
    sec.querySelector('div').appendChild(runBtn);

    function refresh() {
      body.innerHTML = '<p class="text-body-sm text-light-on-surface-variant">Loading SLA settings...</p>';
      API.adminGetSLA().then(function (items) {
        body.innerHTML = '';
        items.forEach(function (s) {
          var row = el('div', 'rounded-lg border border-light-outline-variant/60 p-3 flex flex-wrap items-center gap-3');
          row.appendChild(el('div', 'w-28 font-medium capitalize text-light-on-surface', s.category));
          var resInp = el('input', 'w-24 px-2 py-1 rounded-md border border-light-outline-variant text-body-sm');
          resInp.type = 'number'; resInp.min = 1; resInp.max = 720; resInp.value = s.resolution_hours;
          var escInp = el('input', 'w-24 px-2 py-1 rounded-md border border-light-outline-variant text-body-sm');
          escInp.type = 'number'; escInp.min = 1; escInp.max = 1000; escInp.value = s.escalation_hours;
          var autoChk = document.createElement('input');
          autoChk.type = 'checkbox'; autoChk.checked = !!s.auto_escalate;
          var lbl = el('label', 'flex items-center gap-1.5 text-body-sm text-light-on-surface-variant');
          lbl.appendChild(autoChk); lbl.appendChild(document.createTextNode('Auto-escalate'));

          var save = el('button', 'px-3 py-1 rounded-md bg-light-primary text-light-on-primary text-label-sm hover:bg-light-secondary', 'Save');
          save.type = 'button';
          save.addEventListener('click', function () {
            API.adminUpdateSLA(s.category, {
              resolution_hours: parseInt(resInp.value, 10) || s.resolution_hours,
              escalation_hours: parseInt(escInp.value, 10) || s.escalation_hours,
              auto_escalate: autoChk.checked
            }).then(function () {
              API.showToast('Updated SLA for ' + s.category, 'success');
              refresh();
            }).catch(function (err) { API.showToast(err.message, 'error'); });
          });

          row.appendChild(el('span', 'text-label-sm text-light-on-surface-variant', 'Res (h):'));
          row.appendChild(resInp);
          row.appendChild(el('span', 'text-label-sm text-light-on-surface-variant', 'Esc (h):'));
          row.appendChild(escInp);
          row.appendChild(lbl);
          row.appendChild(save);
          body.appendChild(row);
        });
      }).catch(function (err) {
        body.innerHTML = '';
        body.appendChild(el('p', 'text-body-sm text-overdue', err.message));
      });
    }
    refresh();
  }

  function initRolePermissions() {
    var user = API.requireAuth(['admin']);
    if (!user) return;
    var sec = mountPanel('ctl-live-roles', 'Live Users & Role Permissions', 'Manage roles, departments, and account activation.');
    var body = sec.querySelector('#ctl-live-roles-body');

    function refresh() {
      body.innerHTML = '<p class="text-body-sm text-light-on-surface-variant">Loading users...</p>';
      Promise.all([API.adminListUsers(), API.getDepartments()]).then(function (results) {
        var users = results[0] || [];
        var depts = results[1] || [];
        body.innerHTML = '';
        if (!users.length) {
          body.appendChild(el('p', 'text-body-sm text-light-on-surface-variant', 'No users found.'));
          return;
        }
        users.forEach(function (u) {
          var row = el('div', 'rounded-lg border border-light-outline-variant/60 p-3 flex flex-wrap items-center justify-between gap-2');
          var info = el('div', 'flex-1 min-w-[200px]');
          info.appendChild(el('div', 'font-medium text-light-on-surface', u.full_name));
          info.appendChild(el('div', 'text-body-sm text-light-on-surface-variant', u.email));
          row.appendChild(info);

          var roleSel = el('select', 'px-2 py-1 rounded-md border border-light-outline-variant text-body-sm');
          ['citizen', 'officer', 'admin'].forEach(function (r) {
            var opt = el('option', '', r); opt.value = r;
            if (u.role === r) opt.selected = true;
            roleSel.appendChild(opt);
          });

          var deptSel = el('select', 'px-2 py-1 rounded-md border border-light-outline-variant text-body-sm');
          var noneOpt = el('option', '', 'No Dept'); noneOpt.value = '';
          deptSel.appendChild(noneOpt);
          depts.forEach(function (d) {
            var opt = el('option', '', d.name); opt.value = d.code;
            if (u.department_code === d.code) opt.selected = true;
            deptSel.appendChild(opt);
          });

          var actChk = document.createElement('input');
          actChk.type = 'checkbox'; actChk.checked = !!u.is_active;
          var actLbl = el('label', 'flex items-center gap-1 text-body-sm text-light-on-surface-variant');
          actLbl.appendChild(actChk); actLbl.appendChild(document.createTextNode('Active'));

          var save = el('button', 'px-3 py-1 rounded-md bg-light-primary text-light-on-primary text-label-sm hover:bg-light-secondary', 'Apply');
          save.type = 'button';
          save.addEventListener('click', function () {
            API.adminUpdateUserRole(u.id, {
              role: roleSel.value,
              is_active: actChk.checked,
              department_code: deptSel.value || null
            }).then(function () {
              API.showToast('Updated role for ' + u.email, 'success');
              refresh();
            }).catch(function (err) { API.showToast(err.message, 'error'); });
          });

          row.appendChild(roleSel);
          row.appendChild(deptSel);
          row.appendChild(actLbl);
          row.appendChild(save);
          body.appendChild(row);
        });
      }).catch(function (err) {
        body.innerHTML = '';
        body.appendChild(el('p', 'text-body-sm text-overdue', err.message));
      });
    }
    refresh();
  }

  function initAuditOrLedger(isLedger) {
    var user = API.requireAuth(['admin']);
    if (!user) return;
    var title = isLedger ? 'Live Blockchain Hash-Chain Ledger' : 'Live Immutable Audit Logs';
    var sec = mountPanel('ctl-live-audit', title, 'Verified SHA-256 chain from /api/v1/admin/audit-logs.');
    var body = sec.querySelector('#ctl-live-audit-body');

    var verifyBtn = el('button', 'px-3 py-1.5 rounded-md bg-resolved text-white text-label-sm hover:opacity-90', 'Verify Chain Integrity');
    verifyBtn.type = 'button';
    verifyBtn.addEventListener('click', function () {
      API.adminVerifyLedger().then(function (r) {
        API.showToast(
          r.valid
            ? 'Chain VALID: ' + r.verified_blocks + '/' + r.total_blocks + ' blocks verified.'
            : 'Chain BROKEN at block #' + r.broken_at_block + ': ' + r.reason,
          r.valid ? 'success' : 'error'
        );
      }).catch(function (err) { API.showToast(err.message, 'error'); });
    });
    sec.querySelector('div').appendChild(verifyBtn);

    var exportBtn = el('button', 'px-3 py-1.5 rounded-md border border-light-outline-variant text-label-sm hover:bg-light-surface-container', 'Export Proof');
    exportBtn.type = 'button';
    exportBtn.addEventListener('click', function () {
      API.adminExportAuditProof().then(function (proof) {
        var blob = new Blob([JSON.stringify(proof, null, 2)], { type: 'application/json' });
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url; a.download = 'audit_chain_proof.json'; a.click();
        URL.revokeObjectURL(url);
        API.showToast('Audit integrity proof exported.', 'success');
      }).catch(function (err) { API.showToast(err.message, 'error'); });
    });
    sec.querySelector('div').appendChild(exportBtn);

    body.innerHTML = '<p class="text-body-sm text-light-on-surface-variant">Loading audit blocks...</p>';
    Promise.all([API.adminAuditLogs(100), API.adminVerifyLedger()]).then(function (res) {
      var blocks = res[0] || [];
      var check = res[1] || {};
      body.innerHTML = '';
      var banner = el('div', 'rounded-lg px-3 py-2 text-body-sm font-medium ' +
        (check.valid ? 'bg-resolved-container text-on-resolved-container' : 'bg-overdue-container text-on-overdue-container'),
        check.valid
          ? 'Integrity Valid — ' + (check.verified_blocks || 0) + ' / ' + (check.total_blocks || 0) + ' blocks match parent hash.'
          : 'Integrity Broken at Block #' + check.broken_at_block + ' — ' + check.reason);
      body.appendChild(banner);

      if (!blocks.length) {
        body.appendChild(el('p', 'text-body-sm text-light-on-surface-variant p-3 border border-dashed border-light-outline-variant rounded-lg text-center', 'No audit blocks recorded yet.'));
        return;
      }
      blocks.forEach(function (b) {
        var card = el('div', 'rounded-lg border border-light-outline-variant/60 p-3 flex flex-col gap-1');
        var top = el('div', 'flex flex-wrap items-center justify-between gap-2');
        top.appendChild(el('span', 'font-mono text-label-md text-light-primary font-medium', 'Block #' + b.block_index + ' — ' + b.action));
        top.appendChild(el('span', 'text-label-sm text-light-on-surface-variant', b.created_at ? new Date(b.created_at).toLocaleString() : ''));
        card.appendChild(top);
        card.appendChild(el('div', 'font-mono text-label-sm text-light-on-surface-variant truncate', 'Prev: ' + b.prev_hash));
        card.appendChild(el('div', 'font-mono text-label-sm text-resolved truncate', 'Curr: ' + b.curr_hash));
        body.appendChild(card);
      });
    }).catch(function (err) {
      body.innerHTML = '';
      body.appendChild(el('p', 'text-body-sm text-overdue', err.message));
    });
  }

  function initProfile() {
    var user = API.requireAuth(['admin']);
    if (!user) return;
    API.hydrateProfileElements(user);
    var sec = mountPanel('ctl-live-admin-profile', 'Edit Admin Profile', 'Changes are saved to your account and applied immediately across the portal.');
    var body = sec.querySelector('#ctl-live-admin-profile-body');
    body.innerHTML = '<p class="text-body-sm text-light-on-surface-variant">Loading profile...</p>';

    Promise.all([
      API.getMe(),
      API.adminDashboard().catch(function () { return null; })
    ]).then(function (results) {
      var me = results[0];
      var dash = results[1];
      API.saveSession(API.getToken(), me);
      API.hydrateProfileElements(me);
      if (dash && dash.analytics) {
        var a = dash.analytics;
        var mTot = document.getElementById('ctl-prof-metric-total');
        var mRes = document.getElementById('ctl-prof-metric-resolved');
        var mRate = document.getElementById('ctl-prof-metric-rate');
        var mOff = document.getElementById('ctl-prof-metric-officers');
        if (mTot) mTot.textContent = String(a.total_grievances || 0);
        if (mRes) mRes.textContent = String(a.resolved_count || 0);
        if (mRate) mRate.textContent = String(a.resolution_rate_percent || 0) + '%';
        if (mOff) mOff.textContent = String((a.users_by_role && a.users_by_role.officer) || 0);
      }

      body.innerHTML = '';
      var form = el('form', 'grid grid-cols-1 sm:grid-cols-2 gap-3');
      function field(label, id, val, disabled) {
        var wrap = el('label', 'flex flex-col gap-1 text-label-sm text-light-on-surface-variant');
        wrap.appendChild(document.createTextNode(label));
        var inp = el('input', 'px-3 py-2 rounded-md border border-light-outline-variant bg-light-surface-container-lowest text-light-on-surface text-body-md');
        inp.id = id;
        inp.value = val || '';
        if (disabled) inp.disabled = true;
        wrap.appendChild(inp);
        form.appendChild(wrap);
        return inp;
      }
      var nameInp = field('Full Name', 'ctl-adm-name', me.full_name, false);
      nameInp.required = true;
      nameInp.minLength = 2;
      field('Email', 'ctl-adm-email', me.email, true);
      var mobileInp = field('Mobile', 'ctl-adm-mobile', me.mobile, false);
      var wardInp = field('Jurisdiction / Ward', 'ctl-adm-ward', me.ward, false);
      var empInp = field('Employee ID', 'ctl-adm-emp', me.employee_id || '', false);
      field('Role', 'ctl-adm-role', me.role.toUpperCase(), true);

      var footer = el('div', 'sm:col-span-2 flex flex-wrap items-center gap-3 pt-1');
      var saveBtn = el('button', 'px-4 py-2 rounded-md bg-light-primary text-light-on-primary text-label-md hover:bg-light-secondary transition-colors', 'Save Profile');
      saveBtn.type = 'submit';
      var statusNote = el('span', 'text-body-sm text-resolved hidden');
      footer.appendChild(saveBtn);
      footer.appendChild(statusNote);
      form.appendChild(footer);

      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var cleanName = nameInp.value.trim();
        if (cleanName.length < 2) {
          API.showToast('Full name must be at least 2 characters.', 'error');
          return;
        }
        saveBtn.disabled = true;
        saveBtn.textContent = 'Saving...';
        API.updateMe({
          full_name: cleanName,
          mobile: mobileInp.value.trim(),
          ward: wardInp.value.trim(),
          employee_id: empInp.value.trim()
        }).then(function (u) {
          API.saveSession(API.getToken(), u);
          API.hydrateProfileElements(u);
          nameInp.value = u.full_name || '';
          mobileInp.value = u.mobile || '';
          wardInp.value = u.ward || '';
          empInp.value = u.employee_id || '';
          statusNote.textContent = 'Saved and synced across Admin Portal.';
          statusNote.classList.remove('hidden');
          API.showToast('Profile updated.', 'success');
        }).catch(function (err) {
          API.showToast(err.message, 'error');
        }).finally(function () {
          saveBtn.disabled = false;
          saveBtn.textContent = 'Save Profile';
        });
      });
      body.appendChild(form);
    }).catch(function (err) {
      body.innerHTML = '';
      body.appendChild(el('p', 'text-body-sm text-overdue', err.message));
    });
  }

  function start() {
    var cached = API.getUser();
    if (cached) API.hydrateProfileElements(cached);
    if (API.getToken() && page.indexOf('admin_profile') === -1) {
      API.getMe().then(function (me) {
        API.saveSession(API.getToken(), me);
        API.hydrateProfileElements(me);
      }).catch(function () {});
    }
    if (page.indexOf('admin_dashboard') !== -1) initDashboard();
    else if (page.indexOf('reports_analytics') !== -1) initAnalytics();
    else if (page.indexOf('system_sla_settings') !== -1) initSLASettings();
    else if (page.indexOf('role_permissions') !== -1) initRolePermissions();
    else if (page.indexOf('blockchain_ledger') !== -1) initAuditOrLedger(true);
    else if (page.indexOf('audit_logs') !== -1) initAuditOrLedger(false);
    else if (page.indexOf('admin_profile') !== -1) initProfile();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
