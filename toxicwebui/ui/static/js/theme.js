/* Light and dark, chosen by one attribute on <html>.
 *
 * style.css turns every colour with light-dark(), so there is nothing to
 * rewrite here: the attribute alone flips the page. The value lives in
 * localStorage and is applied by an inline script in <head> before the
 * first paint, which is what stops the flash of the wrong theme.
 */

(function () {
  'use strict';

  var root = document.documentElement;
  var STORAGE_KEY = 'toxic-theme';
  var tr = window.TOXIC.tr;

  function current() {
    if (root.dataset.theme) {
      return root.dataset.theme;
    }
    return matchMedia('(prefers-color-scheme: dark)').matches
      ? 'dark' : 'light';
  }

  // icons and labels have to follow the theme, not just the colours
  function sync(theme) {
    var name = theme === 'dark' ? 'sun' : 'moon';
    var label = theme === 'dark'
      ? tr('themeLight', 'Switch to light theme')
      : tr('themeDark', 'Switch to dark theme');

    document.querySelectorAll('[data-theme-toggle]').forEach(function (btn) {
      btn.setAttribute('aria-label', label);
      btn.setAttribute('title', label);
      var use = btn.querySelector('use');
      if (use) {
        // keep whatever path the server rendered, only the symbol changes
        var href = use.getAttribute('href').split('#')[0];
        use.setAttribute('href', href + '#' + name);
      }
    });

    // the UI settings page has its own switch for the same value
    document.querySelectorAll('[data-theme-switch]').forEach(function (input) {
      input.checked = theme === 'dark';
    });
  }

  function apply(theme) {
    root.dataset.theme = theme;
    localStorage.setItem(STORAGE_KEY, theme);
    sync(theme);
  }

  function toggle() {
    var next = current() === 'dark' ? 'light' : 'dark';

    if (!document.startViewTransition) {
      apply(next);
      return;
    }
    // the theme swap is a colour change only, so a cross-fade is enough
    document.startViewTransition(function () { apply(next); });
  }

  // the attribute is always on the root, even when the value came from the
  // system: the css keys on it and the scripts read it to know the theme
  root.dataset.theme = current();
  sync(current());

  document.addEventListener('click', function (ev) {
    var button = ev.target.closest('[data-theme-toggle]');
    if (button) {
      toggle();
      return;
    }

    var input = ev.target.closest('[data-theme-switch]');
    if (input) {
      apply(input.checked ? 'dark' : 'light');
    }
  });
})();
