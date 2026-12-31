/* Close the Loop — Unobtrusive Floating Citizen AI Assistant (powered by Gemini API) */
(function () {
  if (!window.CTL_API) return;
  if (document.getElementById('ctl-ai-chat-fab')) return;

  function mount() {
    if (!document.body) return;

    var fab = document.createElement('button');
    fab.id = 'ctl-ai-chat-fab';
    fab.type = 'button';
    fab.textContent = 'AI Help';
    fab.setAttribute('aria-label', 'Open Close the Loop AI Assistant');
    fab.style.cssText =
      'position:fixed;right:16px;bottom:60px;z-index:9989;' +
      'padding:8px 14px;border-radius:9999px;border:none;cursor:pointer;' +
      'background:#0D2B5B;color:#FFFFFF;font-family:inherit;font-size:12px;font-weight:600;' +
      'box-shadow:0 6px 18px rgba(13,43,91,0.28);';

    var box = document.createElement('div');
    box.id = 'ctl-ai-chat-drawer';
    box.hidden = true;
    box.style.cssText =
      'position:fixed;right:16px;bottom:104px;z-index:9991;width:320px;max-width:calc(100vw - 32px);' +
      'background:#FFFFFF;color:#181C1F;border:1px solid #C4C6D0;border-radius:14px;' +
      'box-shadow:0 12px 32px rgba(0,0,0,0.22);display:flex;flex-direction:column;overflow:hidden;';

    box.innerHTML =
      '<div style="background:#0D2B5B;color:#FFFFFF;padding:10px 14px;display:flex;justify-content:space-between;align-items:center;">' +
        '<span style="font-size:13px;font-weight:600;">Close the Loop AI Assistant</span>' +
        '<button type="button" id="ctl-ai-chat-close" style="background:none;border:none;color:#FFFFFF;cursor:pointer;font-size:16px;">&times;</button>' +
      '</div>' +
      '<div id="ctl-ai-chat-messages" style="padding:12px;max-height:240px;overflow-y:auto;display:flex;flex-direction:column;gap:8px;font-size:12px;">' +
        '<div style="background:#F1F4F8;padding:8px 10px;border-radius:10px;color:#181C1F;">Ask me about filing a grievance, tracking IDs, SLA timelines, or confirming resolution.</div>' +
      '</div>' +
      '<form id="ctl-ai-chat-form" style="display:flex;gap:6px;padding:10px;border-top:1px solid #E0E2ED;">' +
        '<input id="ctl-ai-chat-input" type="text" placeholder="Ask a question..." style="flex:1;padding:7px 10px;border:1px solid #C4C6D0;border-radius:8px;font-size:12px;" />' +
        '<button type="submit" style="padding:7px 12px;border:none;border-radius:8px;background:#0058BB;color:#FFFFFF;font-size:12px;font-weight:600;cursor:pointer;">Send</button>' +
      '</form>';

    document.body.appendChild(fab);
    document.body.appendChild(box);

    var closeBtn = box.querySelector('#ctl-ai-chat-close');
    var form = box.querySelector('#ctl-ai-chat-form');
    var input = box.querySelector('#ctl-ai-chat-input');
    var msgs = box.querySelector('#ctl-ai-chat-messages');

    function appendMsg(text, isUser) {
      var d = document.createElement('div');
      d.textContent = text;
      d.style.cssText = isUser
        ? 'align-self:flex-end;background:#0D2B5B;color:#FFFFFF;padding:8px 10px;border-radius:10px;max-width:85%;'
        : 'align-self:flex-start;background:#F1F4F8;color:#181C1F;padding:8px 10px;border-radius:10px;max-width:85%;white-space:pre-wrap;';
      msgs.appendChild(d);
      msgs.scrollTop = msgs.scrollHeight;
    }

    fab.addEventListener('click', function () { box.hidden = !box.hidden; if (!box.hidden) input.focus(); });
    closeBtn.addEventListener('click', function () { box.hidden = true; });
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var q = (input.value || '').trim();
      if (!q) return;
      input.value = '';
      appendMsg(q, true);
      var tid = (new URLSearchParams(window.location.search || '')).get('id') || '';
      window.CTL_API.aiChat(q, tid).then(function (res) {
        appendMsg(res.reply || 'No response received.', false);
      }).catch(function (err) {
        appendMsg('AI Assistant unavailable: ' + err.message, false);
      });
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount);
  else mount();
})();
