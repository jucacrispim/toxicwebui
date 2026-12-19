/* Same-document navigation, for the browsers that do not parse the
 * `@view-transition` rule.
 *
 * This file is the last script of the page on purpose: a click that was
 * already handled (theme, copy, reveal, follow, rerun) arrives here with
 * defaultPrevented set, because listeners of the document run in the order
 * they were registered.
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

  // a document taken from the back/forward cache comes back with the dom of
  // the first visit, so every status on it is the one of that instant
  window.addEventListener('pageshow', function (ev) {
    if (ev.persisted) {
      if (window.TOXIC && window.TOXIC.progressDone) {
        window.TOXIC.progressDone();
      }
      location.reload();
    }
  });

  if (!document.startViewTransition || parsesCrossDocument()) {
    return;
  }

  var cache = new Map();
  var running = false;

  function load(url) {
    if (!cache.has(url)) {
      cache.set(url, fetch(url, { credentials: 'same-origin' }).then(
        function (res) {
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
    if (url.pathname === location.pathname &&
        url.search === location.search) { return null; }
    return url;
  }

  // a script that comes from the parser does not run when the node is put in
  // the document, and every page of this app paints itself on load. The
  // scripts marked as page scripts are run again here, in the order they
  // appear, which is the order they depend on each other
  function revive(root) {
    root.querySelectorAll('script[data-page]').forEach(function (old) {
      var script = document.createElement('script');

      Array.prototype.forEach.call(old.attributes, function (attribute) {
        script.setAttribute(attribute.name, attribute.value);
      });
      // inserted by hand a script is async by default, and stream.js needs
      // the functions that waterfall.js publishes
      script.async = false;
      script.textContent = old.textContent;
      old.replaceWith(script);
    });
  }

  function swap(html) {
    var next = new DOMParser().parseFromString(html, 'text/html');
    var body = document.adoptNode(next.body);

    document.title = next.title;
    // the socket of the page that is leaving would close on its own and
    // reload the document, undoing this navigation
    window.TOXIC.leave();
    document.body.replaceWith(body);
    revive(body);

    // the document changed without a navigation, so the screen reader would
    // keep reading the old page if the focus did not move
    var heading = body.querySelector('.main h1');
    if (heading) {
      heading.setAttribute('tabindex', '-1');
      heading.focus({ preventScroll: true });
    }
  }

  function progressDone() {
    if (window.TOXIC && window.TOXIC.progressDone) {
      window.TOXIC.progressDone();
    }
  }

  function go(url, push) {
    // the click was prevented by the listener of this file, so the bar of
    // ui.js did not start on its own
    if (window.TOXIC && window.TOXIC.progressStart) {
      window.TOXIC.progressStart();
    }

    return load(url).then(function (html) {
      // the cache is good for the hover that comes before the click and for
      // nothing else: kept, it serves the status a page had on the first visit
      cache.delete(url);

      if (push) {
        history.pushState({}, '', url);
      }

      if (running) {
        swap(html);
        progressDone();
        return null;
      }
      running = true;

      return document.startViewTransition(function () {
        swap(html);
      }).finished.catch(function () {}).then(function () {
        running = false;
        progressDone();
      });
    }).catch(function () {
      cache.delete(url);
      // any failure here means the shim is worse than the real navigation.
      // The bar keeps running: the browser is loading the page now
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
