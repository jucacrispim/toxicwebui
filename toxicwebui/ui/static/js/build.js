/* The build page: the card, the steps and their terminals, kept current.
 *
 * The page arrives rendered from the server, so this file only patches what
 * the events change. A step that starts while the reader watches has no
 * block on the page yet, and that is the one piece of markup built here.
 */

(function () {
  'use strict';

  var main = document.querySelector('.build-main[data-stream-url]');
  if (!main) { return; }

  var el = window.TOXIC.el;
  var icon = window.TOXIC.icon;
  var formatDuration = window.TOXIC.formatDuration;
  var epochOf = window.TOXIC.epochOf;
  var STATUS = window.TOXIC_STATUS || {};

  var card = document.querySelector('[data-build-card]');
  var buildUuid = card && card.dataset.build;
  var steps = document.querySelector('[data-steps]');
  // the server writes the start of a running build here, and it is what the
  // clock below counts from
  var clock = card && card.querySelector('[data-build-duration]');
  var since = clock ? clock.dataset.since : null;

  // the same two groups of views/build.py
  var NO_COLOUR = { 'ready': true, 'no builds': true, 'no config': true };

  function statusOf(status) {
    return STATUS[status] || ['pending', 'dot', status || 'unknown', false];
  }

  function stepNode(uuid) {
    return document.querySelector('[data-step="' + uuid + '"]');
  }

  // one toggle for the page, and the state is in the button: the shim of the
  // navigation runs this file again, and a variable here would start on
  // whatever the default is instead of what the reader chose
  function following() {
    var button = document.querySelector('[data-follow-all]');
    return Boolean(button) && button.getAttribute('aria-pressed') === 'true';
  }

  function scrollTerm(node) {
    var term = node.querySelector('[data-output]');
    if (term) { term.scrollTop = term.scrollHeight; }
  }

  // keeps the step on screen and its terminal at the end. `nearest` leaves
  // the page alone while the step is already visible, which is what makes
  // this cheap enough to run on every chunk of output
  function followStep(node) {
    node.scrollIntoView({ block: 'nearest' });
    scrollTerm(node);
  }

  function runningStep() {
    var found = null;
    document.querySelectorAll('[data-step]').forEach(function (node) {
      if (!found && node.dataset.status === 'running') { found = node; }
    });
    return found;
  }

  // the step the page is showing: its terminal takes the rest of the scroll
  // area. It is a mark in the DOM and not a variable here, because the shim
  // of the navigation runs this file again over the page that is already
  // there
  function focusedStep() {
    var node = document.querySelector('.step[data-focus]');
    return node && node.open ? node : null;
  }

  // makes ``node`` the step on the screen. Only when a new step starts or
  // the reader opens one, the block goes to the top of the page
  function focusStep(node, scroll) {
    document.querySelectorAll('.step[data-focus]').forEach(function (other) {
      if (other !== node) { delete other.dataset.focus; }
    });

    if (node) { node.dataset.focus = ''; }
    if (node && scroll) { node.scrollIntoView({ block: 'start' }); }
    fitOutput();
  }

  // the terminal of the focused step is as tall as what is left of the
  // scroll area. The height comes from the block and not from the position
  // of the terminal, so it does not change with the scroll, and the 340px
  // of the stylesheet are what every other step gets
  function fitOutput() {
    document.querySelectorAll('[data-step] [data-output]').forEach(
      function (term) {
        term.style.height = '';
        term.style.maxHeight = '';
      });

    var node = focusedStep();
    if (!node) { return; }

    var term = node.querySelector('[data-output]');
    if (!term) { return; }

    // what the block takes above its terminal, the bottom padding of the
    // sheet and a loose pixel for the border of the terminal. The position
    // of the block is not part of this: the terminal gets the whole scroll
    // area, and the block that is below the head is reached by scrolling
    var overhead = term.getBoundingClientRect().top -
      node.getBoundingClientRect().top;
    var room = main.clientHeight - overhead - 68;
    term.style.maxHeight = 'none';
    term.style.height = Math.max(240, Math.floor(room)) + 'px';
  }

  // details fires toggle asynchronously and this file opens blocks too, so
  // the ones opened here are marked: only the click of the reader scrolls
  // the page
  function openBlock(node) {
    if (node.open) { return; }

    node.dataset.auto = '';
    node.open = true;
  }

  // where the output is happening now, or the last step of a build that has
  // already ended
  function outputStep() {
    var running = null;
    var last = null;

    document.querySelectorAll('[data-step]').forEach(function (node) {
      last = node;
      if (!running && node.dataset.status === 'running') { running = node; }
    });

    return running || last;
  }

  // the socket is of the repository, so the steps of every build of it
  // arrive here. A block is drawn only for the build on the page, which is
  // what keeps the steps of a rerun out of the page of the build it replaced
  function belongsToPage(build) {
    return Boolean(build) && build.uuid === buildUuid;
  }

  // the pill carries the colour in data-status and the label in a span, so
  // both change here and the icon too
  function paintPill(pill, status) {
    if (!pill) { return; }

    var info = statusOf(status);
    var svg = pill.querySelector('svg');
    if (svg) { svg.replaceWith(icon(info[1])); }

    var label = pill.querySelector('[data-build-label], [data-step-label]');
    if (label) { label.textContent = info[2]; }

    if (NO_COLOUR[status]) {
      delete pill.dataset.status;
    } else {
      pill.dataset.status = info[0];
    }
  }

  function paintBuild(build) {
    // the socket is of the repository, so the builds of the other builders
    // and the buildsets arrive here too
    if (!card || build.uuid !== buildUuid) { return; }

    // build_cancelled of a running build carries the status the build still
    // had, and the build_finished that follows is what says cancelled
    if (build.event_type === 'build_cancelled' &&
        build.status !== 'cancelled') {
      return;
    }

    card.dataset.status = statusOf(build.status)[0];
    paintPill(card.querySelector('[data-build-status]'), build.status);

    // the clock only exists while there is nothing to measure, so a finished
    // build replaces it with the number the master sent
    if (!clock) { return; }

    since = build.total_time ? null : epochOf(build.started);
    if (since) {
      clock.dataset.since = since;
      clock.textContent = formatDuration(elapsed());
    } else {
      delete clock.dataset.since;
      clock.textContent = formatDuration(build.total_time);
    }
  }

  function elapsed() {
    return Math.max(0, Math.floor(Date.now() / 1000) - Number(since));
  }

  function pillFor(status) {
    var info = statusOf(status);
    var pill = el('span', 'pill');
    pill.dataset.status = info[0];
    pill.appendChild(icon(info[1]));

    var label = el('span', null, info[2]);
    label.dataset.stepLabel = '';
    pill.appendChild(label);
    return pill;
  }

  function termBar(step) {
    var bar = el('div', 'term-bar');
    bar.appendChild(el('span', 'term-dot'));
    bar.appendChild(el('span', 'term-dot'));
    bar.appendChild(el('span', 'term-title', step.name || ''));
    return bar;
  }

  // a step that starts arrives after the page was built, so its block is
  // assembled here from the fields the event carries
  function appendStep(step) {
    if (!steps) { return; }

    var node = el('details', 'step');
    node.dataset.status = statusOf(step.status)[0];
    node.dataset.step = step.uuid;
    // the reader is watching this build, so the new step is the one to see
    openBlock(node);

    var summary = el('summary');
    var caret = icon('chevron-right');
    caret.classList.add('step-caret');
    summary.appendChild(caret);
    summary.appendChild(el('span', 'step-name', step.name || ''));
    summary.appendChild(el('span', 'step-cmd', step.command || ''));
    summary.appendChild(el('span', 'step-spacer'));
    summary.appendChild(pillFor(step.status));

    var duration = el('span', 'dur');
    duration.dataset.stepDuration = '';
    duration.textContent = formatDuration(step.total_time);
    summary.appendChild(duration);

    var body = el('div', 'step-body');
    body.appendChild(termBar(step));
    var term = el('pre', 'term');
    term.dataset.output = '';
    body.appendChild(term);

    node.appendChild(summary);
    node.appendChild(body);
    steps.appendChild(node);

    focusStep(node, following());
  }

  // the terminal is written as the output streams in, so an empty one when
  // the step ends means no stream reached the page and the output of the
  // step is all there is
  function fillOutput(node, text) {
    if (!text) { return; }

    var term = node.querySelector('[data-output]');
    if (!term || term.textContent) { return; }

    term.textContent = text;
    if (following()) { scrollTerm(node); }
  }

  function paintStep(step) {
    var node = stepNode(step.uuid);
    if (!node) {
      // only a step that just began is drawn here, and only of the build on
      // the page. Any other step of a page loaded before it was created is
      // what a reload is for
      if (!belongsToPage(step.build)) { return; }
      if (step.status === 'running') { appendStep(step); }
      return;
    }

    var wasRunning = node.dataset.status === 'running';

    node.dataset.status = statusOf(step.status)[0];
    paintPill(node.querySelector('.pill'), step.status);

    var duration = node.querySelector('[data-step-duration]');
    if (duration) {
      duration.textContent = formatDuration(step.total_time);
    }

    fillOutput(node, step.output);

    // a step that starts takes the page, and it keeps it when it ends: the
    // output the reader was watching is still the one on the screen
    if (step.status === 'running' && !wasRunning) {
      openBlock(node);
      focusStep(node, following());
    } else {
      fitOutput();
    }
  }

  function appendOutput(data) {
    // the uuid of a step is in the document only when this page drew it, so
    // the node is the scope: the socket carries the whole repository
    var node = stepNode(data.uuid);
    if (!node) { return; }

    var term = node.querySelector('[data-output]');
    if (!term) { return; }

    term.appendChild(document.createTextNode(data.output || ''));

    if (following()) { followStep(node); }
  }

  function handle(data) {
    if (data.event_type === 'ready') { return; }
    if (data.event_type === 'step_output_info') { appendOutput(data); return; }
    if (data.event_type.indexOf('step_') === 0) { paintStep(data); return; }
    paintBuild(data);
  }

  // turning it on takes the page to where the output is happening, which is
  // the step that is running or the last one of a build that already ended
  document.addEventListener('toxic-follow', function (ev) {
    if (!ev.detail || !ev.detail.on) { return; }

    var node = outputStep();
    if (!node) { return; }

    openBlock(node);
    focusStep(node, true);
  });

  // the duration of a build that is still running counts here, so the number
  // moves without one request per second
  setInterval(function () {
    if (!clock || !since) { return; }

    clock.textContent = formatDuration(elapsed());
  }, 1000);

  // the step the reader opens is the one on the screen: it goes to the top
  // and its terminal takes the rest of the page
  document.addEventListener('toggle', function (ev) {
    var node = ev.target;
    if (!node.classList || !node.classList.contains('step')) { return; }

    if (!node.open) {
      if (node.hasAttribute('data-focus')) {
        var live = runningStep();
        focusStep(live && live.open ? live : null);
      }
      return;
    }

    if (node.hasAttribute('data-auto')) {
      delete node.dataset.auto;
      focusStep(node, false);
      return;
    }

    focusStep(node, true);
  }, true);

  // the terminal of the focused step is the height of the scroll area that
  // is left, so it changes with the window
  if (window.ResizeObserver) {
    new window.ResizeObserver(fitOutput).observe(main);
  }

  // a page loaded in the middle of a step opens that step, and the step is
  // the one the page shows. No scroll: the reader arrived at the top
  var current = runningStep();
  if (current && current.open) {
    focusStep(current, false);
  } else if (!card) {
    // the page of one step arrives with the step focused, and its terminal
    // only fills the page when the block is at the top
    var marked = document.querySelector('.step[data-focus]');
    if (marked && marked.open) { focusStep(marked, true); }
  } else {
    // a build with no step running still has the block that broke it open,
    // and that is the output the reader came for
    var opened = document.querySelector('.step[open]');
    if (opened) { focusStep(opened, false); }
  }

  fitOutput();

  if (window.WebSocket) {
    window.TOXIC.watchStream(main.dataset.streamUrl, handle);
  }
})();
