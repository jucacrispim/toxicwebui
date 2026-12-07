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

  // a message about something the page did, gone in a few seconds
  function toast(message, status) {
    var el = document.createElement('div');
    el.className = 'toast';
    el.dataset.status = status;
    el.setAttribute('role', 'status');
    el.textContent = message;
    document.body.append(el);
    setTimeout(function () {
      el.remove();
    }, 3500);
  }

  // schedules a buildset, or one builder of it, without leaving the page
  function rerun(btn) {
    var body = new URLSearchParams({
      branch: btn.dataset.branch,
      named_tree: btn.dataset.namedTree,
      builder: btn.dataset.builder || ''
    });

    btn.disabled = true;
    btn.classList.add('is-busy');

    fetch(btn.dataset.url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: body
    }).then(function (res) {
      // the session expired, and the login page would parse as a success
      if (res.status === 401) {
        location.href = '/login';
        return null;
      }
      if (!res.ok) {
        throw new Error('HTTP ' + res.status);
      }
      return res.json();
    }).then(function (data) {
      if (!data) {
        return;
      }
      var msg = data.rerun === 'build'
        ? tr('buildRerun', 'Build re-scheduled')
        : tr('buildsetRerun', 'Buildset re-scheduled');
      toast(msg, 'success');
    }).catch(function () {
      toast(tr('rerunError', 'Error re-scheduling buildset'), 'fail');
    }).then(function () {
      btn.disabled = false;
      btn.classList.remove('is-busy');
    });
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

    var rerunBtn = ev.target.closest('[data-rerun]');
    if (rerunBtn) {
      ev.preventDefault();
      rerun(rerunBtn);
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

/* The waterfall keeps itself current.
 *
 * The master publishes an event per change, the connector consumes it and
 * the server forwards it here over a websocket. The row and the square are
 * built here because the event carries everything they need: going back to
 * the server for a fragment would query the hole once per event.
 *
 * A socket that closes is not silent. The events of the gap are gone, so the
 * page reloads and the server rebuilds the table.
 */

(function () {
  'use strict';

  var table = document.querySelector('.waterfall');
  if (!table || !window.WebSocket || !table.dataset.streamUrl) { return; }

  var SVG = 'http://www.w3.org/2000/svg';
  var I18N = window.TOXIC_I18N || {};
  var STATUS = window.TOXIC_STATUS || {};
  var STATIC_URL = I18N.staticUrl || '/static';
  // the server versions the sprite by its mtime, so the icons of the rows
  // built here match the ones the server drew
  var SPRITE_URL = I18N.spriteUrl || (STATIC_URL + '/sprite.svg');
  var RERUN_URL = table.dataset.rerunUrl;

  // the same three groups of views/waterfall.py
  var NO_COLOUR = { 'pending': true, 'ready': true, 'no builds': true,
                    'no config': true };
  var RUNNING = { 'running': true, 'preparing': true, 'cloning': true };

  function tr(key, fallback) {
    return I18N[key] || fallback;
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text) { node.textContent = text; }
    return node;
  }

  function icon(name) {
    var svg = document.createElementNS(SVG, 'svg');
    svg.setAttribute('class', 'icon');
    svg.setAttribute('aria-hidden', 'true');
    var use = document.createElementNS(SVG, 'use');
    use.setAttribute('href', SPRITE_URL + '#' + name);
    svg.appendChild(use);
    return svg;
  }

  function statusOf(status) {
    return STATUS[status] || ['pending', 'dot', status || 'unknown', false];
  }

  // mirrors utils.format_duration: the list sends seconds, a buildset sends
  // a H:MM:SS string
  function formatDuration(value) {
    var seconds;

    if (typeof value === 'number') {
      seconds = Math.floor(value);
    } else if (typeof value === 'string') {
      if (!value) { return ''; }
      var parts = /^(?:(\d+) days?, )?(\d+):(\d{2}):(\d{2})$/.exec(value);
      if (!parts) { return value; }
      seconds = (Number(parts[1]) || 0) * 86400 + Number(parts[2]) * 3600 +
        Number(parts[3]) * 60 + Number(parts[4]);
    } else {
      return '';
    }

    if (seconds < 60) { return seconds + 's'; }
    var minutes = Math.floor(seconds / 60);
    if (minutes < 60) { return minutes + 'm ' + (seconds % 60) + 's'; }
    return Math.floor(minutes / 60) + 'h ' + (minutes % 60) + 'm';
  }

  function square(build, buildsetId) {
    var info = statusOf(build.status);
    var className = 'square';
    if (RUNNING[build.status]) {
      className += ' is-running';
    } else if (NO_COLOUR[build.status]) {
      className += ' is-pending';
    }

    var link = el('a', className);
    link.href = '#' + (buildsetId || '');
    if (!NO_COLOUR[build.status]) { link.dataset.status = info[0]; }

    var bits = [(build.builder || {}).name, build.status,
                formatDuration(build.total_time)];
    link.title = bits.filter(Boolean).join(' \u00b7 ');
    return link;
  }

  function rerunButton(label, data) {
    var button = el('button', 'rerun');
    button.type = 'button';
    button.dataset.rerun = '';
    button.dataset.url = RERUN_URL;
    button.dataset.branch = data.branch || '';
    button.dataset.namedTree = data.namedTree || '';
    button.dataset.builder = data.builder || '';
    button.title = label;
    button.setAttribute('aria-label', label);
    button.appendChild(icon('refresh'));
    return button;
  }

  function durationSpan(totalTime, since) {
    var span = el('span', 'wf-duration');
    if (since) { span.dataset.since = since; }
    var text = since ? elapsed(since) : formatDuration(totalTime);
    if (text) {
      span.appendChild(icon('clock'));
      span.appendChild(el('span', 'wf-time', text));
    }
    return span;
  }

  function elapsed(since) {
    return formatDuration(Math.max(0, Math.floor(Date.now() / 1000) -
                                   Number(since)));
  }

  // the master sends dates in the project's own format, not in ISO 8601:
  // weekday, month, day, time, year, then the offset
  var STARTED = /^(\d+)\s+(\d{1,2})\s+(\d{1,2})\s+(\d{2}):(\d{2}):(\d{2})\s+(\d{4})\s+([+-])(\d{2})(\d{2})$/;

  function epochOf(value) {
    if (typeof value !== 'string') { return ''; }
    var parts = STARTED.exec(value);
    if (!parts) { return ''; }

    var local = Date.UTC(parts[7], parts[2] - 1, parts[3], parts[4],
                         parts[5], parts[6]);
    var sign = parts[8] === '-' ? -1 : 1;
    var offset = sign * (Number(parts[9]) * 60 + Number(parts[10])) * 60000;
    return Math.floor((local - offset) / 1000);
  }

  function sinceFor(totalTime, started) {
    return totalTime ? '' : epochOf(started);
  }

  function gear(running) {
    var span = el('span', 'gear' + (running ? ' is-on' : ''));
    span.setAttribute('aria-hidden', 'true');
    span.appendChild(icon('cog'));
    return span;
  }

  function buildNodes(build, buildsetId) {
    // the gear keeps its slot when the build is not running, otherwise the
    // cell would recentre and the square would jump sideways
    return [square(build, buildsetId), gear(Boolean(RUNNING[build.status]))];
  }

  function columns() {
    var head = table.tHead && table.tHead.rows[0];
    if (!head) { return []; }
    return Array.prototype.map.call(
      head.querySelectorAll('th[data-builder]'),
      function (th) { return th.dataset.builder; });
  }

  function findBuild(builds, builderId) {
    var found = null;
    (builds || []).forEach(function (build) {
      if (build.builder && String(build.builder.id) === String(builderId)) {
        found = build;
      }
    });
    return found;
  }

  function cell(builderId, build, buildset) {
    var td = el('td');
    td.dataset.builder = String(builderId);
    if (build) {
      buildNodes(build, buildset.id).forEach(function (node) {
        td.appendChild(node);
      });
    }
    td.appendChild(rerunButton(tr('rerunBuild', 'Rerun build'), {
      branch: buildset.branch, namedTree: buildset.commit,
      builder: builderId
    }));
    return td;
  }

  function buildRow(buildset) {
    var row = el('tr');
    row.dataset.buildset = String(buildset.id);

    var first = el('td', 'wf-commit');
    var title = el('span', 'wf-title');
    var link = el('a', null, buildset.title || '');
    link.href = '#' + buildset.id;
    title.appendChild(link);

    var meta = el('span', 'wf-meta');
    var branch = el('span', 'branch');
    branch.appendChild(icon('git'));
    branch.appendChild(document.createTextNode(' ' + (buildset.branch || '')));
    meta.appendChild(branch);
    meta.appendChild(el('span', 'mono',
                        String(buildset.commit || '').slice(0, 8)));
    meta.appendChild(durationSpan(buildset.total_time,
                                  sinceFor(buildset.total_time,
                                           buildset.started)));
    meta.appendChild(rerunButton(tr('rerunBuildset', 'Rerun buildset'), {
      branch: buildset.branch, namedTree: buildset.commit, builder: ''
    }));
    first.appendChild(title);
    first.appendChild(meta);
    row.appendChild(first);

    columns().forEach(function (builderId) {
      row.appendChild(cell(builderId, findBuild(buildset.builds, builderId),
                           buildset));
    });
    return row;
  }

  function rowFor(buildsetId) {
    // the ids are mongo object ids, so they need no selector escaping
    return table.tBodies[0].querySelector(
      'tr[data-buildset="' + buildsetId + '"]');
  }

  function addBuildset(buildset) {
    if (rowFor(buildset.id)) { return; }
    var body = table.tBodies[0];
    var row = buildRow(buildset);
    row.classList.add('is-new');
    body.insertBefore(row, body.firstChild);
  }

  function patchBuild(build) {
    var buildset = build.buildset || {};
    var row = rowFor(buildset.id);
    if (!row || !build.builder) { return; }

    var td = row.querySelector('td[data-builder="' + build.builder.id + '"]');
    // a builder that has no column arrived after the page was built. The
    // next load adds it, and guessing its position here would reorder the
    // table under the reader
    if (!td) { return; }

    var old = td.querySelector('.square');
    if (old) { old.remove(); }
    var stale = td.querySelector('.gear');
    if (stale) { stale.remove(); }

    var nodes = buildNodes(build, buildset.id);
    for (var i = nodes.length - 1; i >= 0; i -= 1) {
      td.insertBefore(nodes[i], td.firstChild);
    }
  }

  function patchBuildset(buildset) {
    var row = rowFor(buildset.id);
    if (!row) { return; }

    var span = row.querySelector('.wf-duration');
    var since = sinceFor(buildset.total_time, buildset.started);
    if (!span || (!since && !formatDuration(buildset.total_time))) { return; }

    span.replaceWith(durationSpan(buildset.total_time, since));
  }

  // the duration of a buildset that is still running counts here, so the
  // number moves without one request per second
  function tick() {
    document.querySelectorAll('.wf-duration[data-since]').forEach(
      function (span) {
        var node = span.querySelector('.wf-time');
        if (node) { node.textContent = elapsed(span.dataset.since); }
      });
  }

  setInterval(tick, 1000);

  function handle(data) {
    if (data.event_type === 'ready') { return; }
    if (data.event_type === 'buildset_added') { addBuildset(data); return; }
    if (data.event_type.indexOf('buildset_') === 0) {
      patchBuildset(data);
      return;
    }
    patchBuild(data);
  }

  var everConnected = false;
  var leaving = false;
  var retry = 1000;

  function connect() {
    var scheme = location.protocol === 'https:' ? 'wss://' : 'ws://';
    var socket = new WebSocket(scheme + location.host + table.dataset.streamUrl);

    socket.onmessage = function (event) {
      everConnected = true;
      handle(JSON.parse(event.data));
    };

    socket.onclose = function () {
      // the first connection failed, so the server may be starting: try
      // again. Once it worked, a close means events were missed.
      if (leaving) { return; }
      if (everConnected) { location.reload(); return; }
      setTimeout(connect, retry);
      retry = Math.min(retry * 2, 30000);
    };
  }

  window.addEventListener('pagehide', function () { leaving = true; });

  connect();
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
