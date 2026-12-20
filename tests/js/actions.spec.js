describe('actions.js', function () {
  'use strict';

  // two rerun buttons: the one of the build page, which follows the answer,
  // and the one of the waterfall, which stays where it is
  var HTML = [
    '<button class="rerun" data-rerun data-open="build"',
    '        data-url="/juca/tupi/waterfall/rerun"',
    '        data-branch="master" data-named-tree="8f3a2c1aabbccdd"',
    '        data-builder="b1">rerun</button>',
    '<button class="rerun" data-rerun',
    '        data-url="/juca/tupi/waterfall/rerun"',
    '        data-branch="master" data-named-tree="8f3a2c1aabbccdd"',
    '        data-builder="b1">rerun</button>',
    '<button class="cancel" data-cancel="build"',
    '        data-url="/juca/tupi/build/bd1/cancel">cancel</button>',
    '<button class="cancel" data-cancel="buildset"',
    '        data-url="/juca/tupi/buildset/bs1/cancel">cancel</button>',
    '<button class="hash" data-copy="8f3a2c1">8f3a2c1</button>',
    '<button class="term-btn is-on" data-follow-all',
    '        aria-pressed="true">Follow output</button>'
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

  // the rerun of the waterfall, which has no data-open
  function pageRerunButton() {
    return win.document.querySelectorAll('[data-rerun]')[1];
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

    it('takes a 200 with no body as a success', async function () {
      // an empty body makes json() reject, and the rerun was done: reading
      // that as a failure told the reader the buildset was not scheduled
      win = await setup([{ ok: true, status: 200,
                           json: function () {
                             return Promise.reject(new Error('no body'));
                           } }]);

      rerunButton().click();
      await toxicFlush();

      var toast = win.document.querySelector('.toast');
      expect(toast.dataset.status).toBe('success');
      expect(toast.textContent).toBe('Buildset re-scheduled');
    });

    it('opens the build the answer points at', async function () {
      // the server knows the uuid of the build it just created, so the page
      // follows the answer and does not wait for the event of the stream
      win = await setup([toxicJson({ rerun: 'build',
                                     url: '/juca/tupi/build/bu2' })]);

      var frame = win.__frame;
      rerunButton().click();

      await toxicWaitFor(function () {
        return frame.contentWindow.location.pathname === '/juca/tupi/build/bu2';
      });

      expect(frame.contentWindow.location.pathname)
        .toBe('/juca/tupi/build/bu2');
    });

    it('says nothing when it is leaving for the new build', async function () {
      // the toast would be a message of the page that is going away
      win = await setup([toxicJson({ rerun: 'build',
                                     url: '/juca/tupi/build/bu2' })]);

      rerunButton().click();
      await toxicFlush();

      expect(win.document.querySelector('.toast')).toBeNull();
    });

    it('stays on the page when the button is not of the build page',
       async function () {
         // the waterfall asks for a rerun in the same route and the answer
         // carries a url too, but a row is not a page to leave from
         win = await setup([toxicJson({ rerun: 'build',
                                        url: '/juca/tupi/build/bu2' })]);

         pageRerunButton().click();
         await toxicFlush();

         expect(win.location.pathname).not.toBe('/juca/tupi/build/bu2');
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

  describe('cancel', function () {
    function cancelButton(kind) {
      return win.document.querySelector('[data-cancel="' + kind + '"]');
    }

    it('posts to the url of the button and says the build was cancelled',
       async function () {
         win = await setup([toxicJson({ cancelled: 1 })]);

         cancelButton('build').click();
         await toxicFlush();

         expect(calls.length).toBe(1);
         expect(calls[0].url).toBe('/juca/tupi/build/bd1/cancel');
         expect(calls[0].options.method).toBe('POST');
         var toast = win.document.querySelector('.toast');
         expect(toast.textContent).toBe('Build cancelled');
         expect(toast.dataset.status).toBe('success');
       });

    it('says the buildset was cancelled', async function () {
      win = await setup([toxicJson({ cancelled: 2 })]);

      cancelButton('buildset').click();
      await toxicFlush();

      expect(calls[0].url).toBe('/juca/tupi/buildset/bs1/cancel');
      expect(win.document.querySelector('.toast').textContent)
        .toBe('Buildset cancelled');
    });

    it('says there was nothing to cancel', async function () {
      win = await setup([toxicJson({ cancelled: 0 })]);

      cancelButton('build').click();
      await toxicFlush();

      var toast = win.document.querySelector('.toast');
      expect(toast.textContent).toBe('Nothing to cancel');
      expect(toast.dataset.status).toBe('pending');
    });

    it('sends the user to the login page when the session is gone',
       async function () {
         win = await setup([{ ok: false, status: 401,
                              json: function () {
                                return Promise.resolve({});
                              } }]);

         var frame = win.__frame;
         cancelButton('build').click();

         await toxicWaitFor(function () {
           var current = frame.contentWindow;
           return Boolean(current) && current.location.pathname === '/login';
         });

         expect(frame.contentWindow.location.pathname).toBe('/login');
       });

    it('says it failed when the request fails', async function () {
      win = await setup([{ ok: false, status: 502,
                           json: function () { return Promise.resolve({}); } }]);

      cancelButton('build').click();
      await toxicFlush();

      var toast = win.document.querySelector('.toast');
      expect(toast.textContent).toBe('Error cancelling');
      expect(toast.dataset.status).toBe('fail');
    });

    it('releases the button at the end', async function () {
      win = await setup([toxicJson({ cancelled: 1 })]);

      cancelButton('build').click();
      expect(cancelButton('build').classList.contains('is-busy')).toBe(true);

      await toxicFlush();

      expect(cancelButton('build').classList.contains('is-busy')).toBe(false);
      expect(cancelButton('build').disabled).toBe(false);
    });
  });

  describe('follow', function () {

    function followButton() {
      return win.document.querySelector('[data-follow-all]');
    }

    it('turns the follow of the output off and on', async function () {
      win = await setup([toxicJson({})]);

      followButton().click();

      expect(followButton().getAttribute('aria-pressed')).toBe('false');
      expect(followButton().classList.contains('is-on')).toBe(false);

      followButton().click();

      expect(followButton().getAttribute('aria-pressed')).toBe('true');
      expect(followButton().classList.contains('is-on')).toBe(true);
    });

    it('tells the page when the state changed', async function () {
      var seen = [];
      win = await setup([toxicJson({})]);

      win.document.addEventListener('toxic-follow', function (ev) {
        seen.push(ev.detail.on);
      });

      followButton().click();
      followButton().click();

      expect(seen).toEqual([false, true]);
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
