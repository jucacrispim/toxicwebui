/* No framework, no build step. The pages are whole documents rendered by the
 * server, and this file holds the few things that need a script.
 *
 * Where the browser parses the `@view-transition` rule in style.css, the
 * document swap is a real navigation and the browser animates it on its own.
 * The last block here is a shim for the browsers that do not parse that rule
 * yet: it swaps the body inside startViewTransition.
 */

(function () {
  'use strict';

  var root = document.documentElement;
  var STORAGE_KEY = 'toxic-theme';
  // base.html writes the translated labels here, so the script and the pages
  // say the same thing. The literals below are the fallback.
  var I18N = window.TOXIC_I18N || {};

  function tr(key, fallback) {
    return I18N[key] || fallback;
  }

  function currentTheme() {
    if (root.dataset.theme) {
      return root.dataset.theme;
    }
    return matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }

  // icons and labels have to follow the theme, not just the colours
  function syncThemeControls(theme) {
    var icon = theme === 'dark' ? 'sun' : 'moon';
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
        use.setAttribute('href', href + '#' + icon);
      }
    });

    // the UI settings page has its own switch for the same value
    document.querySelectorAll('[data-theme-switch]').forEach(function (input) {
      input.checked = theme === 'dark';
    });
  }

  function applyTheme(theme) {
    root.dataset.theme = theme;
    localStorage.setItem(STORAGE_KEY, theme);
    syncThemeControls(theme);
  }

  function toggleTheme() {
    var next = currentTheme() === 'dark' ? 'light' : 'dark';

    if (!document.startViewTransition) {
      applyTheme(next);
      return;
    }
    // the theme swap is a colour change only, so a cross-fade is enough
    document.startViewTransition(function () {
      applyTheme(next);
    });
  }

  syncThemeControls(currentTheme());

  document.addEventListener('click', function (ev) {
    var themeBtn = ev.target.closest('[data-theme-toggle]');
    if (themeBtn) {
      toggleTheme();
      return;
    }

    var themeSwitch = ev.target.closest('[data-theme-switch]');
    if (themeSwitch) {
      applyTheme(themeSwitch.checked ? 'dark' : 'light');
      return;
    }

    var copyBtn = ev.target.closest('[data-copy]');
    if (copyBtn) {
      ev.preventDefault();
      var value = copyBtn.dataset.copy;
      navigator.clipboard.writeText(value).then(function () {
        var was = copyBtn.textContent;
        copyBtn.textContent = tr('copied', 'copied');
        copyBtn.classList.add('is-copied');
        setTimeout(function () {
          copyBtn.textContent = was;
          copyBtn.classList.remove('is-copied');
        }, 1200);
      });
      return;
    }

    var revealBtn = ev.target.closest('[data-reveal]');
    if (revealBtn) {
      var row = revealBtn.closest('[data-secret-row]');
      var valueInput = row.querySelector('.secret-value');
      var mask = row.querySelector('.secret-mask');
      var shown = !valueInput.hidden;

      valueInput.hidden = shown;
      mask.hidden = !shown;
      revealBtn.textContent = shown ? 'show' : 'hide';
      if (!shown) {
        valueInput.focus();
      }
      return;
    }

    var followBtn = ev.target.closest('[data-follow]');
    if (followBtn) {
      var term = followBtn.closest('.step-body').querySelector('.term');
      term.scrollTop = term.scrollHeight;
      followBtn.classList.toggle('is-on');
      return;
    }
  });

  // the repository list arrives whole from the server, so filtering it is a
  // matter of hiding cards by name
  var repoFilter = document.querySelector('[data-repo-filter]');
  if (repoFilter) {
    repoFilter.addEventListener('input', function () {
      var term = repoFilter.value.trim().toLowerCase();
      document.querySelectorAll('[data-repo-card]').forEach(function (card) {
        card.hidden = term !== '' && card.dataset.name.indexOf(term) < 0;
      });
    });
  }
})();

/* Same-document navigation, for the browsers that do not parse the
 * `@view-transition` rule.
 *
 * This listener is registered after the one above, so a click that was already
 * handled (theme, copy, reveal, follow) arrives here with defaultPrevented set
 * and is left alone.
 */

(function () {
  'use strict';

  // asking whether the at-rule survives the parse beats sniffing the user
  // agent: the day the browser ships it, the shim stops running by itself
  function parsesCrossDocument() {
    var doc = document.implementation.createHTMLDocument('');
    var style = doc.createElement('style');
    style.textContent = '@view-transition { navigation: auto }';
    doc.head.append(style);

    // an unsupported at-rule is dropped while parsing, so the sheet is empty
    return Boolean(style.sheet && style.sheet.cssRules.length);
  }

  if (!document.startViewTransition || parsesCrossDocument()) {
    return;
  }

  var cache = new Map();
  var running = false;

  function load(url) {
    if (!cache.has(url)) {
      cache.set(url, fetch(url, { credentials: 'same-origin' }).then(function (res) {
        if (!res.ok) {
          throw new Error('HTTP ' + res.status);
        }
        return res.text();
      }));
    }
    return cache.get(url);
  }

  // the shape of a link decides it, not the element: a click with a modifier
  // or on a target=_blank has to keep doing what the browser does
  function target(link, ev) {
    if (ev.defaultPrevented || ev.button !== 0) { return null; }
    if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) { return null; }
    if (link.target && link.target !== '_self') { return null; }
    if (link.hasAttribute('download') || link.dataset.noroute) { return null; }

    var url = new URL(link.href, location.href);
    if (url.origin !== location.origin) { return null; }
    // anything the server renders is a page, anything under /static is not
    if (url.pathname.startsWith('/static/')) { return null; }
    if (url.pathname === location.pathname && url.search === location.search) { return null; }
    return url;
  }

  function swap(html) {
    var next = new DOMParser().parseFromString(html, 'text/html');
    var body = document.adoptNode(next.body);

    document.title = next.title;
    document.body.replaceWith(body);

    // the document changed without a navigation, so the screen reader would
    // keep reading the old page if the focus did not move
    var heading = body.querySelector('.main h1');
    if (heading) {
      heading.setAttribute('tabindex', '-1');
      heading.focus({ preventScroll: true });
    }
  }

  function go(url, push) {
    return load(url).then(function (html) {
      if (push) {
        history.pushState({}, '', url);
      }

      if (running) {
        swap(html);
        return null;
      }
      running = true;

      return document.startViewTransition(function () {
        swap(html);
      }).finished.catch(function () {}).then(function () {
        running = false;
      });
    }).catch(function () {
      // any failure here means the shim is worse than the real navigation
      location.href = url;
    });
  }

  document.addEventListener('click', function (ev) {
    var link = ev.target.closest('a[href]');
    if (!link) { return; }

    var url = target(link, ev);
    if (!url) { return; }

    ev.preventDefault();
    go(url.href, true);
  });

  // the transition only starts after the fetch lands, so hovering is what
  // keeps the click feeling immediate
  document.addEventListener('pointerover', function (ev) {
    var link = ev.target.closest('a[href]');
    if (!link || link.origin !== location.origin) { return; }
    if (!link.pathname.startsWith('/static/')) {
      load(link.href).catch(function () {});
    }
  });

  window.addEventListener('popstate', function () {
    go(location.href, false);
  });
})();
