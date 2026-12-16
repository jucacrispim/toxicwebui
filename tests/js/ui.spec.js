describe('ui.js', function () {
  'use strict';

  var win;

  beforeEach(async function () {
    win = await toxicPage({ scripts: ['ui'] });
  });

  afterEach(toxicCleanup);

  describe('formatDuration', function () {
    it('writes seconds', function () {
      expect(win.TOXIC.formatDuration(20)).toBe('20s');
    });

    it('rounds a float down', function () {
      expect(win.TOXIC.formatDuration(90.7)).toBe('1m 30s');
    });

    it('reads the timedelta string of a buildset', function () {
      // the repository list sends seconds, a buildset sends H:MM:SS
      expect(win.TOXIC.formatDuration('0:04:56')).toBe('4m 56s');
    });

    it('reads hours', function () {
      expect(win.TOXIC.formatDuration('1:30:00')).toBe('1h 30m');
    });

    it('reads days', function () {
      expect(win.TOXIC.formatDuration('1 day, 0:00:00')).toBe('24h 0m');
    });

    it('is empty without a value', function () {
      expect(win.TOXIC.formatDuration('')).toBe('');
      expect(win.TOXIC.formatDuration(null)).toBe('');
    });

    it('keeps a string it cannot read', function () {
      expect(win.TOXIC.formatDuration('soon')).toBe('soon');
    });
  });

  describe('epochOf', function () {
    it('reads the date format of the master', function () {
      var expected = Date.UTC(2026, 11, 7, 3, 0, 0) / 1000;

      expect(win.TOXIC.epochOf('0 12 07 03:00:00 2026 +0000')).toBe(expected);
    });

    it('applies the offset', function () {
      var utc = win.TOXIC.epochOf('0 12 07 03:00:00 2026 +0000');
      var west = win.TOXIC.epochOf('0 12 07 03:00:00 2026 -0300');

      expect(west - utc).toBe(3 * 3600);
    });

    it('is empty for something else', function () {
      expect(win.TOXIC.epochOf('2026-12-07T03:00:00Z')).toBe('');
      expect(win.TOXIC.epochOf(null)).toBe('');
    });
  });

  describe('tr', function () {
    it('uses the catalogue of the page', function () {
      expect(win.TOXIC.tr('rerunBuild')).toBe('Rerun build');
    });

    it('falls back to the literal', function () {
      expect(win.TOXIC.tr('nope', 'literal')).toBe('literal');
    });
  });

  describe('icon', function () {
    it('points at the versioned sprite', function () {
      var svg = win.TOXIC.icon('cog');
      var use = svg.querySelector('use');

      expect(use.getAttribute('href')).toBe(
        win.TOXIC_I18N.spriteUrl + '#cog');
      expect(svg.getAttribute('aria-hidden')).toBe('true');
    });
  });

  describe('toast', function () {
    it('shows the message with the status', function () {
      win.TOXIC.toast('done', 'success');

      var node = win.document.querySelector('.toast');
      expect(node.textContent).toBe('done');
      expect(node.dataset.status).toBe('success');
      expect(node.getAttribute('role')).toBe('status');
    });

    it('goes away by itself', function () {
      var timers = [];
      var realSetTimeout = win.setTimeout;
      win.setTimeout = function (fn) { timers.push(fn); };

      win.TOXIC.toast('done', 'success');
      expect(win.document.querySelector('.toast')).not.toBeNull();

      timers.forEach(function (fn) { fn(); });
      win.setTimeout = realSetTimeout;

      expect(win.document.querySelector('.toast')).toBeNull();
    });
  });

  describe('the user menu', function () {
    var HTML = [
      '<details class="usermenu" open>',
      '  <summary>root</summary>',
      '  <div class="usermenu-panel"><a class="menu-item" href="#">Logout</a></div>',
      '</details>',
      '<details class="other" open><summary>other</summary></details>',
      '<p class="outside">elsewhere</p>'
    ].join('\n');

    var page;

    beforeEach(async function () {
      page = await toxicPage({ html: HTML, scripts: ['ui'] });
    });

    function click(selector) {
      page.document.querySelector(selector).dispatchEvent(
        new page.Event('click', { bubbles: true }));
    }

    function isOpen(selector) {
      return page.document.querySelector(selector).hasAttribute('open');
    }

    it('closes on a click outside of it', function () {
      click('.outside');

      expect(isOpen('details.usermenu')).toBe(false);
    });

    it('stays open on a click inside it', function () {
      click('.menu-item');

      expect(isOpen('details.usermenu')).toBe(true);
    });

    it('stays open on a click on its own summary', function () {
      // the browser toggles the summary, and closing here would be undone
      click('details.usermenu summary');

      expect(isOpen('details.usermenu')).toBe(true);
    });

    it('leaves a details that is not a menu alone', function () {
      click('.outside');

      expect(isOpen('details.other')).toBe(true);
    });
  });

  describe('watchStream', function () {
    var sockets;

    beforeEach(async function () {
      win = await toxicPage({
        html: '<div class="marker"></div>',
        scripts: ['ui'],
        before: function (frameWindow) {
          sockets = toxicSockets(frameWindow);
        }
      });
    });

    it('delivers the event of the socket', function () {
      var seen = [];
      win.TOXIC.watchStream('/stream', function (data) { seen.push(data); });

      sockets[0].onmessage({ data: JSON.stringify({ event_type: 'ready' }) });

      expect(seen).toEqual([{ event_type: 'ready' }]);
    });

    it('closes the socket on leave', function () {
      win.TOXIC.watchStream('/stream', function () {});
      win.TOXIC.leave();

      expect(sockets[0].readyState).toBe(3);
    });

    it('closes every socket of the page', function () {
      win.TOXIC.watchStream('/a', function () {});
      win.TOXIC.watchStream('/b', function () {});

      win.TOXIC.leave();

      expect(sockets.map(function (s) { return s.readyState; }))
        .toEqual([3, 3]);
    });

    it('does not reload the page when the close came from leave',
       async function () {
         win.TOXIC.watchStream('/stream', function () {});
         sockets[0].onmessage({ data: JSON.stringify({ event_type: 'ready' }) });

         win.TOXIC.leave();
         sockets[0].onclose();
         await toxicFlush();

         // a reload would take the document the fixture was written into
         expect(win.document.querySelector('.marker')).not.toBeNull();
       });

    it('closes the socket when the page is going away', function () {
      win.TOXIC.watchStream('/stream', function () {});

      win.dispatchEvent(new win.Event('pagehide'));

      expect(sockets[0].readyState).toBe(3);
    });
  });
});
