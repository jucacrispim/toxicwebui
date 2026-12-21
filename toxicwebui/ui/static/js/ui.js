/* The few things every page needs, in one namespace.
 *
 * No framework and no bundler: each file under static/js is an IIFE that
 * publishes what it offers on window.TOXIC, and base.html loads them in the
 * order they depend on each other.
 */

(function () {
  'use strict';

  var SVG = 'http://www.w3.org/2000/svg';
  var I18N = window.TOXIC_I18N || {};
  var STATIC_URL = I18N.staticUrl || '/static';
  // the server versions the sprite by its mtime, so an icon built here is
  // the same file the page was rendered with
  var SPRITE_URL = I18N.spriteUrl || (STATIC_URL + '/sprite.svg');

  // what str(timedelta) produces, days included
  var DURATION = /^(?:(\d+) days?, )?(\d+):(\d{2}):(\d{2})$/;

  // the master sends dates in the project's own format, not in ISO 8601:
  // weekday, month, day, time, year, then the offset
  var STARTED = /^(\d+)\s+(\d{1,2})\s+(\d{1,2})\s+(\d{2}):(\d{2}):(\d{2})\s+(\d{4})\s+([+-])(\d{2})(\d{2})$/;

  function tr(key, fallback) {
    // read on every call and not captured at load: a navigation through the
    // shim swaps the body and the labels of the new page come with it
    var labels = window.TOXIC_I18N || I18N;
    return labels[key] || fallback;
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text) { node.textContent = text; }
    return node;
  }

  // every icon is a <use> into the sprite, which is a stack of <symbol>
  function icon(name) {
    var svg = document.createElementNS(SVG, 'svg');
    svg.setAttribute('class', 'icon');
    svg.setAttribute('aria-hidden', 'true');
    var use = document.createElementNS(SVG, 'use');
    use.setAttribute('href', SPRITE_URL + '#' + name);
    svg.appendChild(use);
    return svg;
  }

  // a message about something the page did, gone in a few seconds
  function toast(message, status) {
    var node = el('div', 'toast', message);
    node.dataset.status = status;
    node.setAttribute('role', 'status');
    document.body.appendChild(node);
    setTimeout(function () { node.remove(); }, 3500);
  }

  // mirrors utils.format_duration: the repository list sends seconds and a
  // buildset sends a H:MM:SS string
  function formatDuration(value) {
    var seconds;

    if (typeof value === 'number') {
      seconds = Math.floor(value);
    } else if (typeof value === 'string') {
      if (!value) { return ''; }
      var parts = DURATION.exec(value);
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

  // mirrors utils.epoch: a naive datetime from the master is UTC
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

  // the bar on the top edge that says a page is still coming. Created once
  // on the root element, because a navigation through the shim swaps the
  // body and the bar has to survive it
  var progress = null;
  var progressTimer = null;

  // the mark a page leaves for the document that replaces it. A navigation
  // that swaps the document takes the bar away with the old page, so the new
  // document reads the mark and finishes a bar of its own
  var PROGRESS_MARK = 'toxic-nav-progress';

  function markNavigation() {
    try {
      sessionStorage.setItem(PROGRESS_MARK, '1');
    } catch (err) { /* no storage: the bar just vanishes */ }
  }

  function consumeMark() {
    try {
      if (sessionStorage.getItem(PROGRESS_MARK) !== '1') { return false; }
      sessionStorage.removeItem(PROGRESS_MARK);
      return true;
    } catch (err) {
      return false;
    }
  }

  function clearMark() {
    try {
      sessionStorage.removeItem(PROGRESS_MARK);
    } catch (err) { /* no storage: nothing to clear */ }
  }

  function progressNode() {
    if (!progress) {
      progress = el('div', 'nav-progress');
      progress.setAttribute('aria-hidden', 'true');
      document.documentElement.appendChild(progress);
    }
    return progress;
  }

  function progressStart() {
    var bar = progressNode();

    clearTimeout(progressTimer);
    bar.className = 'nav-progress';
    bar.style.width = '0%';
    // force the layout before the width changes, otherwise the browser
    // coalesces the two values and the bar jumps to the end
    void bar.offsetWidth;
    bar.classList.add('is-running');
    bar.style.width = '80%';
    markNavigation();
  }

  function progressDone() {
    if (!progress || !progress.classList.contains('is-running')) { return; }
    var bar = progress;

    clearMark();
    clearTimeout(progressTimer);
    bar.classList.remove('is-running');
    bar.classList.add('is-done');
    bar.style.width = '100%';
    progressTimer = setTimeout(function () {
      if (!bar.classList.contains('is-done')) { return; }
      bar.classList.remove('is-done');
      bar.style.width = '0%';
    }, 400);
  }

  // the listener is on window so it runs after the handlers of the document:
  // a click that something else already prevented is not a navigation
  function navigationTarget(node, ev) {
    if (ev.defaultPrevented) { return null; }
    if (ev.type === 'click') {
      if (ev.button !== 0) { return null; }
      if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) {
        return null;
      }
      if (node.target && node.target !== '_self') { return null; }
      if (node.hasAttribute('download') || node.dataset.noroute) {
        return null;
      }
      var url = new URL(node.href, location.href);
      if (url.origin !== location.origin) { return null; }
      if (url.pathname.startsWith('/static/')) { return null; }
      if (url.pathname === location.pathname &&
          url.search === location.search) { return null; }
      return url;
    }

    if (node.dataset.remote) { return null; }
    if (node.target && node.target !== '_self') { return null; }
    var action = new URL(node.action || location.href, location.href);
    if (action.origin !== location.origin) { return null; }
    if (action.pathname.startsWith('/static/')) { return null; }
    return action;
  }

  window.addEventListener('click', function (ev) {
    var link = ev.target.closest && ev.target.closest('a[href]');
    if (link && navigationTarget(link, ev)) { progressStart(); }
  });

  window.addEventListener('submit', function (ev) {
    if (navigationTarget(ev.target, ev)) { progressStart(); }
  });

  // the document that arrives after a navigation finishes the bar of the one
  // that left. Without this the bar disappears at a partial width, because
  // the document that was growing it is gone
  function finishOnArrival(ev) {
    if (!consumeMark()) { return; }

    var bar = progressNode();
    // the bar is born at 80% and not grown to it: it is the same bar the
    // old document left behind, and starting the 8s transition here makes
    // it grow from zero a second time
    bar.classList.add('is-running');
    bar.style.transition = 'none';
    bar.style.width = '80%';
    void bar.offsetWidth;
    bar.style.transition = '';

    var done = function () { progressDone(); };
    if (ev && ev.viewTransition && ev.viewTransition.finished) {
      ev.viewTransition.finished.then(done, done);
    } else {
      done();
    }
  }

  // pagereveal is what the cross document view transition fires before the
  // new snapshot. load is the fallback for a navigation that had no
  // transition at all. Whichever comes first consumes the mark
  window.addEventListener('pagereveal', finishOnArrival);
  window.addEventListener('load', finishOnArrival);

  // the sockets of the page. A navigation of the shim swaps the body without
  // a load, so the socket of the page that is leaving has to be closed by
  // hand, and it must not reload the document that is already going away
  var watchers = [];

  function leave() {
    watchers.slice().forEach(function (stop) { stop(); });
  }

  // a socket that repairs itself. Every close retries with a backoff,
  // connected or not: a server that is down would reload the page into an
  // error. Once the socket has worked, a close means the events of the gap
  // are gone, so the connection that comes back reloads the page for the
  // current state of everything.
  function watchStream(url, onEvent) {
    var everConnected = false;
    var needsReload = false;
    var closing = false;
    var retry = 1000;
    var timer = null;
    var socket = null;

    function forget() {
      var index = watchers.indexOf(stop);
      if (index >= 0) {
        watchers.splice(index, 1);
      }
    }

    function connect() {
      var scheme = location.protocol === 'https:' ? 'wss://' : 'ws://';
      socket = new WebSocket(scheme + location.host + url);

      socket.onopen = function () {
        retry = 1000;
        if (!needsReload) { return; }
        forget();
        location.reload();
      };

      socket.onmessage = function (event) {
        everConnected = true;
        onEvent(JSON.parse(event.data));
      };

      socket.onclose = function () {
        if (closing) { return; }
        if (everConnected) { needsReload = true; }
        timer = setTimeout(connect, retry);
        retry = Math.min(retry * 2, 30000);
      };
    }

    function stop() {
      if (closing) { return; }
      closing = true;
      clearTimeout(timer);
      forget();
      socket.close();
    }

    // a page that is going away closes its socket on purpose, and reloading
    // it would be a loop
    window.addEventListener('pagehide', stop);
    watchers.push(stop);
    connect();
    return stop;
  }

  // the menu closes when the reader clicks anywhere else. The click on its
  // own summary is left to the browser, otherwise closing here would be
  // followed by the toggle of the summary opening it again
  document.addEventListener('click', function (ev) {
    var menus = document.querySelectorAll('details.usermenu[open]');
    Array.prototype.forEach.call(menus, function (menu) {
      if (menu.contains(ev.target)) { return; }
      menu.removeAttribute('open');
    });
  });

  window.TOXIC = {
    tr: tr,
    el: el,
    icon: icon,
    toast: toast,
    formatDuration: formatDuration,
    epochOf: epochOf,
    watchStream: watchStream,
    leave: leave,
    progressStart: progressStart,
    progressDone: progressDone
  };
})();
