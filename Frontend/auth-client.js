/* Close the Loop — Live Auth, Registration & OTP Client */
(function () {
  if (!window.CTL_API) return;
  var API = window.CTL_API;

  var pendingOtpEmail = '';
  var pendingOtpPurpose = 'login';
  var pendingRole = 'citizen';

  function getNotice(form, id) {
    var existing = document.getElementById(id);
    if (existing) return existing;
    var el = document.createElement('p');
    el.id = id;
    el.setAttribute('role', 'alert');
    el.className = 'font-body text-body-sm px-3 py-2 rounded-md';
    if (form) form.appendChild(el);
    return el;
  }

  function setNotice(el, message, isOk) {
    if (!el) return;
    if (!message) {
      el.hidden = true;
      el.textContent = '';
      return;
    }
    el.hidden = false;
    el.className =
      'font-body text-body-sm px-3 py-2 rounded-md ' +
      (isOk
        ? 'bg-resolved-container text-on-resolved-container'
        : 'bg-overdue-container text-on-overdue-container');
    el.textContent = message;
  }

  function switchPanel(mode) {
    var panelLogin = document.getElementById('panel-login');
    var panelReg = document.getElementById('panel-register');
    var panelOtp = document.getElementById('panel-otp');
    if (panelLogin) panelLogin.hidden = mode !== 'login';
    if (panelReg) panelReg.hidden = mode !== 'register';
    if (panelOtp) panelOtp.hidden = mode !== 'otp';
  }

  function showDebugOtpIfPresent(noticeEl, res, baseMsg) {
    if (res && res.debug_otp) {
      setNotice(noticeEl, baseMsg + ' (Dev OTP: ' + res.debug_otp + ')', true);
    } else {
      setNotice(noticeEl, baseMsg, true);
    }
  }

  function getOtpCode() {
    var code = '';
    document.querySelectorAll('.otp-digit').forEach(function (inp) {
      code += (inp.value || '').trim();
    });
    return code;
  }

  function bindAuth() {
    var panelLogin = document.getElementById('panel-login');
    var panelReg = document.getElementById('panel-register');
    var panelOtp = document.getElementById('panel-otp');
    var verifyLink = document.getElementById('verify-otp-link');
    var resendBtn = document.getElementById('resend-otp-btn');
    var otpTargetEmail = document.getElementById('otp-target-email');
    var otpTimerLabel = document.getElementById('otp-timer-label');
    var forgotLink = document.querySelector('a[href="#forgot-password"]');

    // Show expired/required message from query params
    var qs = window.location.search || '';
    if (qs.indexOf('expired=1') !== -1 && panelLogin) {
      setNotice(getNotice(panelLogin, 'login-notice'), 'Your session has expired. Please sign in again.', false);
    } else if (qs.indexOf('auth=required') !== -1 && panelLogin) {
      setNotice(getNotice(panelLogin, 'login-notice'), 'Please sign in to access that portal.', false);
    }

    // Intercept Login submit in capture phase to override mock handler
    if (panelLogin) {
      panelLogin.addEventListener('submit', async function (e) {
        e.preventDefault();
        e.stopImmediatePropagation();
        var notice = getNotice(panelLogin, 'login-notice');
        var emailEl = document.getElementById('login-email');
        var pwdEl = document.getElementById('login-password');
        var email = emailEl ? emailEl.value.trim() : '';
        var password = pwdEl ? pwdEl.value : '';

        if (!email || email.indexOf('@') === -1) {
          setNotice(notice, 'Please enter a valid email address.', false);
          if (emailEl) emailEl.focus();
          return;
        }
        if (!password) {
          setNotice(notice, 'Please enter your password.', false);
          if (pwdEl) pwdEl.focus();
          return;
        }

        setNotice(notice, 'Signing in and sending OTP...', true);
        try {
          var loginRes = await API.login(email, password);
          API.saveSession(loginRes.access_token, loginRes.user);
          pendingRole = (loginRes.user && loginRes.user.role) || 'citizen';
          pendingOtpEmail = email;
          pendingOtpPurpose = 'login';

          var otpRes = await API.sendOtp(email, 'login');
          if (otpTargetEmail) otpTargetEmail.textContent = email;
          if (otpTimerLabel) {
            otpTimerLabel.textContent = 'Expires in ' + (otpRes.expires_in_minutes || 10) + ' min';
          }
          showDebugOtpIfPresent(getNotice(panelOtp, 'otp-notice'), otpRes, 'OTP sent to ' + email + '.');
          switchPanel('otp');
          var firstDigit = document.querySelector('.otp-digit');
          if (firstDigit) firstDigit.focus();
        } catch (err) {
          setNotice(notice, err.message || 'Login failed. Check your credentials.', false);
        }
      }, true);
    }

    // Intercept Registration submit in capture phase
    if (panelReg) {
      panelReg.addEventListener('submit', async function (e) {
        e.preventDefault();
        e.stopImmediatePropagation();
        var notice = getNotice(panelReg, 'reg-notice');
        var nameEl = document.getElementById('reg-name');
        var emailEl = document.getElementById('reg-email');
        var pwdEl = document.getElementById('reg-password');
        var confirmEl = document.getElementById('reg-confirm-password');

        var fullName = nameEl ? nameEl.value.trim() : '';
        var email = emailEl ? emailEl.value.trim() : '';
        var password = pwdEl ? pwdEl.value : '';
        var confirm = confirmEl ? confirmEl.value : '';

        if (!fullName) {
          setNotice(notice, 'Please enter your full name.', false);
          return;
        }
        if (!email || email.indexOf('@') === -1) {
          setNotice(notice, 'Please enter a valid email address.', false);
          return;
        }
        if (password.length < 8) {
          setNotice(notice, 'Password must be at least 8 characters long.', false);
          return;
        }
        if (password !== confirm) {
          setNotice(notice, 'Passwords do not match.', false);
          return;
        }

        setNotice(notice, 'Creating your account...', true);
        try {
          var regRes = await API.register({
            full_name: fullName,
            email: email,
            password: password,
            role: 'citizen'
          });
          API.saveSession(regRes.access_token, regRes.user);
          pendingRole = 'citizen';
          pendingOtpEmail = email;
          pendingOtpPurpose = 'register';

          var otpRes = await API.sendOtp(email, 'register');
          if (otpTargetEmail) otpTargetEmail.textContent = email;
          if (otpTimerLabel) {
            otpTimerLabel.textContent = 'Expires in ' + (otpRes.expires_in_minutes || 10) + ' min';
          }
          showDebugOtpIfPresent(getNotice(panelOtp, 'otp-notice'), otpRes, 'Account created! Enter the OTP sent to ' + email + '.');
          switchPanel('otp');
          var firstDigit = document.querySelector('.otp-digit');
          if (firstDigit) firstDigit.focus();
        } catch (err) {
          setNotice(notice, err.message || 'Registration failed.', false);
        }
      }, true);
    }

    // Intercept OTP verify button in capture phase
    if (verifyLink) {
      verifyLink.addEventListener('click', async function (e) {
        e.preventDefault();
        e.stopImmediatePropagation();
        var notice = getNotice(panelOtp, 'otp-notice');
        var code = getOtpCode();
        if (!/^[0-9]{6}$/.test(code)) {
          setNotice(notice, 'Please enter all 6 numeric OTP digits.', false);
          return;
        }
        if (!pendingOtpEmail) {
          setNotice(notice, 'Please submit login or registration first.', false);
          switchPanel('login');
          return;
        }

        setNotice(notice, 'Verifying OTP...', true);
        try {
          var res = await API.verifyOtp(pendingOtpEmail, code, pendingOtpPurpose);
          if (res.access_token) {
            API.saveSession(res.access_token, res.user);
          }
          var targetRole = (res.user && res.user.role) || (API.getUser() && API.getUser().role) || pendingRole;
          window.location.href = API.getDashboardUrl(targetRole);
        } catch (err) {
          setNotice(notice, err.message || 'Invalid or expired OTP.', false);
        }
      }, true);
    }

    // Resend OTP
    if (resendBtn) {
      resendBtn.addEventListener('click', async function (e) {
        e.preventDefault();
        e.stopImmediatePropagation();
        var notice = getNotice(panelOtp, 'otp-notice');
        if (!pendingOtpEmail) {
          setNotice(notice, 'Enter your email on the login form first.', false);
          return;
        }
        try {
          var otpRes = await API.sendOtp(pendingOtpEmail, pendingOtpPurpose);
          showDebugOtpIfPresent(notice, otpRes, 'New OTP sent to ' + pendingOtpEmail + '.');
        } catch (err) {
          setNotice(notice, err.message || 'Could not resend OTP.', false);
        }
      }, true);
    }

    // Forgot Password flow using live OTP reset endpoints
    if (forgotLink) {
      forgotLink.addEventListener('click', async function (e) {
        e.preventDefault();
        e.stopImmediatePropagation();
        var notice = getNotice(panelLogin, 'login-notice');
        var emailEl = document.getElementById('login-email');
        var email = emailEl ? emailEl.value.trim() : '';
        if (!email || email.indexOf('@') === -1) {
          setNotice(notice, 'Enter your email address above, then click Forgot Password.', false);
          if (emailEl) emailEl.focus();
          return;
        }
        try {
          var otpRes = await API.sendOtp(email, 'reset');
          var hint = otpRes.debug_otp ? ' (Dev OTP: ' + otpRes.debug_otp + ')' : '';
          var code = window.prompt('Enter the 6-digit reset OTP sent to ' + email + hint);
          if (!code) return;
          var newPwd = window.prompt('Enter your new password (minimum 8 characters):');
          if (!newPwd || newPwd.length < 8) {
            setNotice(notice, 'Password must be at least 8 characters long.', false);
            return;
          }
          await API.resetPassword(email, code.trim(), newPwd);
          setNotice(notice, 'Password updated! You can now log in with your new password.', true);
        } catch (err) {
          setNotice(notice, err.message || 'Password reset failed.', false);
        }
      }, true);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindAuth);
  } else {
    bindAuth();
  }
})();
