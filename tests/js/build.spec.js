describe('build.js', function () {
  'use strict';

  // the page as the server renders it
  var HTML = [
    '<main class="main build-main" data-stream-url="/juca/tupi/build/bd1/stream">',
    '  <section class="card" data-status="running" data-build-card data-build="bd1">',
    '    <h2 class="build-title">Build #128',
    '      <span class="pill" data-status="running" data-build-status>',
    '        <svg class="icon"><use href="#dot"></use></svg>',
    '        <span data-build-label>running</span>',
    '      </span>',
    '    </h2>',
    '    <span class="mono" data-build-duration data-since="1796621000">1m 0s</span>',
    '  </section>',
    '  <div class="steps-head">',
    '    <button class="term-btn is-on" data-follow-all',
    '            aria-pressed="true">Follow output</button>',
    '  </div>',
    '  <div class="steps" data-steps>',
    '    <details class="step" data-status="success" data-step="st1">',
    '      <summary>',
    '        <span class="step-name">setup</span>',
    '        <span class="pill" data-status="success">',
    '          <svg class="icon"><use href="#check"></use></svg>',
    '          <span data-step-label>passing</span>',
    '        </span>',
    '        <span class="dur" data-step-duration>11s</span>',
    '      </summary>',
    '      <div class="step-body">',
    '        <div class="term-bar"></div>',
    '        <pre class="term" data-output>cloned</pre>',
    '      </div>',
    '    </details>',
    '  </div>',
    '</main>'
  ].join('\n');

  var win;
  var sockets;

  function card() {
    return win.document.querySelector('[data-build-card]');
  }

  function step(uuid) {
    return win.document.querySelector('[data-step="' + uuid + '"]');
  }

  function term() {
    return step('st1').querySelector('[data-output]');
  }

  function send(payload) {
    sockets[0].onmessage({ data: JSON.stringify(payload) });
  }

  function output(uuid, text) {
    return { event_type: 'step_output_info', uuid: uuid, output: text,
             build: { uuid: 'bd1' } };
  }

  // the date format of the master: weekday number, month, day, time, year
  // and offset
  function startedString(date) {
    function pad(n) { return (n < 10 ? '0' : '') + n; }
    return [date.getUTCDay(), pad(date.getUTCMonth() + 1),
            pad(date.getUTCDate()),
            [pad(date.getUTCHours()), pad(date.getUTCMinutes()),
             pad(date.getUTCSeconds())].join(':'),
            date.getUTCFullYear(), '+0000'].join(' ');
  }

  beforeEach(async function () {
    sockets = [];
    win = await toxicPage({
      html: HTML,
      scripts: ['ui', 'build'],
      before: function (frameWindow) {
        sockets = toxicSockets(frameWindow);
      }
    });
  });

  afterEach(toxicCleanup);

  it('opens one socket on the stream of the build', function () {
    expect(sockets.length).toBe(1);
    expect(sockets[0].url).toBe('ws://' + win.location.host +
                                '/juca/tupi/build/bd1/stream');
  });

  it('keeps the page still on the ready frame', function () {
    send({ event_type: 'ready' });

    expect(term().textContent).toBe('cloned');
  });

  describe('the output of a step', function () {
    it('is appended to the terminal of the step', function () {
      send(output('st1', '\nmake build'));

      expect(term().textContent).toBe('cloned\nmake build');
    });

    it('goes to the terminal of its own step', function () {
      send(output('st1', 'one'));
      send(output('st2', 'two'));

      expect(term().textContent).toBe('clonedone');
      expect(win.document.body.textContent).not.toContain('two');
    });

    it('is appended even when the event carries no build', function () {
      // the uuid of a step only exists in the document when this page drew
      // it, so the node is what scopes the event. Requiring the build of the
      // payload dropped the output of a whole build
      send({ event_type: 'step_output_info', uuid: 'st1', output: '!' });

      expect(term().textContent).toBe('cloned!');
    });

    it('of a step that is not on the page changes nothing', function () {
      expect(function () { send(output('gone', 'x')); }).not.toThrow();

      expect(term().textContent).toBe('cloned');
    });
  });

  describe('an event of another build', function () {
    // the socket is of the repository, so every build of it arrives here.
    // A rerun creates a build next to the one on the page, and its steps
    // used to be drawn on the page of the old one
    it('does not draw a step of another build', function () {
      send({ event_type: 'step_started', uuid: 'st9', status: 'running',
             name: 'setup', total_time: '', build: { uuid: 'bd2' } });

      expect(step('st9')).toBeNull();
    });
  });

  describe('a step that finishes', function () {
    beforeEach(function () {
      send({ event_type: 'step_finished', uuid: 'st1', status: 'fail',
             total_time: '0:01:26', output: 'cloned',
             build: { uuid: 'bd1' } });
    });

    it('repaints the pill', function () {
      expect(step('st1').dataset.status).toBe('fail');
      expect(step('st1').querySelector('[data-step-label]').textContent)
        .toBe('failing');
    });

    it('shows the duration the step took', function () {
      expect(step('st1').querySelector('[data-step-duration]').textContent)
        .toBe('1m 26s');
    });
  });

  describe('a terminal the stream never filled', function () {
    it('takes the whole output from the end of the step', function () {
      // a step ends with its output in the event, and that is all a page
      // without the stream of the output has to show. The fixture terminal
      // starts with what the server rendered, so it is emptied here: the
      // case is the terminal the stream never wrote to
      term().textContent = '';

      send({ event_type: 'step_finished', uuid: 'st1', status: 'success',
             total_time: '0:00:11', output: 'cloned\nbuilt',
             build: { uuid: 'bd1' } });

      expect(term().textContent).toBe('cloned\nbuilt');
    });

    it('keeps what the stream already wrote', function () {
      send(output('st1', '\nmore'));
      send({ event_type: 'step_finished', uuid: 'st1', status: 'success',
             total_time: '0:00:11', output: 'cloned\nmore',
             build: { uuid: 'bd1' } });

      expect(term().textContent).toBe('cloned\nmore');
    });

    it('is left alone by a step with no output at all', function () {
      send({ event_type: 'step_finished', uuid: 'st1', status: 'success',
             total_time: '0:00:11', output: '',
             build: { uuid: 'bd1' } });

      expect(term().textContent).toBe('cloned');
    });
  });

  describe('a step that starts', function () {
    function started() {
      send({ event_type: 'step_started', uuid: 'st2', status: 'running',
             name: 'functional', command: 'pytest tests/functional',
             total_time: '', build: { uuid: 'bd1' } });
    }

    it('gets a block of its own, open', function () {
      started();

      var node = step('st2');
      expect(node).not.toBeNull();
      expect(node.open).toBe(true);
      expect(node.dataset.status).toBe('running');
    });

    it('the block carries the name, the command and the terminal', function () {
      started();

      var node = step('st2');
      expect(node.querySelector('.step-name').textContent)
        .toBe('functional');
      expect(node.querySelector('.step-cmd').textContent)
        .toBe('pytest tests/functional');
      expect(node.querySelector('[data-step-label]').textContent)
        .toBe('running');
      expect(node.querySelector('[data-output]')).not.toBeNull();
    });

    it('does not draw a second block of a step already there', function () {
      send({ event_type: 'step_started', uuid: 'st1', status: 'running',
             name: 'setup', total_time: '', build: { uuid: 'bd1' } });

      expect(win.document.querySelectorAll('[data-step="st1"]').length)
        .toBe(1);
      expect(step('st1').dataset.status).toBe('running');
    });

    it('receives the output of the new terminal', function () {
      started();
      send(output('st2', 'collected 24 items'));

      expect(step('st2').querySelector('[data-output]').textContent)
        .toBe('collected 24 items');
    });
  });

  describe('the build', function () {
    it('repaints the card when it finishes', function () {
      send({ event_type: 'build_finished', uuid: 'bd1', status: 'fail',
             total_time: '0:00:48', started: '' });

      expect(card().dataset.status).toBe('fail');
      expect(card().querySelector('[data-build-label]').textContent)
        .toBe('failing');
      expect(card().querySelector('[data-build-duration]').textContent)
        .toBe('48s');
    });

    it('stops the clock when it finishes', function () {
      send({ event_type: 'build_finished', uuid: 'bd1', status: 'success',
             total_time: '0:00:48', started: '' });

      expect(card().querySelector('[data-build-duration]').dataset.since)
        .toBeUndefined();
    });

    it('starts the clock from the instant the master sent', function () {
      var started = startedString(new Date(Date.now() - 30000));

      send({ event_type: 'build_started', uuid: 'bd1', status: 'running',
             total_time: '', started: started });

      var duration = card().querySelector('[data-build-duration]');
      expect(Number(duration.dataset.since)).toBe(win.TOXIC.epochOf(started));
      expect(duration.textContent).toMatch(/^3[0-9]s$/);
    });

    it('leaves the page alone when the event is of another build',
       function () {
         send({ event_type: 'build_finished', uuid: 'other', status: 'fail',
                total_time: '0:00:10', started: '' });

         expect(card().dataset.status).toBe('running');
         expect(card().querySelector('[data-build-duration]').textContent)
           .toBe('1m 0s');
       });

    it('leaves the page alone on a buildset event', function () {
      expect(function () {
        send({ event_type: 'buildset_finished', id: 'bs1',
               total_time: '0:04:56' });
      }).not.toThrow();

      expect(card().dataset.status).toBe('running');
    });
  });

  describe('the build that is cancelled', function () {
    it('keeps the cancelled when the late build_cancelled arrives', function () {
      // the build_cancelled of a running build carries the status it still
      // had, and the build_finished is what says cancelled
      send({ event_type: 'build_finished', uuid: 'bd1', status: 'cancelled',
             total_time: '0:00:03', started: '' });
      send({ event_type: 'build_cancelled', uuid: 'bd1', status: 'running',
             total_time: '', started: '' });

      expect(card().querySelector('[data-build-label]').textContent)
        .toBe('cancelled');
    });

    it('paints the build_cancelled of a pending build', function () {
      send({ event_type: 'build_cancelled', uuid: 'bd1',
             status: 'cancelled', total_time: '', started: '' });

      expect(card().querySelector('[data-build-label]').textContent)
        .toBe('cancelled');
    });
  });

  describe('a page of one step', function () {
    // no card of a build and no list of steps: the page is the step alone,
    // and the socket is the same one of the page of its build
    var STEP_HTML = [
      '<main class="main build-main" data-stream-url="/juca/tupi/build/bd1/stream">',
      '  <div class="steps-head">',
      '    <button class="term-btn is-on" data-follow-all',
      '            aria-pressed="true">Follow output</button>',
      '  </div>',
      '  <div class="steps" data-steps>',
      '    <details class="step" data-status="running" data-step="st1"',
      '             data-focus open>',
      '      <summary>',
      '        <span class="step-name">setup</span>',
      '        <span class="pill" data-status="running">',
      '          <svg class="icon"><use href="#dot"></use></svg>',
      '          <span data-step-label>running</span>',
      '        </span>',
      '        <span class="dur" data-step-duration>1m 0s</span>',
      '      </summary>',
      '      <div class="step-body">',
      '        <pre class="term" data-output>cloned</pre>',
      '      </div>',
      '    </details>',
      '  </div>',
      '</main>'
    ].join('\n');

    beforeEach(async function () {
      sockets = [];
      win = await toxicPage({
        html: STEP_HTML,
        scripts: ['ui', 'build'],
        before: function (frameWindow) {
          sockets = toxicSockets(frameWindow);
        }
      });
    });

    it('gives the terminal the rest of the page', function () {
      expect(term().style.height).toMatch(/^\d+px$/);
      expect(term().style.maxHeight).toBe('none');
    });

    it('receives the output of the step', function () {
      send(output('st1', '\nmake build'));

      expect(term().textContent).toBe('cloned\nmake build');
    });

    it('repaints the step when it finishes', function () {
      send({ event_type: 'step_finished', uuid: 'st1', status: 'fail',
             total_time: '0:01:26', output: 'cloned',
             build: { uuid: 'bd1' } });

      expect(step('st1').dataset.status).toBe('fail');
      expect(step('st1').querySelector('[data-step-label]').textContent)
        .toBe('failing');
    });

    it('ignores the output of another step', function () {
      send(output('st9', 'x'));

      expect(term().textContent).toBe('cloned');
    });
  });

  describe('the step that is running', function () {
    function start(uuid) {
      send({ event_type: 'step_started', uuid: uuid || 'st2',
             status: 'running', name: 'functional',
             command: 'pytest tests/functional', total_time: '',
             build: { uuid: 'bd1' } });
      return step(uuid || 'st2');
    }

    function output(uuid) {
      return step(uuid).querySelector('[data-output]');
    }

    function finish(uuid) {
      send({ event_type: 'step_finished', uuid: uuid, status: 'success',
             total_time: '0:00:11', output: 'ok',
             build: { uuid: 'bd1' } });
    }

    it('takes the rest of the scroll area as the height of its terminal',
       function () {
         start();

         expect(output('st2').style.height).toMatch(/^\d+px$/);
         expect(output('st2').style.maxHeight).toBe('none');
       });

    it('keeps the terminal when the step finishes', function () {
      // the output the reader followed is still the one on the screen until
      // the step next to it starts
      start();
      finish('st2');

      expect(output('st2').style.height).toMatch(/^\d+px$/);
      expect(output('st2').style.maxHeight).toBe('none');
    });

    it('leaves the finished step behind when the next one starts',
       function () {
         start();
         finish('st2');
         start('st3');

         expect(output('st2').style.height).toBe('');
         expect(output('st3').style.height).toMatch(/^\d+px$/);
       });

    it('gives the page to the step the reader opens', function () {
      start();
      finish('st2');

      var node = step('st1');
      node.open = true;
      node.dispatchEvent(new win.Event('toggle'));

      expect(output('st1').style.height).toMatch(/^\d+px$/);
      expect(output('st2').style.height).toBe('');
    });

    it('takes the height away when the reader closes the step',
       function () {
         var node = step('st1');
         node.open = true;
         node.dispatchEvent(new win.Event('toggle'));
         node.open = false;
         node.dispatchEvent(new win.Event('toggle'));

         expect(output('st1').style.height).toBe('');
       });

    it('keeps the whole scroll area for a block below the head', function () {
      // the card and the head push the step away from the top of the page,
      // and measuring that distance used to shrink the terminal to the
      // minimum on a build loaded in the middle of a step
      Object.defineProperty(win.Element.prototype, 'clientHeight', {
        configurable: true,
        get: function () { return 800; }
      });
      win.Element.prototype.getBoundingClientRect = function () {
        return { top: 400, left: 0, right: 0, bottom: 0,
                 width: 0, height: 0 };
      };

      start();

      // 800 of scroll area, the block takes nothing above the terminal and
      // the sheet keeps 68px below it
      expect(output('st2').style.height).toBe('732px');
    });
  });

  describe('a build loaded with the step that broke it open', function () {
    var BROKEN = HTML.replace(
      'data-step="st1">',
      'data-step="st1" open>').replace(
        'data-status="success" data-step="st1"',
        'data-status="fail" data-step="st1"');

    beforeEach(async function () {
      sockets = [];
      win = await toxicPage({
        html: BROKEN,
        scripts: ['ui', 'build'],
        before: function (frameWindow) {
          sockets = toxicSockets(frameWindow);
        }
      });
    });

    it('gives the terminal of the open step the rest of the page', function () {
      expect(step('st1').dataset.focus).toBe('');
      expect(term().style.height).toMatch(/^\d+px$/);
      expect(term().style.maxHeight).toBe('none');
    });
  });

  describe('following the output', function () {
    var scrolled;
    var blocks;

    function followButton() {
      return win.document.querySelector('[data-follow-all]');
    }

    function turnOff() {
      followButton().setAttribute('aria-pressed', 'false');
      followButton().classList.remove('is-on');
    }

    function startedStep(uuid) {
      return { event_type: 'step_started', uuid: uuid, status: 'running',
               name: 'functional', total_time: '',
               build: { uuid: 'bd1' } };
    }

    // the iframe loads no stylesheet, so the terminal never overflows and
    // scrollTop would read 0 whatever the page did. The property is watched
    // here instead of the layout
    function watchScroll(node) {
      var position = { top: 0 };

      Object.defineProperty(node, 'scrollHeight', { value: 500 });
      Object.defineProperty(node, 'scrollTop', {
        get: function () { return position.top; },
        set: function (value) { position.top = value; }
      });

      return position;
    }

    beforeEach(async function () {
      scrolled = [];
      blocks = [];
      sockets = [];
      win = await toxicPage({
        html: HTML,
        scripts: ['ui', 'build', 'actions'],
        before: function (frameWindow) {
          sockets = toxicSockets(frameWindow);
          frameWindow.Element.prototype.scrollIntoView = function (options) {
            scrolled.push(this.dataset.step);
            blocks.push(options && options.block);
          };
        }
      });
    });

    it('starts on, with one button for the whole page', function () {
      expect(followButton().getAttribute('aria-pressed')).toBe('true');
      expect(followButton().classList.contains('is-on')).toBe(true);
      expect(win.document.querySelectorAll('[data-follow]').length).toBe(0);
    });

    it('goes to the step that just started', function () {
      send(startedStep('st2'));

      expect(scrolled).toEqual(['st2']);
      expect(step('st2').open).toBe(true);
    });

    it('puts the step that starts at the top of the page', function () {
      send(startedStep('st2'));

      expect(blocks).toEqual(['start']);
    });

    it('puts a step the reader opens at the top of the page', function () {
      var node = step('st1');
      node.open = true;
      node.dispatchEvent(new win.Event('toggle'));

      expect(scrolled).toEqual(['st1']);
      expect(blocks).toEqual(['start']);
    });

    it('leaves the screen alone on a new step when it is off', function () {
      turnOff();

      send(startedStep('st2'));

      // the block still opens by itself: what the follow decides is the
      // scroll, not the block
      expect(step('st2').open).toBe(true);
      expect(scrolled).toEqual([]);
    });

    it('keeps the terminal at the end while the output arrives', function () {
      var position = watchScroll(term());

      send(output('st1', '\nmore'));

      expect(position.top).toBe(500);
      expect(scrolled).toEqual(['st1']);
    });

    it('leaves the terminal alone when it is off', function () {
      var position = watchScroll(term());
      turnOff();

      send(output('st1', '\nmore'));

      expect(position.top).toBe(0);
      expect(scrolled).toEqual([]);
    });

    it('goes to the output when it is turned on', function () {
      turnOff();

      followButton().click();

      expect(followButton().getAttribute('aria-pressed')).toBe('true');
      expect(scrolled).toEqual(['st1']);
    });
  });
});
