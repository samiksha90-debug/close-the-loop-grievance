/* Close the Loop — Citizen Portal Live API Integration */
(function () {
  if (!window.CTL_API) return;
  var API = window.CTL_API;
  var page = (window.location.pathname || '').split('/').pop().toLowerCase();
  var isDesktop = page.indexOf('desktop') !== -1;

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
    var sec = el('section', 'mt-6 bg-light-surface-container-lowest rounded-xl border border-light-outline-variant/60 p-4 sm:p-6 shadow-sm flex flex-col gap-4');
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
    var user = API.requireAuth(['citizen', 'admin']);
    if (!user) return;
    var sec = mountPanel('ctl-live-citizen-dashboard', 'Live Citizen Grievances', 'Synced directly from the FastAPI backend.');
    var body = sec.querySelector('#ctl-live-citizen-dashboard-body');
    body.innerHTML = '<p class="text-body-sm text-light-on-surface-variant">Loading your grievances...</p>';

    API.citizenDashboard().then(function (data) {
      body.innerHTML = '';
      var s = data.summary || {};
      var stats = el('div', 'grid grid-cols-2 sm:grid-cols-4 gap-3');
      [
        ['Total', s.total || 0],
        ['Open', s.open || 0],
        ['Resolved / Closed', s.resolved || 0],
        ['Reopened', s.reopened || 0]
      ].forEach(function (pair) {
        var card = el('div', 'rounded-lg bg-light-surface-container-low border border-light-outline-variant/50 p-3');
        card.appendChild(el('div', 'text-label-sm text-light-on-surface-variant', pair[0]));
        card.appendChild(el('div', 'font-headline text-headline-sm text-light-primary tabular-nums', String(pair[1])));
        stats.appendChild(card);
      });
      body.appendChild(stats);

      var list = data.grievances || [];
      if (!list.length) {
        var empty = el('div', 'rounded-lg border border-dashed border-light-outline-variant p-4 text-center text-body-sm text-light-on-surface-variant');
        empty.textContent = 'No grievances submitted yet. Use "File Grievance" to submit your first report.';
        body.appendChild(empty);
        return;
      }

      var trackerHref = isDesktop ? 'service_request_status_tracker_desktop.html' : 'service_request_status_tracker.html';
      list.forEach(function (g) {
        var row = el('div', 'rounded-lg border border-light-outline-variant/60 p-3 flex flex-wrap items-center justify-between gap-2');
        var info = el('div', 'min-w-0 flex-1');
        info.appendChild(el('div', 'font-mono text-label-sm text-light-secondary', '#' + g.tracking_id));
        info.appendChild(el('div', 'font-body text-body-md text-light-on-surface font-medium', g.title));
        var meta = g.category + (g.ward ? ' • ' + g.ward : '') + (g.assigned_officer ? ' • Officer: ' + g.assigned_officer.full_name : '');
        info.appendChild(el('div', 'text-body-sm text-light-on-surface-variant', meta));
        row.appendChild(info);

        var right = el('div', 'flex items-center gap-2');
        right.appendChild(el('span', 'px-2.5 py-1 rounded-full text-label-sm font-medium ' + statusBadgeColor(g.status), g.status.replace('_', ' ')));
        var link = el('a', 'px-3 py-1 rounded-md bg-light-primary text-light-on-primary text-label-sm hover:bg-light-secondary', 'Track');
        link.href = trackerHref + '?id=' + encodeURIComponent(g.tracking_id);
        right.appendChild(link);
        row.appendChild(right);
        body.appendChild(row);
      });
    }).catch(function (err) {
      body.innerHTML = '';
      body.appendChild(el('p', 'text-body-sm text-overdue', err.message));
    });
  }

  function initNewGrievanceForm() {
    var user = API.requireAuth(['citizen', 'admin']);
    if (!user) return;
    var form = document.getElementById('file-grievance-form');
    if (!form) return;

    form.addEventListener('submit', async function (e) {
      e.preventDefault();
      e.stopImmediatePropagation();

      var titleEl = document.getElementById('complaint-title-input');
      var deptEl = document.getElementById('department-select');
      var catEl = document.getElementById('category-select');
      var descEl = document.getElementById('description-input');
      var locEl = document.getElementById('location-input') || document.querySelector('input[placeholder*="address" i], input[placeholder*="location" i]');
      var fileInput = document.getElementById('supporting-docs');
      var feedback = document.getElementById('submit-feedback');
      var errEl = document.getElementById('submit-error');
      if (!errEl) {
        errEl = el('p', 'font-body text-body-sm px-3 py-2 rounded-md bg-overdue-container text-on-overdue-container');
        errEl.id = 'submit-error';
        form.insertBefore(errEl, feedback || form.firstChild);
      }

      var title = titleEl ? titleEl.value.trim() : '';
      var desc = descEl ? descEl.value.trim() : '';
      var rawCat = (catEl && catEl.value) ? catEl.value : (deptEl && deptEl.value ? deptEl.value : 'other');
      if (title.length < 3 || desc.length < 5) {
        if (feedback) feedback.hidden = true;
        errEl.hidden = false;
        errEl.textContent = 'Please provide a title (min 3 chars) and description (min 5 chars).';
        return;
      }

      errEl.hidden = true;
      try {
        var created = await API.createGrievance({
          title: title,
          description: desc,
          category: rawCat.toLowerCase(),
          location_text: locEl ? locEl.value.trim() : '',
          ward: user.ward || '',
          priority: 'medium'
        });

        var file = fileInput && fileInput.files && fileInput.files[0];
        if (file) {
          try {
            await API.uploadEvidence(created.tracking_id, file, 'before');
          } catch (upErr) {
            API.showToast('Grievance saved, but photo upload failed: ' + upErr.message, 'error');
          }
        }

        // Remove legacy mock localStorage cache
        try { localStorage.removeItem('ctl_last_grievance'); } catch (ex) {}

        if (feedback) {
          feedback.hidden = false;
          var trackerHref = (isDesktop ? 'service_request_status_tracker_desktop.html' : 'service_request_status_tracker.html') +
            '?id=' + encodeURIComponent(created.tracking_id);
          var officerName = created.assigned_officer ? created.assigned_officer.full_name : 'Pending auto-assignment';
          var deptName = created.department ? created.department.name : rawCat;
          var target = feedback.querySelector('p') || feedback.querySelector('span:last-child') || feedback;
          target.innerHTML = '';
          target.appendChild(document.createTextNode('Grievance submitted (#' + created.tracking_id + '). Assigned to '));
          var strong = el('strong', '', officerName);
          target.appendChild(strong);
          target.appendChild(document.createTextNode(' (' + deptName + '). '));
          var a = el('a', 'underline font-medium', 'Track Grievance');
          a.href = trackerHref;
          target.appendChild(a);
          if (created.ai_summary) {
            target.appendChild(el('span', 'block mt-1 text-body-sm opacity-90', 'AI Summary (' + (created.priority || 'medium') + '): ' + created.ai_summary));
          }
          if (created.duplicate_of_tracking_id) {
            target.appendChild(el('span', 'block mt-1 text-body-sm text-pending font-medium', 'Possible duplicate of #' + created.duplicate_of_tracking_id));
          }
        }
        API.showToast('Grievance #' + created.tracking_id + ' submitted!', 'success');
      } catch (err) {
        if (feedback) feedback.hidden = true;
        errEl.hidden = false;
        errEl.textContent = err.message;
      }
    }, true);
  }

  function hydrateTrackerCard(g) {
    var idLabel = document.getElementById('tracked-id-label');
    var statusBadge = document.getElementById('tracked-status-badge');
    var deptLabel = document.getElementById('assigned-dept-label');
    var offName = document.getElementById('assigned-officer-name');
    var offMeta = document.getElementById('assigned-officer-meta');
    var offContact = document.getElementById('assigned-officer-contact');
    var bannerText = document.getElementById('status-confirmation-text');

    if (idLabel) idLabel.textContent = '#' + g.tracking_id;
    if (statusBadge) {
      var sp = statusBadge.querySelector('span') || statusBadge;
      sp.textContent = (g.status || '').replace('_', ' ').toUpperCase();
    }
    if (deptLabel) deptLabel.textContent = g.department ? g.department.name : g.category;
    if (g.assigned_officer) {
      if (offName) offName.textContent = g.assigned_officer.full_name;
      if (offMeta) {
        offMeta.textContent = (g.assigned_officer.ward || g.ward || 'Municipal Zone') +
          (g.assigned_officer.employee_id ? ' • ' + g.assigned_officer.employee_id : '');
      }
      if (offContact) {
        offContact.textContent = [g.assigned_officer.mobile, g.assigned_officer.email].filter(Boolean).join(' • ');
      }
    } else {
      if (offName) offName.textContent = 'Awaiting Officer Assignment';
      if (offMeta) offMeta.textContent = g.ward || 'Pending routing';
      if (offContact) offContact.textContent = '';
    }
    if (bannerText) {
      bannerText.textContent = 'Live status: ' + (g.status || '').toUpperCase() +
        (g.sla && g.sla.due_at ? ' • SLA due: ' + new Date(g.sla.due_at).toLocaleString() : '') +
        '. Is your problem resolved?';
    }
  }

  function initTracker() {
    var form = document.getElementById('track-search-form');
    var input = document.getElementById('grievance-id-input');
    var bannerText = document.getElementById('status-confirmation-text');
    var submitBtn = document.getElementById('submit-resolution-photo-btn');
    var yesBtn = document.getElementById('confirm-yes-btn');
    var noBtn = document.getElementById('confirm-no-btn');
    var photoInput = document.getElementById('resolution-photo-input');
    var photoBox = document.getElementById('resolution-photo-box');

    var activeTrackingId = '';
    var selectedChoice = null;

    if (yesBtn) yesBtn.addEventListener('click', function () { selectedChoice = true; }, true);
    if (noBtn) noBtn.addEventListener('click', function () { selectedChoice = false; }, true);

    async function loadGrievance(ref) {
      if (!ref) return;
      try {
        var clean = ref.trim().replace(/^#/, '');
        var data = API.getToken()
          ? await API.getGrievance(clean).catch(function () { return API.trackGrievance(clean); })
          : await API.trackGrievance(clean);
        activeTrackingId = data.tracking_id;
        if (input) input.value = data.tracking_id;
        hydrateTrackerCard(data);
        // Remove legacy mock localStorage cache
        try { localStorage.removeItem('ctl_last_grievance'); } catch (ex) {}
      } catch (err) {
        if (bannerText) bannerText.textContent = err.message;
        API.showToast(err.message, 'error');
      }
    }

    if (form && input) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        e.stopImmediatePropagation();
        loadGrievance(input.value);
      }, true);
    }

    if (submitBtn) {
      submitBtn.addEventListener('click', async function (e) {
        e.preventDefault();
        e.stopImmediatePropagation();
        if (!activeTrackingId) {
          API.showToast('Search and load a grievance ID first.', 'error');
          return;
        }
        if (selectedChoice === null) {
          API.showToast('Choose Yes (Resolved) or No (Reopen) first.', 'error');
          return;
        }
        if (!API.getToken()) {
          API.showToast('Please log in to confirm or reopen this grievance.', 'error');
          return;
        }
        var photoFile = photoInput && photoInput.files && photoInput.files[0] ? photoInput.files[0] : null;
        var note = selectedChoice
          ? 'Citizen confirmed resolution via tracker.'
          : 'Citizen reported problem is still unresolved — reopened.';
        try {
          var updated = await API.confirmResolution(activeTrackingId, selectedChoice, note, photoFile);
          hydrateTrackerCard(updated);
          if (photoBox) photoBox.hidden = true;
          API.showToast(
            selectedChoice ? 'Confirmed resolved! Grievance closed.' : 'Grievance reopened for officer review.',
            'success'
          );
        } catch (err) {
          API.showToast(err.message, 'error');
        }
      }, true);
    }

    // Auto-load from ?id= query param
    var params = new URLSearchParams(window.location.search || '');
    var qId = params.get('id');
    if (qId) {
      loadGrievance(qId);
    } else if (API.getToken()) {
      API.listGrievances().then(function (list) {
        if (list && list.length) loadGrievance(list[0].tracking_id);
      }).catch(function () {});
    }
  }

  function initNotifications() {
    var user = API.requireAuth(['citizen', 'officer', 'admin']);
    if (!user) return;
    var sec = mountPanel('ctl-live-notifications', 'Live Notifications', 'Real-time updates for your submitted grievances.');
    var body = sec.querySelector('#ctl-live-notifications-body');

    var markAll = el('button', 'self-start px-3 py-1.5 rounded-md bg-light-primary text-light-on-primary text-label-sm hover:bg-light-secondary', 'Mark All Read');
    markAll.type = 'button';
    markAll.addEventListener('click', function () {
      API.markAllNotificationsRead().then(function () {
        API.showToast('All notifications marked as read.', 'success');
        refresh();
      }).catch(function (err) { API.showToast(err.message, 'error'); });
    });
    sec.querySelector('div').appendChild(markAll);

    function refresh() {
      body.innerHTML = '<p class="text-body-sm text-light-on-surface-variant">Loading notifications...</p>';
      API.listNotifications(false).then(function (items) {
        body.innerHTML = '';
        if (!items.length) {
          body.appendChild(el('p', 'text-body-sm text-light-on-surface-variant', 'No notifications yet.'));
          return;
        }
        items.forEach(function (n) {
          var card = el('div', 'rounded-lg border p-3 flex items-start justify-between gap-3 ' +
            (n.is_read ? 'border-light-outline-variant/50 opacity-80' : 'border-light-secondary bg-info-container/20'));
          var left = el('div', 'flex-1 min-w-0');
          left.appendChild(el('div', 'font-body text-body-md font-medium text-light-on-surface', n.title));
          left.appendChild(el('div', 'text-body-sm text-light-on-surface-variant', n.message));
          if (n.created_at) left.appendChild(el('div', 'text-label-sm text-light-on-surface-variant mt-1', new Date(n.created_at).toLocaleString()));
          card.appendChild(left);
          if (!n.is_read) {
            var btn = el('button', 'px-2.5 py-1 rounded-md border border-light-outline-variant text-label-sm hover:bg-light-surface-container', 'Mark Read');
            btn.type = 'button';
            btn.addEventListener('click', function () {
              API.markNotificationRead(n.id).then(refresh).catch(function (err) { API.showToast(err.message, 'error'); });
            });
            card.appendChild(btn);
          }
          body.appendChild(card);
        });
      }).catch(function (err) {
        body.innerHTML = '';
        body.appendChild(el('p', 'text-body-sm text-overdue', err.message));
      });
    }
    refresh();
  }

  function initProfile() {
    var user = API.requireAuth(['citizen', 'officer', 'admin']);
    if (!user) return;
    API.hydrateProfileElements(user);
    var sec = mountPanel('ctl-live-profile', 'Edit Profile', 'Changes are saved to your account and applied immediately across the portal.');
    var body = sec.querySelector('#ctl-live-profile-body');
    body.innerHTML = '<p class="text-body-sm text-light-on-surface-variant">Loading profile...</p>';

    Promise.all([
      API.getMe(),
      API.citizenDashboard().catch(function () { return null; })
    ]).then(function (results) {
      var me = results[0];
      var dash = results[1];
      API.saveSession(API.getToken(), me);
      API.hydrateProfileElements(me);
      if (dash && dash.summary) {
        var mTot = document.getElementById('ctl-prof-metric-total');
        var mRes = document.getElementById('ctl-prof-metric-resolved');
        var mOpen = document.getElementById('ctl-prof-metric-open');
        if (mTot) mTot.textContent = String(dash.summary.total || 0);
        if (mRes) mRes.textContent = String(dash.summary.resolved || 0);
        if (mOpen) mOpen.textContent = String(dash.summary.open || 0);
      }

      body.innerHTML = '';
      var form = el('form', 'grid grid-cols-1 sm:grid-cols-2 gap-3');
      function addField(label, id, value, disabled) {
        var wrap = el('label', 'flex flex-col gap-1 text-label-sm text-light-on-surface-variant');
        wrap.appendChild(document.createTextNode(label));
        var inp = el('input', 'px-3 py-2 rounded-md border border-light-outline-variant bg-light-surface-container-lowest text-light-on-surface text-body-md');
        inp.id = id;
        inp.value = value || '';
        if (disabled) inp.disabled = true;
        wrap.appendChild(inp);
        form.appendChild(wrap);
        return inp;
      }
      var nameInp = addField('Full Name', 'ctl-prof-name', me.full_name, false);
      nameInp.required = true;
      nameInp.minLength = 2;
      addField('Email', 'ctl-prof-email', me.email, true);
      var mobileInp = addField('Mobile', 'ctl-prof-mobile', me.mobile, false);
      var wardInp = addField('Ward', 'ctl-prof-ward', me.ward, false);
      addField('Role', 'ctl-prof-role', me.role.toUpperCase(), true);
      addField('Department', 'ctl-prof-dept', me.department_name || 'N/A', true);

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
          ward: wardInp.value.trim()
        }).then(function (updated) {
          API.saveSession(API.getToken(), updated);
          API.hydrateProfileElements(updated);
          nameInp.value = updated.full_name || '';
          mobileInp.value = updated.mobile || '';
          wardInp.value = updated.ward || '';
          statusNote.textContent = 'Saved and synced across portal.';
          statusNote.classList.remove('hidden');
          API.showToast('Profile saved.', 'success');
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
    if (API.getToken() && page.indexOf('citizen_profile') === -1) {
      API.getMe().then(function (me) {
        API.saveSession(API.getToken(), me);
        API.hydrateProfileElements(me);
      }).catch(function () {});
    }
    if (page.indexOf('citizen_home_dashboard') !== -1) initDashboard();
    else if (page.indexOf('new_service_request_form') !== -1) initNewGrievanceForm();
    else if (page.indexOf('service_request_status_tracker') !== -1) initTracker();
    else if (page.indexOf('citizen_notifications') !== -1) initNotifications();
    else if (page.indexOf('citizen_profile') !== -1) initProfile();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
