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

  // the sockets of the page. A navigation of the shim swaps the body without
  // a load, so the socket of the page that is leaving has to be closed by
  // hand, and it must not reload the document that is already going away
  var watchers = [];

  function leave() {
    watchers.slice().forEach(function (stop) { stop(); });
  }

  // a socket that repairs itself. The first connection may be racing the
  // server start, so it retries with a backoff. Once it has worked, a close
  // means the events of the gap are gone, and the loader of the page decides
  // what to do with that.
  function watchStream(url, onEvent) {
    var everConnected = false;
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

      socket.onmessage = function (event) {
        everConnected = true;
        onEvent(JSON.parse(event.data));
      };

      socket.onclose = function () {
        if (closing) { return; }
        if (everConnected) { forget(); location.reload(); return; }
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
    leave: leave
  };
})();
