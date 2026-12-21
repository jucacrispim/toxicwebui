describe('repos-stream.js', function () {
  'use strict';

  var GRID = [
    '<div class="repo-grid" data-stream-url="/stream"',
    '     data-started-label="buildset started"',
    '     data-finished-label="buildset finished"',
    '     data-just-now="just now">',
    '  <article class="repo-card" data-status="success" data-repo-id="r1"',
    '           data-list-row data-name="tupi">',
    '    <div>',
    '      <h2 class="repo-card-title"><a href="/juca/tupi/waterfall">tupi</a></h2>',
    '      <p class="repo-card-commit">',
    '        <button class="hash" data-copy="8f3a2c1aabbccdd">8f3a2c1</button>',
    '        <span class="commit-title">Fix the symlink escape</span>',
    '      </p>',
    '    </div>',
    '    <div class="repo-card-status">',
    '      <span class="pill" data-status="success">check passing</span>',
    '    </div>',
    '    <div class="repo-card-foot">',
    '      <span>buildset finished 2 hours ago</span>',
    '      <span><a href="#">Settings</a></span>',
    '    </div>',
    '  </article>',
    '</div>'
  ].join('\n');

  // the same card for a repository that never built anything
  var EMPTY = GRID
    .replace(/      <p class="repo-card-commit">[\s\S]*?<\/p>\n/, '')
    .replace('    <div class="repo-card-status">',
             '    <p class="no-builds">No buildset was found.</p>\n' +
             '    <div class="repo-card-status">');

  var win;
  var sockets;

  function started(overrides) {
    return Object.assign({
      event_type: 'buildset_started',
      id: 'bs2',
      commit: 'aa11bb22cc33dd44ee55',
      title: 'Add the stream to the list',
      branch: 'master',
      status: 'pending',
      total_time: '',
      started: '0 12 07 03:00:00 2026 +0000',
      repository: { id: 'r1' }
    }, overrides || {});
  }

  function finished(overrides) {
    return started(Object.assign({ event_type: 'buildset_finished',
                                   status: 'fail',
                                   total_time: '0:01:00' },
                                 overrides || {}));
  }

  function send(payload) {
    sockets[0].onmessage({ data: JSON.stringify(payload) });
  }

  function card() {
    return win.document.querySelector('[data-repo-id="r1"]');
  }

  function pill() {
    return card().querySelector('.repo-card-status .pill');
  }

  async function page(html) {
    return toxicPage({
      html: html || GRID,
      scripts: ['ui', 'repos-stream'],
      i18n: { copyHash: 'Copy commit hash' },
      before: function (frameWindow) {
        sockets = toxicSockets(frameWindow);
      }
    });
  }

  beforeEach(async function () {
    win = await page();
  });

  afterEach(toxicCleanup);

  it('opens one socket on the stream of the account', function () {
    expect(sockets.length).toBe(1);
    expect(sockets[0].url).toBe('ws://' + win.location.host + '/stream');
  });

  it('keeps the card still on the ready frame', function () {
    send({ event_type: 'ready' });

    expect(card().dataset.status).toBe('success');
    expect(pill().textContent).toContain('passing');
  });

  it('paints the card as running on buildset_started', function () {
    send(started());

    expect(card().dataset.status).toBe('running');
    expect(pill().dataset.status).toBe('running');
    expect(pill().textContent).toContain('running');
  });

  it('takes the status of the buildset on buildset_finished', function () {
    send(finished());

    expect(card().dataset.status).toBe('fail');
    expect(pill().dataset.status).toBe('fail');
    expect(pill().textContent).toContain('failing');
  });

  it('writes the new commit and title on buildset_started', function () {
    send(started());

    var hash = card().querySelector('.hash');
    // the card shows seven characters, not the eight of the waterfall
    expect(hash.textContent).toBe('aa11bb2');
    // the button copies the whole hash, like the one the server rendered
    expect(hash.dataset.copy).toBe('aa11bb22cc33dd44ee55');
    expect(card().querySelector('.commit-title').textContent)
      .toBe('Add the stream to the list');
  });

  it('says the buildset started', function () {
    send(started());

    expect(card().querySelector('.repo-card-foot span').textContent)
      .toBe('buildset started just now');
  });

  it('says the buildset finished', function () {
    send(finished());

    expect(card().querySelector('.repo-card-foot span').textContent)
      .toBe('buildset finished just now');
  });

  it('gives the commit line to a repository that had none', async function () {
    win = await page(EMPTY);

    // the card of a repository with no buildset is a note, not a commit
    send(finished({ repository: { id: 'r1' } }));

    var line = card().querySelector('.repo-card-commit');
    expect(line).not.toBeNull();
    expect(line.querySelector('.hash').textContent).toBe('aa11bb2');
    expect(line.querySelector('.commit-title').textContent)
      .toBe('Add the stream to the list');
    expect(card().querySelector('.no-builds')).toBeNull();
  });

  it('leaves the card of another repository alone', function () {
    send(started({ repository: { id: 'nope' } }));

    expect(card().dataset.status).toBe('success');
    expect(card().querySelector('.hash').textContent).toBe('8f3a2c1');
  });

  it('leaves a body without a repository alone', function () {
    send(started({ repository: null }));

    expect(card().dataset.status).toBe('success');
  });

  it('leaves the card alone on an event that is not a buildset', function () {
    // anything that was not buildset_started used to be read as a finished
    // buildset, which painted the card with a status the body did not have
    send({ event_type: 'step_output_info', repository: { id: 'r1' },
           output: 'a line of the terminal' });
    send(finished({ event_type: 'build_started', status: 'running' }));

    expect(card().dataset.status).toBe('success');
    expect(card().querySelector('.repo-card-foot span').textContent)
      .toBe('buildset finished 2 hours ago');
  });

  it('retries while it never connected', async function () {
    sockets[0].onclose();

    // the backoff is a timer on the page, so the retry is one tick away
    await toxicWaitFor(function () { return sockets.length === 2; });

    expect(sockets.length).toBe(2);
    expect(win.document.querySelector('.repo-grid')).not.toBeNull();
  });

  it('reconnects without a reload, and reloads when the new socket opens',
     async function () {
       send({ event_type: 'ready' });
       sockets[0].onclose();

       // a close after a working connection keeps the page and opens a new
       // socket instead of reloading into an error while the server is down
       await toxicWaitFor(function () { return sockets.length === 2; });
       expect(win.document.querySelector('.repo-grid')).not.toBeNull();

       sockets[1].onopen();

       // a reload drops the document the fixture was written into
       await toxicWaitFor(function () {
         return win.document.querySelector('.repo-grid') === null;
       });

       expect(win.document.querySelector('.repo-grid')).toBeNull();
     });

  it('does nothing while the page is going away', async function () {
    send({ event_type: 'ready' });
    win.dispatchEvent(new win.Event('pagehide'));
    sockets[0].onclose();

    await toxicFlush();

    expect(sockets.length).toBe(1);
    expect(win.document.querySelector('.repo-grid')).not.toBeNull();
  });
});
