/* A page for one spec.
 *
 * The scripts under static/js are IIFEs that read the document when they
 * load, so a spec cannot reuse the runner page: it would get the nodes of
 * the previous spec and the listeners of every script loaded before. Each
 * spec gets a fresh iframe instead, with its own document, its own globals
 * and its own copy of the scripts (the query string defeats the cache).
 *
 * The server has to be started at the repository root, because the sources
 * live outside tests/:
 *
 *     cd ~/mysrc/toxicwebui && python3 -m http.server 8020
 *     http://127.0.0.1:8020/tests/js/SpecRunner.html
 */

(function () {
  'use strict';

  // absolute on purpose: a relative path here depends on the directory the
  // server was started from, and a wrong one is sixty silent 404s
  var STATIC = '/toxicwebui/ui/static';

  var I18N = {
    staticUrl: STATIC,
    spriteUrl: STATIC + '/sprite.svg?v=1',
    themeLight: 'Switch to light theme',
    themeDark: 'Switch to dark theme',
    copied: 'copied',
    rerunBuild: 'Rerun build',
    rerunBuildset: 'Rerun buildset',
    buildRerun: 'Build re-scheduled',
    buildsetRerun: 'Buildset re-scheduled',
    rerunError: 'Error re-scheduling buildset',
    cancelBuild: 'Cancel build',
    cancelBuildset: 'Cancel buildset',
    buildCancelled: 'Build cancelled',
    buildsetCancelled: 'Buildset cancelled',
    nothingToCancel: 'Nothing to cancel',
    cancelError: 'Error cancelling'
  };

  var STATUS = {
    success: ['success', 'check', 'passing', false],
    fail: ['fail', 'x', 'failing', false],
    running: ['running', 'dot', 'running', false],
    pending: ['pending', 'dot', 'pending', true],
    cancelled: ['exception', 'x', 'cancelled', false]
  };

  var frames = [];

  function loadScript(win, src) {
    return new Promise(function (resolve, reject) {
      var script = win.document.createElement('script');
      script.src = src + '?spec=' + Math.random();
      script.onload = function () { resolve(); };
      script.onerror = function () {
        // the usual cause is a server started one directory too deep: the
        // sources are not under tests/, so every relative path misses
        reject(new Error('could not load ' + src +
                         ' (start the server at the repository root)'));
      };
      win.document.body.appendChild(script);
    });
  }

  function loadAll(win, sources) {
    return sources.reduce(function (chain, source) {
      return chain.then(function () {
        var src = source.indexOf('/') === 0 ? source : STATIC + '/js/' + source + '.js';
        return loadScript(win, src);
      });
    }, Promise.resolve());
  }

  // where the runner itself lives, so the blank page is found no matter the
  // directory the server was started from
  var BASE = window.location.pathname.replace(/[^/]*$/, '');

  // the fixture is set and the stubs are in place before any script runs,
  // because the scripts capture the document at load time
  window.toxicPage = function (options) {
    options = options || {};

    var frame = document.createElement('iframe');
    frame.src = BASE + 'blank.html';
    frame.style.display = 'none';
    frames.push(frame);
    document.body.appendChild(frame);

    return new Promise(function (resolve) {
      frame.onload = function () { resolve(frame); };
    }).then(function (frame) {
      var win = frame.contentWindow;

      win.__frame = frame;
      win.TOXIC_I18N = Object.assign({}, I18N, options.i18n || {});
      win.TOXIC_STATUS = options.status || STATUS;
      win.matchMedia = function () { return { matches: false }; };
      win.localStorage.clear();
      win.sessionStorage.clear();
      win.document.body.innerHTML = options.html || '';

      if (options.before) { options.before(win); }

      return loadAll(win, options.scripts || []).then(function () {
        return win;
      });
    });
  };

  // a selector that only exists after an event, a fetch or a reload
  window.toxicWaitFor = function (check, timeout) {
    var deadline = Date.now() + (timeout || 2000);

    return new Promise(function (resolve, reject) {
      (function poll() {
        if (check()) { resolve(); return; }
        if (Date.now() > deadline) {
          reject(new Error('timed out waiting for the page'));
          return;
        }
        setTimeout(poll, 20);
      })();
    });
  };

  // lets the promise chain of a fetch settle
  window.toxicFlush = function () {
    return new Promise(function (resolve) { setTimeout(resolve, 0); });
  };

  window.toxicCleanup = function () {
    frames.forEach(function (frame) { frame.remove(); });
    frames = [];
  };

  // a websocket that does nothing on its own: the spec decides when a
  // message arrives and when the socket closes
  window.toxicSockets = function (win) {
    var sockets = [];

    function FakeSocket(url) {
      this.url = url;
      this.sent = [];
      this.readyState = 1;
      sockets.push(this);
    }

    FakeSocket.prototype.send = function (data) { this.sent.push(data); };
    FakeSocket.prototype.close = function () { this.readyState = 3; };

    win.WebSocket = FakeSocket;
    return sockets;
  };

  // a fetch that answers from a list, one entry per call
  window.toxicFetch = function (win, answers) {
    var calls = [];

    win.fetch = function (url, options) {
      calls.push({ url: url, options: options });
      var answer = answers.length > 1 ? answers.shift() : answers[0];
      return Promise.resolve(answer);
    };

    return calls;
  };

  window.toxicJson = function (body, status) {
    return { ok: (status || 200) < 400, status: status || 200,
             json: function () { return Promise.resolve(body); } };
  };

  // navigator.clipboard is a getter on the prototype, so it cannot be
  // assigned: the stub has to be an own property
  window.toxicClipboard = function (win, writeText) {
    Object.defineProperty(win.navigator, 'clipboard', {
      value: { writeText: writeText },
      configurable: true
    });
  };
})();
