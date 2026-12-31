/* Close the Loop — Officer Portal Live API Integration */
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

  function statusBadgeColor(status) {
    var s = (status || '').toLowerCase();
    if (s === 'resolved' || s === 'closed') return 'bg-resolved-container text-on-resolved-container';
    if (s === 'escalated' || s === 'reopened' || s === 'rejected') return 'bg-overdue-container text-on-overdue-container';
    if (s === 'in_progress' || s === 'assigned') return 'bg-info-container text-on-info-container';
    return 'bg-pending-container text-on-pending-container';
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

  function initDashboard() {
    var user = API.requireAuth(['officer', 'admin']);
    if (!user) return;
    if (document.getElementById('ctl-officer-workspace')) return;
    var sec = mountPanel('ctl-live-officer-dashboard', 'Live Officer Dashboard', 'Assigned grievances and SLA alerts from the backend.');
    var body = sec.querySelector('#ctl-live-officer-dashboard-body');
    body.innerHTML = '<p class="text-body-sm text-light-on-surface-variant">Loading dashboard...</p>';

    API.officerDashboard().then(function (data) {
      body.innerHTML = '';
      var s = data.summary || {};
      var grid = el('div', 'grid grid-cols-2 sm:grid-cols-5 gap-3');
      [
        ['Assigned', s.total_assigned || 0],
        ['Pending', s.pending || 0],
        ['Resolved', s.resolved || 0],
        ['SLA At Risk', s.sla_at_risk || 0],
        ['SLA Breached', s.sla_breached || 0]
      ].forEach(function (pair) {
        var card = el('div', 'rounded-lg bg-light-surface-container-low border border-light-outline-variant/50 p-3');
        card.appendChild(el('div', 'text-label-sm text-light-on-surface-variant', pair[0]));
        card.appendChild(el('div', 'font-headline text-headline-sm text-light-primary tabular-nums', String(pair[1])));
        grid.appendChild(card);
      });
      body.appendChild(grid);

      var list = data.grievances || [];
      if (!list.length) {
        body.appendChild(el('p', 'text-body-sm text-light-on-surface-variant p-3 border border-dashed border-light-outline-variant rounded-lg text-center', 'No grievances currently assigned.'));
        return;
      }
      list.forEach(function (g) {
        var row = el('div', 'rounded-lg border border-light-outline-variant/60 p-3 flex flex-wrap items-center justify-between gap-2');
        var info = el('div', 'flex-1 min-w-0');
        info.appendChild(el('div', 'font-mono text-label-sm text-light-secondary', '#' + g.tracking_id));
        info.appendChild(el('div', 'font-medium text-light-on-surface', g.title));
        info.appendChild(el('div', 'text-body-sm text-light-on-surface-variant', g.category + (g.ward ? ' • ' + g.ward : '') + ' • SLA: ' + (g.sla ? g.sla.status : 'n/a')));
        row.appendChild(info);
        row.appendChild(el('span', 'px-2.5 py-1 rounded-full text-label-sm font-medium ' + statusBadgeColor(g.status), g.status.replace('_', ' ')));
        body.appendChild(row);
      });
    }).catch(function (err) {
      body.innerHTML = '';
      body.appendChild(el('p', 'text-body-sm text-overdue', err.message));
    });
  }

  function initGrievanceManagement() {
    var user = API.requireAuth(['officer', 'admin']);
    if (!user) return;
    var sec = mountPanel('ctl-live-officer-manage', 'Live Grievance Management', 'Update statuses and upload resolution proof photos.');
    var body = sec.querySelector('#ctl-live-officer-manage-body');

    function refresh() {
      body.innerHTML = '<p class="text-body-sm text-light-on-surface-variant">Loading grievances...</p>';
      API.listGrievances().then(function (items) {
        body.innerHTML = '';
        if (!items.length) {
          body.appendChild(el('p', 'text-body-sm text-light-on-surface-variant p-3 border border-dashed border-light-outline-variant rounded-lg text-center', 'No assigned grievances found.'));
          return;
        }
        items.forEach(function (g) {
          var card = el('div', 'rounded-lg border border-light-outline-variant/60 p-4 flex flex-col gap-3');
          var top = el('div', 'flex flex-wrap items-center justify-between gap-2');
          var left = el('div');
          left.appendChild(el('span', 'font-mono text-label-sm text-light-secondary mr-2', '#' + g.tracking_id));
          left.appendChild(el('span', 'font-medium text-light-on-surface', g.title));
          top.appendChild(left);
          top.appendChild(el('span', 'px-2.5 py-1 rounded-full text-label-sm font-medium ' + statusBadgeColor(g.status), g.status.replace('_', ' ')));
          card.appendChild(top);

          card.appendChild(el('p', 'text-body-sm text-light-on-surface-variant', g.description));

          var controls = el('div', 'flex flex-wrap items-center gap-2');
          var noteInp = el('input', 'flex-1 min-w-[160px] px-2.5 py-1.5 rounded-md border border-light-outline-variant text-body-sm bg-light-surface-container-lowest text-light-on-surface');
          noteInp.placeholder = 'Officer resolution note...';
          var photoInp = el('input', 'text-label-sm max-w-[180px]');
          photoInp.type = 'file';
          photoInp.accept = 'image/*';
          var btn = el('button', 'px-3 py-1.5 rounded-md bg-light-primary text-light-on-primary text-label-sm hover:bg-light-secondary', 'Resolve Case');
          btn.type = 'button';
          btn.addEventListener('click', async function () {
            try {
              if (photoInp.files && photoInp.files[0]) {
                await API.uploadEvidence(g.tracking_id, photoInp.files[0], 'after');
              }
              await API.updateGrievanceStatus(g.tracking_id, 'resolved', noteInp.value.trim());
              API.showToast('Case #' + g.tracking_id + ' marked resolved', 'success');
              refresh();
            } catch (err) {
              API.showToast(err.message, 'error');
            }
          });
          controls.appendChild(noteInp);
          controls.appendChild(photoInp);
          controls.appendChild(btn);
          card.appendChild(controls);
          body.appendChild(card);
        });
      }).catch(function (err) {
        body.innerHTML = '';
        body.appendChild(el('p', 'text-body-sm text-overdue', err.message));
      });
    }
    refresh();
  }

  function initVerifications() {
    var user = API.requireAuth(['officer', 'admin']);
    if (!user) return;
    var sec = mountPanel('ctl-live-verifications', 'Live Evidence Verification Queue', 'SHA-256 hash & image integrity checks from /api/v1/officer/verifications.');
    var body = sec.querySelector('#ctl-live-verifications-body');
    body.innerHTML = '<p class="text-body-sm text-light-on-surface-variant">Loading evidence queue...</p>';

    API.officerVerifications().then(function (items) {
      body.innerHTML = '';
      if (!items.length) {
        body.appendChild(el('p', 'text-body-sm text-light-on-surface-variant p-3 border border-dashed border-light-outline-variant rounded-lg text-center', 'No evidence files uploaded yet.'));
        return;
      }
      items.forEach(function (ev) {
        var row = el('div', 'rounded-lg border border-light-outline-variant/60 p-3 flex flex-wrap items-center gap-3');
        var img = el('img', 'w-14 h-14 rounded-md object-cover border border-light-outline-variant shrink-0');
        img.src = API.resolveFileUrl(ev.file_url);
        img.alt = ev.file_name || 'Evidence';
        row.appendChild(img);
        var info = el('div', 'flex-1 min-w-0');
        info.appendChild(el('div', 'font-mono text-label-sm text-light-secondary', '#' + (ev.tracking_id || ev.grievance_id) + ' • ' + ev.evidence_type));
        info.appendChild(el('div', 'text-body-sm font-medium text-light-on-surface truncate', ev.grievance_title || ev.file_name));
        info.appendChild(el('div', 'font-mono text-label-sm text-light-on-surface-variant truncate', 'SHA-256: ' + ev.sha256_hash));
        info.appendChild(el('div', 'text-body-sm text-light-on-surface-variant', ev.ai_notes || ''));
        row.appendChild(info);
        var badge = el('span', 'px-2.5 py-1 rounded-full text-label-sm font-medium ' +
          (ev.ai_verified ? 'bg-resolved-container text-on-resolved-container' : 'bg-overdue-container text-on-overdue-container'),
          ev.ai_verified ? 'Verified (' + Math.round((ev.ai_confidence || 0) * 100) + '%)' : 'Flagged');
        row.appendChild(badge);
        var aiBtn = el('button', 'px-2.5 py-1 rounded-md bg-light-secondary text-white text-label-sm hover:opacity-90', 'Gemini Review');
        aiBtn.type = 'button';
        aiBtn.addEventListener('click', function () {
          API.aiReviewEvidence(ev.id).then(function (res) {
            API.showToast('Gemini review complete: ' + (res.ai_verified ? 'Verified' : 'Flagged'), 'success');
            initVerifications();
          }).catch(function (err) {
            API.showToast(err.message, 'error');
          });
        });
        row.appendChild(aiBtn);
        body.appendChild(row);
      });
    }).catch(function (err) {
      body.innerHTML = '';
      body.appendChild(el('p', 'text-body-sm text-overdue', err.message));
    });
  }

  function initProfile() {
    var user = API.requireAuth(['officer', 'admin']);
    if (!user) return;
    API.hydrateProfileElements(user);
    var sec = mountPanel('ctl-live-officer-profile', 'Edit Officer Profile', 'Changes are saved to your account and applied immediately across the portal.');
    var body = sec.querySelector('#ctl-live-officer-profile-body');
    body.innerHTML = '<p class="text-body-sm text-light-on-surface-variant">Loading profile...</p>';

    Promise.all([
      API.getMe(),
      API.getDepartments().catch(function () { return []; }),
      API.officerDashboard().catch(function () { return null; })
    ]).then(function (results) {
      var me = results[0];
      var depts = results[1] || [];
      var dash = results[2];
      API.saveSession(API.getToken(), me);
      API.hydrateProfileElements(me);

      if (dash && dash.summary) {
        var s = dash.summary;
        var total = s.total_assigned || 0;
        var slaScore = total > 0 ? Math.max(0, Math.round(((total - (s.sla_breached || 0)) / total) * 100)) + '%' : '100%';
        var mAssigned = document.getElementById('ctl-prof-metric-assigned');
        var mSla = document.getElementById('ctl-prof-metric-sla');
        var mPend = document.getElementById('ctl-prof-metric-pending');
        var mRes = document.getElementById('ctl-prof-metric-resolved');
        if (mAssigned) mAssigned.textContent = String(total);
        if (mSla) mSla.textContent = slaScore;
        if (mPend) mPend.textContent = String(s.pending || 0);
        if (mRes) mRes.textContent = String(s.resolved || 0);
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
      var nameInp = field('Full Name', 'ctl-off-name', me.full_name, false);
      nameInp.required = true;
      nameInp.minLength = 2;
      field('Email', 'ctl-off-email', me.email, true);
      var mobileInp = field('Mobile', 'ctl-off-mobile', me.mobile, false);
      var wardInp = field('Ward', 'ctl-off-ward', me.ward, false);
      var empInp = field('Employee ID', 'ctl-off-emp', me.employee_id || '', false);

      var deptWrap = el('label', 'flex flex-col gap-1 text-label-sm text-light-on-surface-variant');
      deptWrap.appendChild(document.createTextNode('Department'));
      var deptSel = el('select', 'px-3 py-2 rounded-md border border-light-outline-variant bg-light-surface-container-lowest text-light-on-surface text-body-md');
      deptSel.id = 'ctl-off-dept';
      var emptyOpt = el('option', '', 'General / Unassigned');
      emptyOpt.value = '';
      deptSel.appendChild(emptyOpt);
      depts.forEach(function (d) {
        var opt = el('option', '', d.name);
        opt.value = d.code;
        if (me.department_code === d.code) opt.selected = true;
        deptSel.appendChild(opt);
      });
      deptWrap.appendChild(deptSel);
      form.appendChild(deptWrap);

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
          employee_id: empInp.value.trim(),
          department_code: deptSel.value
        }).then(function (u) {
          API.saveSession(API.getToken(), u);
          API.hydrateProfileElements(u);
          nameInp.value = u.full_name || '';
          mobileInp.value = u.mobile || '';
          wardInp.value = u.ward || '';
          empInp.value = u.employee_id || '';
          statusNote.textContent = 'Saved and synced across Officer Portal.';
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
    if (API.getToken() && page.indexOf('officer_profile') === -1) {
      API.getMe().then(function (me) {
        API.saveSession(API.getToken(), me);
        API.hydrateProfileElements(me);
      }).catch(function () {});
    }
    if (page.indexOf('officer_dashboard') !== -1) initDashboard();
    else if (page.indexOf('grievance_management') !== -1) initGrievanceManagement();
    else if (page.indexOf('ai_data_verification') !== -1) initVerifications();
    else if (page.indexOf('officer_profile') !== -1) initProfile();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
