describe('actions.js', function () {
  'use strict';

  var HTML = [
    '<button class="rerun" data-rerun data-url="/juca/tupi/waterfall/rerun"',
    '        data-branch="master" data-named-tree="8f3a2c1aabbccdd"',
    '        data-builder="b1">rerun</button>',
    '<button class="hash" data-copy="8f3a2c1">8f3a2c1</button>'
  ].join('\n');

  var win;
  var calls;

  function setup(fetchAnswers, hooks) {
    hooks = hooks || {};

    return toxicPage({
      html: HTML,
      scripts: ['ui', 'actions'],
      before: function (frameWindow) {
        calls = toxicFetch(frameWindow, fetchAnswers);
        if (hooks.clipboard) {
          toxicClipboard(frameWindow, hooks.clipboard.writeText);
        }
      }
    });
  }

  function rerunButton() {
    return win.document.querySelector('[data-rerun]');
  }

  afterEach(toxicCleanup);

  describe('rerun', function () {
    it('schedules a buildset with the data of the button', async function () {
      win = await setup([toxicJson({ rerun: 'buildset' })]);

      rerunButton().click();
      await toxicFlush();

      expect(calls.length).toBe(1);
      expect(calls[0].url).toBe('/juca/tupi/waterfall/rerun');
      expect(calls[0].options.method).toBe('POST');
      expect(String(calls[0].options.body))
        .toBe('branch=master&named_tree=8f3a2c1aabbccdd&builder=b1');
    });

    it('says the buildset was scheduled', async function () {
      win = await setup([toxicJson({ rerun: 'buildset' })]);

      rerunButton().click();
      await toxicFlush();

      var toast = win.document.querySelector('.toast');
      expect(toast.textContent).toBe('Buildset re-scheduled');
      expect(toast.dataset.status).toBe('success');
    });

    it('says the build was scheduled', async function () {
      win = await setup([toxicJson({ rerun: 'build' })]);

      rerunButton().click();
      await toxicFlush();

      expect(win.document.querySelector('.toast').textContent)
        .toBe('Build re-scheduled');
    });

    it('releases the button at the end', async function () {
      win = await setup([toxicJson({ rerun: 'build' })]);

      rerunButton().click();
      expect(rerunButton().classList.contains('is-busy')).toBe(true);

      await toxicFlush();

      expect(rerunButton().classList.contains('is-busy')).toBe(false);
      expect(rerunButton().disabled).toBe(false);
    });

    it('sends the user to the login page when the session is gone',
       async function () {
         win = await setup([{ ok: false, status: 401,
                              json: function () { return Promise.resolve({}); } }]);

         // the navigation replaces the document, so the handle to the frame
         // has to be taken before it happens: win belongs to the old one
         var frame = win.__frame;
         rerunButton().click();

         await toxicWaitFor(function () {
           var current = frame.contentWindow;
           return Boolean(current) && current.location.pathname === '/login';
         });

         expect(frame.contentWindow.location.pathname).toBe('/login');
       });

    it('says it failed when the request fails', async function () {
      win = await setup([{ ok: false, status: 500,
                           json: function () { return Promise.resolve({}); } }]);

      rerunButton().click();
      await toxicFlush();

      var toast = win.document.querySelector('.toast');
      expect(toast.textContent).toBe('Error re-scheduling buildset');
      expect(toast.dataset.status).toBe('fail');
    });
  });

  describe('copy', function () {
    it('copies the hash and says so for a moment', async function () {
      var copied = null;
      var timers = [];
      var box = {
        writeText: function (value) {
          copied = value;
          return Promise.resolve();
        }
      };

      win = await setup([toxicJson({})], { clipboard: box });
      win.setTimeout = function (fn) {
        if (typeof fn === 'function') { timers.push(fn); }
      };

      var button = win.document.querySelector('[data-copy]');
      button.click();
      await toxicFlush();

      expect(copied).toBe('8f3a2c1');
      expect(button.textContent).toBe('copied');
      expect(button.classList.contains('is-copied')).toBe(true);

      timers.forEach(function (fn) { fn(); });

      expect(button.textContent).toBe('8f3a2c1');
      expect(button.classList.contains('is-copied')).toBe(false);
    });
  });
});
