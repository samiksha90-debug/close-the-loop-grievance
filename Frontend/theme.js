/* Close the Loop — Global Dark/Light Theme Manager (synced across all 36 pages via localStorage) */
(function () {
  var STORAGE_KEY = 'ctl_theme';
  var STYLE_ID = 'ctl-global-dark-theme';

  var DARK_CSS = [
    'html.dark { color-scheme: dark; }',
    'html.dark body,',
    'html.dark .bg-light-background,',
    'html.dark .bg-light-surface,',
    'html.dark .bg-light-surface-dim,',
    'html.dark .bg-slate-50,',
    'html.dark .bg-gray-50 {',
    '  background-color: #101417 !important;',
    '  color: #E0E3E7 !important;',
    '}',
    'html.dark main { background-color: transparent; }',

    /* Elevated surfaces: cards, headers, modals, tables, panels */
    'html.dark .bg-white,',
    'html.dark .bg-light-surface-bright,',
    'html.dark .bg-light-surface-container-lowest {',
    '  background-color: #181C1F !important;',
    '}',
    'html.dark .bg-white\\/95, html.dark .bg-white\\/90, html.dark .bg-white\\/80 {',
    '  background-color: rgba(24, 28, 31, 0.94) !important;',
    '}',
    'html.dark .bg-light-surface-container-low,',
    'html.dark .bg-slate-100,',
    'html.dark .bg-gray-100 {',
    '  background-color: #1C2023 !important;',
    '}',
    'html.dark .bg-light-surface-container,',
    'html.dark .bg-light-surface-container-high,',
    'html.dark .bg-light-surface-variant,',
    'html.dark .bg-slate-200,',
    'html.dark .bg-gray-200 {',
    '  background-color: #262A2E !important;',
    '}',
    'html.dark .bg-light-surface-container-highest {',
    '  background-color: #313538 !important;',
    '}',

    /* Borders & dividers */
    'html.dark .border-light-outline-variant,',
    'html.dark .border-light-outline-variant\\/50,',
    'html.dark .border-light-outline-variant\\/60,',
    'html.dark .border-light-outline-variant\\/70,',
    'html.dark .border-slate-100,',
    'html.dark .border-slate-200,',
    'html.dark .border-slate-300,',
    'html.dark .border-gray-100,',
    'html.dark .border-gray-200,',
    'html.dark .border-gray-300,',
    'html.dark .divide-light-outline-variant > :not([hidden]) ~ :not([hidden]),',
    'html.dark .divide-slate-200 > :not([hidden]) ~ :not([hidden]),',
    'html.dark .divide-gray-200 > :not([hidden]) ~ :not([hidden]) {',
    '  border-color: #343A40 !important;',
    '}',
    'html.dark .border-light-outline {',
    '  border-color: #4A515A !important;',
    '}',

    /* Text tokens */
    'html.dark .text-light-on-background,',
    'html.dark .text-light-on-surface,',
    'html.dark .text-slate-900,',
    'html.dark .text-slate-800,',
    'html.dark .text-gray-900,',
    'html.dark .text-gray-800,',
    'html.dark .text-neutral-900,',
    'html.dark .text-black {',
    '  color: #E0E3E7 !important;',
    '}',
    'html.dark .text-light-on-surface-variant,',
    'html.dark .text-slate-700,',
    'html.dark .text-slate-600,',
    'html.dark .text-slate-500,',
    'html.dark .text-gray-700,',
    'html.dark .text-gray-600,',
    'html.dark .text-gray-500 {',
    '  color: #B4BBC6 !important;',
    '}',
    'html.dark .text-slate-400, html.dark .text-gray-400 {',
    '  color: #8E96A4 !important;',
    '}',
    'html.dark .text-light-primary,',
    'html.dark .text-light-on-primary-container {',
    '  color: #AEC6FF !important;',
    '}',
    'html.dark .text-light-secondary,',
    'html.dark .text-light-on-secondary-container {',
    '  color: #ADC7FF !important;',
    '}',

    /* Keep text inside dark/brand buttons and navy sidebars bright white */
    'html.dark .bg-light-primary .text-white,',
    'html.dark .bg-light-primary,',
    'html.dark .bg-light-secondary,',
    'html.dark .bg-resolved,',
    'html.dark .bg-pending,',
    'html.dark .bg-overdue,',
    'html.dark .bg-info,',
    'html.dark aside.bg-light-primary,',
    'html.dark aside.bg-\\[\\#0D2B5B\\],',
    'html.dark header.bg-light-primary,',
    'html.dark nav.bg-light-primary {',
    '  color: #FFFFFF !important;',
    '}',
    'html.dark .bg-light-primary-container {',
    '  background-color: #16315E !important;',
    '  color: #D8E2FF !important;',
    '}',
    'html.dark .bg-light-secondary-container {',
    '  background-color: #123666 !important;',
    '  color: #D8E2FF !important;',
    '}',
    'html.dark .bg-light-tertiary-container {',
    '  background-color: #123821 !important;',
    '  color: #B6F0C2 !important;',
    '}',
    'html.dark .bg-light-error-container {',
    '  background-color: #4A191D !important;',
    '  color: #FFB4AB !important;',
    '}',

    /* Semantic status badges & banners */
    'html.dark .bg-resolved-container,',
    'html.dark .bg-green-50, html.dark .bg-green-100,',
    'html.dark .bg-emerald-50, html.dark .bg-emerald-100 {',
    '  background-color: #10321E !important;',
    '}',
    'html.dark .text-on-resolved-container,',
    'html.dark .text-resolved,',
    'html.dark .text-green-700, html.dark .text-green-800,',
    'html.dark .text-emerald-700, html.dark .text-emerald-800 {',
    '  color: #79DB8D !important;',
    '}',
    'html.dark .bg-pending-container,',
    'html.dark .bg-orange-50, html.dark .bg-orange-100,',
    'html.dark .bg-amber-50, html.dark .bg-amber-100,',
    'html.dark .bg-yellow-50, html.dark .bg-yellow-100 {',
    '  background-color: #3B240E !important;',
    '}',
    'html.dark .text-on-pending-container,',
    'html.dark .text-pending,',
    'html.dark .text-orange-700, html.dark .text-orange-800,',
    'html.dark .text-amber-700, html.dark .text-amber-800 {',
    '  color: #FDBA74 !important;',
    '}',
    'html.dark .bg-overdue-container,',
    'html.dark .bg-red-50, html.dark .bg-red-100 {',
    '  background-color: #42171A !important;',
    '}',
    'html.dark .text-on-overdue-container,',
    'html.dark .text-overdue,',
    'html.dark .text-red-700, html.dark .text-red-800 {',
    '  color: #FCA5A5 !important;',
    '}',
    'html.dark .bg-info-container,',
    'html.dark .bg-blue-50, html.dark .bg-blue-100 {',
    '  background-color: #12294D !important;',
    '}',
    'html.dark .text-on-info-container,',
    'html.dark .text-info,',
    'html.dark .text-blue-700, html.dark .text-blue-800 {',
    '  color: #93C5FD !important;',
    '}',

    /* Inputs, selects, textareas */
    'html.dark input:not([type="checkbox"]):not([type="radio"]):not([type="range"]):not([type="file"]),',
    'html.dark select,',
    'html.dark textarea {',
    '  background-color: #14181C !important;',
    '  color: #E0E3E7 !important;',
    '  border-color: #3B424B !important;',
    '}',
    'html.dark input::placeholder, html.dark textarea::placeholder {',
    '  color: #7D8694 !important;',
    '}',

    /* Hover states & tables */
    'html.dark .hover\\:bg-light-surface-container:hover,',
    'html.dark .hover\\:bg-light-surface-container-low:hover,',
    'html.dark .hover\\:bg-slate-50:hover,',
    'html.dark .hover\\:bg-slate-100:hover,',
    'html.dark .hover\\:bg-gray-50:hover,',
    'html.dark .hover\\:bg-gray-100:hover {',
    '  background-color: #2B3036 !important;',
    '}',
    'html.dark thead, html.dark th {',
    '  background-color: #1C2023 !important;',
    '  color: #C4C6D0 !important;',
    '}',
    'html.dark tr { border-color: #2D3238 !important; }',

    /* Cards/buttons subtle shadow tuning */
    'html.dark .shadow-sm, html.dark .shadow, html.dark .shadow-md, html.dark .shadow-lg {',
    '  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.35) !important;',
    '}',

    /* Floating theme toggle button (shown on pages without #theme-toggle) */
    '#ctl-floating-theme-toggle {',
    '  position: fixed; right: 16px; bottom: 16px; z-index: 9990;',
    '  display: inline-flex; align-items: center; gap: 6px;',
    '  padding: 8px 12px; border-radius: 9999px;',
    '  font-family: inherit; font-size: 12px; font-weight: 600;',
    '  cursor: pointer; border: 1px solid #C4C6D0;',
    '  background: #FFFFFF; color: #181C1F;',
    '  box-shadow: 0 6px 18px rgba(13, 43, 91, 0.16);',
    '  transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease;',
    '}',
    '#ctl-floating-theme-toggle:hover { opacity: 0.92; }',
    'html.dark #ctl-floating-theme-toggle {',
    '  background: #1C2023; color: #E0E3E7; border-color: #44474F;',
    '  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.45);',
    '}'
  ].join('\n');

  function ensureStyleTag() {
    if (document.getElementById(STYLE_ID)) return;
    var style = document.createElement('style');
    style.id = STYLE_ID;
    style.textContent = DARK_CSS;
    (document.head || document.documentElement).appendChild(style);
  }

  function getTheme() {
    try {
      return localStorage.getItem(STORAGE_KEY) === 'dark' ? 'dark' : 'light';
    } catch (e) {
      return 'light';
    }
  }

  function syncButtons(isDark) {
    var existingIcon = document.getElementById('theme-toggle-icon');
    var existingLabel = document.getElementById('theme-toggle-label');
    var existingBtn = document.getElementById('theme-toggle');
    if (existingIcon) existingIcon.textContent = isDark ? 'light_mode' : 'dark_mode';
    if (existingLabel) existingLabel.textContent = isDark ? 'Light' : 'Dark';
    if (existingBtn) existingBtn.setAttribute('aria-pressed', isDark ? 'true' : 'false');

    var floatBtn = document.getElementById('ctl-floating-theme-toggle');
    if (floatBtn) {
      floatBtn.setAttribute('aria-pressed', isDark ? 'true' : 'false');
      floatBtn.setAttribute('aria-label', isDark ? 'Switch to light mode' : 'Switch to dark mode');
      floatBtn.innerHTML =
        '<span aria-hidden="true" style="font-size:14px;line-height:1;">' +
        (isDark ? '&#9728;&#65039;' : '&#127769;') +
        '</span><span>' +
        (isDark ? 'Light' : 'Dark') +
        '</span>';
    }
  }

  function applyTheme(theme) {
    ensureStyleTag();
    var isDark = theme === 'dark';
    document.documentElement.classList.toggle('dark', isDark);
    document.documentElement.setAttribute('data-theme', isDark ? 'dark' : 'light');
    syncButtons(isDark);
  }

  function setTheme(theme) {
    var normalized = theme === 'dark' ? 'dark' : 'light';
    try {
      localStorage.setItem(STORAGE_KEY, normalized);
    } catch (e) {}
    applyTheme(normalized);
  }

  function toggleTheme() {
    var next = document.documentElement.classList.contains('dark') ? 'light' : 'dark';
    setTheme(next);
  }

  function mountFloatingToggle() {
    // Do not duplicate on pages that already have their own #theme-toggle button
    if (document.getElementById('theme-toggle')) return;
    if (document.getElementById('ctl-floating-theme-toggle')) return;
    if (!document.body) return;

    var btn = document.createElement('button');
    btn.id = 'ctl-floating-theme-toggle';
    btn.type = 'button';
    btn.addEventListener('click', toggleTheme);
    document.body.appendChild(btn);
    syncButtons(document.documentElement.classList.contains('dark'));
  }

  // Expose helper globally
  window.CTLTheme = {
    get: getTheme,
    set: setTheme,
    toggle: toggleTheme,
    apply: applyTheme
  };

  // Apply immediately in <head> to prevent white flash on navigation
  applyTheme(getTheme());

  // Re-sync on DOM ready and mount floating toggle on inner pages
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      applyTheme(getTheme());
      mountFloatingToggle();
    });
  } else {
    mountFloatingToggle();
  }

  // Sync live across open browser tabs when theme changes
  window.addEventListener('storage', function (event) {
    if (event.key === STORAGE_KEY) {
      applyTheme(event.newValue === 'dark' ? 'dark' : 'light');
    }
  });
})();
