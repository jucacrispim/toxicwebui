describe('repo.js', function () {
  'use strict';

  var HTML = [
    '<main class="main repo-main" data-stream-url="/juca/tupi/stream"',
    '      data-build-url="/juca/tupi/build/"',
    '      data-rerun-url="/juca/tupi/waterfall/rerun"',
    '      data-cancel-url="/juca/tupi/buildset/"',
    '      data-waterfall-url="/juca/tupi/waterfall">',
    '  <div class="page-tools"><span data-repo-status>',
    '    <span class="pill" data-status="success">passing</span>',
    '  </span></div>',
    '  <ol class="buildset-list"></ol>',
    '</main>'
  ].join('\n');

  var EMPTY = [
    '<main class="main repo-main" data-stream-url="/juca/tupi/stream"',
    '      data-build-url="/juca/tupi/build/"',
    '      data-rerun-url="/juca/tupi/waterfall/rerun"',
    '      data-waterfall-url="/juca/tupi/waterfall">',
    '  <p class="no-builds">No buildset was found.</p>',
    '</main>'
  ].join('\n');

  var win;
  var sockets;

  function build(overrides) {
    return Object.assign({
      builder: { id: 'b1', name: 'functional' },
      status: 'fail',
      number: 128,
      uuid: 'bu1',
      total_time: '0:00:48'
    }, overrides || {});
  }

  function buildset(overrides) {
    return Object.assign({
      id: 'bs1',
      title: 'Deny openat2 on the shared tmp',
      branch: 'main',
      commit: '4d1e9b7aabbcc',
      status: 'fail',
      total_time: '0:00:48',
      started: '',
      builds: [build()]
    }, overrides || {});
  }

  function added(overrides) {
    return Object.assign(buildset(overrides),
                         { event_type: 'buildset_added' });
  }

  function rows() {
    return win.document.querySelectorAll('.buildset-row');
  }

  function row() {
    return rows()[0];
  }

  // the status of the repository, in the head of the page
  function head() {
    return win.document.querySelector('[data-repo-status]');
  }

  function headPill() {
    return head().querySelector('.pill');
  }

  function send(payload) {
    sockets[0].onmessage({ data: JSON.stringify(payload) });
  }

  beforeEach(async function () {
    sockets = [];
    win = await toxicPage({
      html: HTML,
      scripts: ['ui', 'repo'],
      before: function (frameWindow) {
        sockets = toxicSockets(frameWindow);
      }
    });
  });

  afterEach(toxicCleanup);

  it('opens one socket on the stream of the repository', function () {
    expect(sockets.length).toBe(1);
    expect(sockets[0].url).toBe('ws://' + win.location.host +
                                '/juca/tupi/stream');
  });

  it('keeps the list still on the ready frame', function () {
    send({ event_type: 'ready' });

    expect(rows().length).toBe(0);
  });

  describe('a buildset that arrives', function () {
    beforeEach(function () {
      send(added());
    });

    it('gets a row of its own', function () {
      expect(rows().length).toBe(1);
      expect(row().dataset.buildset).toBe('bs1');
      expect(row().dataset.status).toBe('fail');
    });

    it('carries the title, the branch and the status', function () {
      expect(row().querySelector('.buildset-title a').textContent)
        .toBe('Deny openat2 on the shared tmp');
      expect(row().querySelector('.branch').textContent).toContain('main');
      // the pill carries an icon and a space before the label, and the one
      // the script paints is the same shape as the one of the template
      expect(row().querySelector('.pill').textContent.trim()).toBe('failing');
    });

    it('links the title to the row of the buildset in the waterfall',
       function () {
         expect(row().querySelector('.buildset-title a').getAttribute('href'))
           .toBe('/juca/tupi/waterfall#bs1');
       });

    it('keeps the whole commit in the button', function () {
      var hash = row().querySelector('.hash');

      expect(hash.textContent).toBe('4d1e9b7a');
      expect(hash.dataset.copy).toBe('4d1e9b7aabbcc');
    });

    it('writes the duration of a finished buildset', function () {
      expect(row().querySelector('.bs-time').textContent).toBe('48s');
      expect(row().querySelector('.buildset-duration').dataset.since)
        .toBeUndefined();
    });

    it('draws a chip per build', function () {
      var chips = row().querySelectorAll('.build-chip');

      expect(chips.length).toBe(1);
      expect(chips[0].getAttribute('href')).toBe('/juca/tupi/build/bu1');
      expect(chips[0].dataset.build).toBe('bu1');
      expect(chips[0].dataset.status).toBe('fail');
      expect(chips[0].querySelector('.build-chip-title').textContent)
        .toBe('functional');
      expect(chips[0].querySelector('.build-chip-status').textContent)
        .toBe('failing');
      // the name is already the text of the chip, so the tooltip carries the
      // number of the build
      expect(chips[0].title).toBe('Build #128 \u00b7 fail \u00b7 48s');
    });

    it('has a rerun button for the buildset', function () {
      var button = row().querySelector('[data-rerun]');

      expect(button.dataset.url).toBe('/juca/tupi/waterfall/rerun');
      expect(button.dataset.branch).toBe('main');
      expect(button.dataset.namedTree).toBe('4d1e9b7aabbcc');
      // the rerun of a buildset has no builder, and the template does not
      // write the attribute either
      expect(button.dataset.builder).toBeUndefined();
    });

    it('is not drawn twice', function () {
      send(added());

      expect(rows().length).toBe(1);
    });
  });

  describe('a build without the name of its builder', function () {
    // a buildset of its own: a second buildset with the same id is dropped,
    // and the row of the first one keeps the chip it already has
    it('calls the chip by the number of the build', function () {
      send(added({ id: 'bs2', builds: [build({ builder: { id: 'b1' } })] }));

      expect(row().querySelector('.build-chip-title').textContent)
        .toBe('Build #128');
    });
  });

  describe('cancel', function () {
    it('puts a cancel in the row of a running buildset', function () {
      send(added({ status: 'running', total_time: '',
                   builds: [build({ status: 'running', total_time: '' })] }));

      var button = row().querySelector('.buildset-meta .cancel');

      expect(button).not.toBeNull();
      expect(button.dataset.cancel).toBe('buildset');
      expect(button.dataset.url).toBe('/juca/tupi/buildset/bs1/cancel');
    });

    it('puts a cancel next to the chip of a running build', function () {
      send(added({ status: 'running', total_time: '',
                   builds: [build({ status: 'pending', total_time: '' })] }));

      var button = row().querySelector('.buildset-builds .cancel');

      expect(button).not.toBeNull();
      expect(button.dataset.cancel).toBe('build');
      expect(button.dataset.url).toBe('/juca/tupi/build/bu1/cancel');
    });

    it('leaves a finished buildset without a cancel', function () {
      send(added());

      expect(row().querySelector('.cancel')).toBeNull();
    });

    it('takes the cancel away when the build ends', function () {
      send(added({ status: 'running', total_time: '',
                   builds: [build({ status: 'running', total_time: '' })] }));

      send({ event_type: 'build_finished', uuid: 'bu1', status: 'success',
             total_time: '0:00:48',
             buildset: { id: 'bs1', builds: [
               build({ status: 'success' })] } });

      expect(row().querySelector('.cancel')).toBeNull();
    });
  });

  describe('a build that is cancelled', function () {
    it('keeps the cancelled when the late build_cancelled arrives', function () {
      // the build_cancelled of a running build carries the status it still
      // had, and the build_finished is what says cancelled. Painting the
      // late event undid the cancelled of the other chips
      send(added({ status: 'running', total_time: '',
                   builds: [build({ status: 'running', total_time: '' })]
      }));

      send({ event_type: 'build_finished', uuid: 'bu1', status: 'cancelled',
             total_time: '0:00:03',
             buildset: { id: 'bs1', builds: [build({ status: 'cancelled' })] }});
      send({ event_type: 'build_cancelled', uuid: 'bu1', status: 'running',
             total_time: '',
             buildset: { id: 'bs1', builds: [] } });

      expect(row().querySelector('.build-chip-status').textContent)
        .toBe('cancelled');
    });

    it('paints the build_cancelled of a pending build', function () {
      send(added({ builds: [build({ status: 'pending', total_time: '' })]
      }));

      send({ event_type: 'build_cancelled', uuid: 'bu1', status: 'cancelled',
             total_time: '',
             buildset: { id: 'bs1', builds: [] } });

      expect(row().querySelector('.build-chip-status').textContent)
        .toBe('cancelled');
    });
  });

  describe('a buildset that changes', function () {
    beforeEach(function () {
      send(added());
    });

    it('repaints the pill and the duration when it finishes', function () {
      send({ event_type: 'buildset_finished', id: 'bs1', status: 'success',
             total_time: '0:01:10', builds: [] });

      expect(row().dataset.status).toBe('success');
      expect(row().querySelector('.pill').textContent.trim()).toBe('passing');
      expect(row().querySelector('.bs-time').textContent).toBe('1m 10s');
    });

    it('repaints the chip of a build that changed', function () {
      send({ event_type: 'build_finished', uuid: 'bu1', status: 'success',
             buildset: { id: 'bs1' } });

      var chip = row().querySelector('.build-chip');
      expect(chip.dataset.status).toBe('success');
      expect(chip.querySelector('.build-chip-status').textContent)
        .toBe('passing');
    });

    it('leaves the row alone on an event it does not know', function () {
      // step_output_info starts with step_ and belongs to the page of a
      // build, and anything else is news for another page
      send({ event_type: 'step_output_info', uuid: 'st1', output: 'a line' });
      send({ event_type: 'repo_status_changed', repository: { id: 'r1' } });

      expect(row().querySelector('.pill').textContent.trim()).toBe('failing');
    });

    it('leaves a build of another buildset alone', function () {
      send({ event_type: 'build_finished', uuid: 'bu1', status: 'success',
             buildset: { id: 'other' } });

      expect(row().querySelector('.build-chip').dataset.status).toBe('fail');
    });
  });

  describe('the status of the repository', function () {
    beforeEach(function () {
      send(added());
    });

    it('turns running when the buildset starts', function () {
      send({ event_type: 'buildset_started', id: 'bs1', status: 'pending',
             total_time: '', builds: [] });

      expect(headPill().dataset.status).toBe('running');
      expect(headPill().textContent.trim()).toBe('running');
    });

    it('takes the status of the buildset when it finishes', function () {
      send({ event_type: 'buildset_finished', id: 'bs1', status: 'success',
             total_time: '0:01:10', builds: [] });

      expect(headPill().dataset.status).toBe('success');
      expect(headPill().textContent.trim()).toBe('passing');
    });

    it('is left alone by a buildset that is not the newest', function () {
      // the status of the repository is the status of the buildset on top,
      // so an event of an older one changes its own row and nothing else
      send({ event_type: 'buildset_finished', id: 'bs1', status: 'success',
             total_time: '0:01:10', builds: [] });
      send(added({ id: 'bs2', status: 'pending', total_time: '' }));

      send({ event_type: 'buildset_finished', id: 'bs1', status: 'fail',
             total_time: '0:00:10', builds: [] });

      expect(headPill().dataset.status).toBe('success');
      expect(headPill().textContent.trim()).toBe('passing');
    });
  });

  describe('a page with no buildset', function () {
    beforeEach(async function () {
      sockets = [];
      win = await toxicPage({
        html: EMPTY,
        scripts: ['ui', 'repo'],
        before: function (frameWindow) {
          sockets = toxicSockets(frameWindow);
        }
      });
    });

    it('opens the socket even without a list', function () {
      expect(sockets.length).toBe(1);
    });

    it('reloads on the first event, because only the server draws a row',
       async function () {
         send({ event_type: 'buildset_added', id: 'bs1' });

         // a reload drops the document the fixture was written into
         await toxicWaitFor(function () {
           return win.document.querySelector('.no-builds') === null;
         });

         expect(win.document.querySelector('.no-builds')).toBeNull();
       });

    it('does nothing on the ready frame', async function () {
      send({ event_type: 'ready' });

      await toxicFlush();

      expect(win.document.querySelector('.no-builds')).not.toBeNull();
    });
  });
});
