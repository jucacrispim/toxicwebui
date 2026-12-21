describe('stream.js', function () {
  'use strict';

  var HTML = [
    '<main class="main waterfall-main" data-stream-url="/juca/tupi/stream">',
    '<table class="waterfall" data-rerun-url="/juca/tupi/waterfall/rerun">',
    '  <thead>',
    '    <tr><th class="wf-commit">Buildset</th>',
    '        <th data-builder="b1">build</th></tr>',
    '  </thead>',
    '  <tbody></tbody>',
    '</table>',
    '</main>'
  ].join('\n');

  var win;
  var sockets;

  function buildset(overrides) {
    return Object.assign({
      id: 'bs1',
      title: 'Fix the symlink escape',
      branch: 'master',
      commit: '8f3a2c1aabbccdd',
      total_time: '0:04:56',
      started: '',
      builds: [{ builder: { id: 'b1', name: 'build' }, status: 'success',
                 total_time: '0:01:20' }]
    }, overrides || {});
  }

  function send(payload) {
    sockets[0].onmessage({ data: JSON.stringify(payload) });
  }

  function added(overrides) {
    return Object.assign(buildset(overrides), { event_type: 'buildset_added' });
  }

  function rows() {
    return win.document.querySelectorAll('tr[data-buildset]');
  }

  beforeEach(async function () {
    sockets = [];
    win = await toxicPage({
      html: HTML,
      scripts: ['ui', 'waterfall', 'stream'],
      before: function (frameWindow) {
        sockets = toxicSockets(frameWindow);
      }
    });
  });

  afterEach(toxicCleanup);

  it('opens one socket on the stream of the page', function () {
    expect(sockets.length).toBe(1);
    expect(sockets[0].url).toBe('ws://' + win.location.host +
                                '/juca/tupi/stream');
  });

  it('keeps the table still on the ready frame', function () {
    send({ event_type: 'ready' });

    expect(rows().length).toBe(0);
  });

  it('adds a row on buildset_added', function () {
    send(added());

    expect(rows().length).toBe(1);
    expect(rows()[0].dataset.buildset).toBe('bs1');
  });

  it('patches a cell on a build event', function () {
    send(added());

    send({
      event_type: 'build_started',
      builder: { id: 'b1', name: 'build' },
      status: 'running',
      total_time: '',
      buildset: { id: 'bs1' }
    });

    var square = win.document.querySelector('td[data-builder="b1"] .square');
    expect(square.dataset.status).toBe('running');
  });

  it('ignores the build_cancelled of a build that was running', function () {
    // the master sends build_cancelled with the status the build still had,
    // and the build_finished is what says cancelled. This event can arrive
    // after it, and painting it undid the cancelled on every other build of
    // a cancelled buildset
    send(added({ builds: [{ builder: { id: 'b1', name: 'build' },
                            status: 'running', total_time: '',
                            number: 163, uuid: 'bu1', steps: [] }] }));

    send({ event_type: 'build_finished',
           builder: { id: 'b1', name: 'build' }, status: 'cancelled',
           uuid: 'bu1', total_time: '0:00:03',
           buildset: { id: 'bs1' } });
    send({ event_type: 'build_cancelled',
           builder: { id: 'b1', name: 'build' }, status: 'running',
           uuid: 'bu1', total_time: '', started: '',
           buildset: { id: 'bs1' } });

    expect(win.document.querySelector('td[data-builder="b1"] .wf-build-status')
           .textContent).toBe('cancelled');
  });

  it('paints the build_cancelled of a pending build', function () {
    // a pending build is cancelled in the master before the event leaves,
    // so here the status of the body is already cancelled
    send(added({ builds: [{ builder: { id: 'b1', name: 'build' },
                            status: 'pending', total_time: '',
                            number: 163, uuid: 'bu1', steps: [] }] }));

    send({ event_type: 'build_cancelled',
           builder: { id: 'b1', name: 'build' }, status: 'cancelled',
           uuid: 'bu1', total_time: '',
           buildset: { id: 'bs1' } });

    expect(win.document.querySelector('td[data-builder="b1"] .wf-build-status')
           .textContent).toBe('cancelled');
  });

  it('patches the duration on buildset_finished', function () {
    send(added({ total_time: '' }));

    send({ event_type: 'buildset_finished', id: 'bs1',
           total_time: '0:05:10' });

    expect(win.document.querySelector('.wf-time').textContent)
      .toBe('5m 10s');
  });

  it('patches a step block on a step event', function () {
    send(added({ builds: [{ builder: { id: 'b1', name: 'build' },
                            status: 'running', total_time: '',
                            number: 163, uuid: 'bu1',
                            steps: [{ name: 'Linter checks',
                                      status: 'running', uuid: 'st1' }] }] }));

    send({ event_type: 'step_finished', uuid: 'st1', status: 'fail',
           build: { buildset: { id: 'bs1' } } });

    var node = win.document.querySelector('[data-step="st1"]');
    expect(node.dataset.status).toBe('fail');
    expect(node.querySelector('.wf-step-status').textContent).toBe('failing');
  });

  it('leaves a step block alone on a chunk of output', function () {
    // step_output_info starts with step_ and is a chunk of the terminal of a
    // build page. Read as a status it painted the block as unknown, which is
    // what the waterfall tab showed while another browser watched the build
    send(added({ builds: [{ builder: { id: 'b1', name: 'build' },
                            status: 'running', total_time: '',
                            number: 163, uuid: 'bu1',
                            steps: [{ name: 'Linter checks',
                                      status: 'running', uuid: 'st1' }] }] }));

    send({ event_type: 'step_output_info', uuid: 'st1',
           output: 'a line of the terminal' });

    var node = win.document.querySelector('[data-step="st1"]');
    expect(node.dataset.status).toBe('running');
    expect(node.querySelector('.wf-step-status').textContent).toBe('running');
  });

  it('draws the block of a step that just started', function () {
    // a buildset with a running build and no steps is what the page has
    // before the first step of that build begins
    send(added({ builds: [{ builder: { id: 'b1', name: 'build' },
                            status: 'running', total_time: '',
                            number: 163, uuid: 'bu1', steps: [] }] }));

    send({
      event_type: 'step_started',
      uuid: 'st1',
      status: 'running',
      name: 'Linter checks',
      build: {
        builder: { id: 'b1', name: 'build' }, status: 'running',
        total_time: '', number: 163, uuid: 'bu1',
        buildset: { id: 'bs1' },
        steps: [{ name: 'Linter checks', status: 'running', uuid: 'st1' }]
      }
    });

    var node = win.document.querySelector('[data-step="st1"]');
    expect(node).not.toBeNull();
    expect(node.dataset.status).toBe('running');
    expect(node.querySelector('.wf-step-name').textContent)
      .toBe('Linter checks');
  });

  it('keeps a step event with no build from breaking the stream', function () {
    send(added());

    expect(function () {
      send({ event_type: 'step_started', uuid: 'gone', status: 'running' });
    }).not.toThrow();

    expect(win.document.querySelector('[data-step="gone"]')).toBeNull();
  });

  it('retries while it never connected', async function () {
    sockets[0].onclose();

    // the backoff is a timer on the page, so the retry is one tick away
    await toxicWaitFor(function () { return sockets.length === 2; });

    expect(sockets.length).toBe(2);
    expect(win.document.querySelector('tr[data-buildset]')).toBeNull();
  });

  it('reconnects without a reload, and reloads when the new socket opens',
     async function () {
       send({ event_type: 'ready' });
       sockets[0].onclose();

       // a close after a working connection keeps the page and opens a new
       // socket instead of reloading into an error while the server is down
       await toxicWaitFor(function () { return sockets.length === 2; });
       expect(win.document.querySelector('.waterfall')).not.toBeNull();

       sockets[1].onopen();

       // a reload drops the document the fixture was written into
       await toxicWaitFor(function () {
         return win.document.querySelector('.waterfall') === null;
       });

       expect(win.document.querySelector('.waterfall')).toBeNull();
     });

  it('does nothing while the page is going away', async function () {
    send({ event_type: 'ready' });
    win.dispatchEvent(new win.Event('pagehide'));
    sockets[0].onclose();

    await toxicFlush();

    expect(sockets.length).toBe(1);
    expect(win.document.querySelector('.waterfall')).not.toBeNull();
  });

  // the empty page has no table, so waterfall.js returns before publishing
  // anything: the url in the main element is the only thing left to read
  describe('a page with no buildset', function () {
    var EMPTY = [
      '<main class="main waterfall-main" data-stream-url="/juca/tupi/stream">',
      '  <p class="no-builds">No buildsets yet.</p>',
      '</main>'
    ].join('\n');

    beforeEach(async function () {
      sockets = [];
      win = await toxicPage({
        html: EMPTY,
        scripts: ['ui', 'stream'],
        before: function (frameWindow) {
          sockets = toxicSockets(frameWindow);
        }
      });
    });

    it('opens the socket even without a table', function () {
      expect(sockets.length).toBe(1);
      expect(sockets[0].url).toBe('ws://' + win.location.host +
                                  '/juca/tupi/stream');
    });

    it('reloads on the first event, because only the server draws the table',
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
