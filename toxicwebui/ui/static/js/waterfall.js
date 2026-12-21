/* The rows and the squares of the waterfall.
 *
 * An event from the master carries everything a row needs, so the row is
 * built here instead of asking the server for a fragment: a fragment would
 * query the hole once per event, which is what the cell updates would cost
 * on every build that finishes.
 *
 * The functions are published on window.TOXIC because stream.js is the one
 * that receives the events, and it should not know how a row looks.
 */

(function () {
  'use strict';

  var table = document.querySelector('.waterfall');
  if (!table) { return; }

  var TR = window.TOXIC.tr;
  var el = window.TOXIC.el;
  var icon = window.TOXIC.icon;
  var formatDuration = window.TOXIC.formatDuration;
  var epochOf = window.TOXIC.epochOf;
  var STATUS = window.TOXIC_STATUS || {};
  var RERUN_URL = table.dataset.rerunUrl;
  var BUILD_URL = table.dataset.buildUrl || '';
  var CANCEL_URL = table.dataset.cancelUrl || '';

  // the same three groups of views/waterfall.py
  var NO_COLOUR = { 'ready': true, 'no builds': true, 'no config': true };
  var RUNNING = { 'running': true, 'preparing': true, 'cloning': true };
  var CANCELLABLE = { 'pending': true, 'running': true };

  function statusOf(status) {
    return STATUS[status] || ['pending', 'dot', status || 'unknown', false];
  }

  function isPending(status) {
    return Boolean(NO_COLOUR[status]);
  }

  function isCancellable(status) {
    return Boolean(CANCELLABLE[status]);
  }

  function hasCancellable(builds) {
    return (builds || []).some(function (build) {
      return isCancellable(build.status);
    });
  }

  function square(build) {
    var info = statusOf(build.status);
    var className = 'square';
    if (RUNNING[build.status]) {
      className += ' is-running';
    } else if (isPending(build.status)) {
      className += ' is-pending';
    }

    var link = el('a', className);
    link.href = BUILD_URL + (build.uuid || '');
    if (!isPending(build.status)) { link.dataset.status = info[0]; }

    var bits = [(build.builder || {}).name, build.status,
                formatDuration(build.total_time)];
    link.title = bits.filter(Boolean).join(' \u00b7 ');
    return link;
  }

  // the gear keeps its slot when the build is not running, otherwise the
  // cell would recentre and the square would jump sideways
  function gear(running) {
    var span = el('span', 'gear' + (running ? ' is-on' : ''));
    span.setAttribute('aria-hidden', 'true');
    span.appendChild(icon('cog'));
    return span;
  }

  // the small screen keeps the square and the big one wants the blocks of
  // the old waterfall. Both live in the cell and the stylesheet picks one
  function flat(build) {
    var wrapper = el('span', 'wf-flat');
    wrapper.appendChild(square(build));
    wrapper.appendChild(gear(Boolean(RUNNING[build.status])));
    return wrapper;
  }

  function blockHead(build) {
    var info = statusOf(build.status);
    var head = el('a', 'wf-build');
    head.dataset.status = info[0];
    if (build.uuid) {
      head.dataset.build = build.uuid;
      head.href = BUILD_URL + build.uuid;
    }

    var title = TR('build', 'Build');
    if (build.number) { title += ' #' + build.number; }

    head.appendChild(el('span', 'wf-build-title', title));
    var time = timeSpan('wf-build-time', build.total_time, build.started);
    if (time) { head.appendChild(time); }
    head.appendChild(el('span', 'wf-build-status', info[2]));
    return head;
  }

  // a step that is still running with no start has no time to show, so the
  // node only exists when there is one. A running one carries its start and
  // the tick of the page counts it, the same way the buildset does
  function timeSpan(className, totalTime, started) {
    var since = totalTime ? '' : epochOf(started);
    var text = since ? elapsed(since) : formatDuration(totalTime);
    if (!text) { return null; }

    var span = el('span', className, text);
    if (since) { span.dataset.since = since; }
    return span;
  }

  function timeNode(step) {
    return timeSpan('wf-step-time', step.total_time, step.started);
  }

  function stepBlock(step, build) {
    var info = statusOf(step.status);
    var node = el('a', 'wf-step');
    node.dataset.status = info[0];
    if (step.uuid) {
      node.dataset.step = step.uuid;
      // the step page lives under the build that owns it, the same path the
      // template writes
      if (build.uuid) { node.href = BUILD_URL + build.uuid + '/step/' + step.uuid; }
    }

    node.appendChild(el('span', 'wf-step-name', step.name || ''));
    var time = timeNode(step);
    if (time) { node.appendChild(time); }
    node.appendChild(el('span', 'wf-step-status', info[2]));
    return node;
  }

  function blocks(build) {
    var wrapper = el('div', 'wf-blocks');
    wrapper.appendChild(blockHead(build));
    (build.steps || []).forEach(function (step) {
      wrapper.appendChild(stepBlock(step, build));
    });
    return wrapper;
  }

  function buildNodes(build) {
    return [flat(build), blocks(build)];
  }

  function rerunButton(label, data) {
    var button = el('button', 'rerun');
    button.type = 'button';
    button.dataset.rerun = '';
    button.dataset.url = RERUN_URL;
    button.dataset.branch = data.branch || '';
    button.dataset.namedTree = data.namedTree || '';
    button.dataset.builder = data.builder || '';
    button.title = label;
    button.setAttribute('aria-label', label);
    button.appendChild(icon('refresh'));
    return button;
  }

  function cancelButton(kind, url) {
    var label = kind === 'build'
      ? TR('cancelBuild', 'Cancel build')
      : TR('cancelBuildset', 'Cancel buildset');
    var button = el('button', 'cancel');
    button.type = 'button';
    button.dataset.cancel = kind;
    button.dataset.url = url;
    button.title = label;
    button.setAttribute('aria-label', label);
    button.appendChild(icon('x'));
    return button;
  }

  function buildCancelUrl(build) {
    return BUILD_URL + (build.uuid || '') + '/cancel';
  }

  function buildsetCancelUrl(buildsetId) {
    return CANCEL_URL + buildsetId + '/cancel';
  }

  // the cancel of a cell follows the status of the build, so it goes away
  // when the build stops being cancellable
  function syncCellCancel(td, build) {
    var drawn = td.querySelector(':scope > .cancel');
    if (drawn) { drawn.remove(); }
    if (!build || !build.uuid || !isCancellable(build.status)) { return; }

    td.insertBefore(cancelButton('build', buildCancelUrl(build)),
                    td.querySelector(':scope > .rerun'));
  }

  function syncRowCancel(row, builds) {
    if (!builds) { return; }

    var meta = row.querySelector('.wf-meta');
    var drawn = meta.querySelector('.cancel');
    if (drawn) { drawn.remove(); }
    if (!hasCancellable(builds)) { return; }

    meta.insertBefore(cancelButton('buildset',
                                   buildsetCancelUrl(row.dataset.buildset)),
                      meta.querySelector('.rerun'));
  }

  // the builds of the buildset an event carries, with the build itself in
  // the place of the copy of it, which may be older than the event
  function buildsOf(build) {
    var builds = (build.buildset || {}).builds;
    if (!builds) { return null; }
    return builds.map(function (item) {
      if (build.uuid && item.uuid === build.uuid) { return build; }
      return item;
    });
  }

  function elapsed(since) {
    return formatDuration(Math.max(0, Math.floor(Date.now() / 1000) -
                                   Number(since)));
  }

  function sinceFor(totalTime, started) {
    return totalTime ? '' : epochOf(started);
  }

  function durationSpan(totalTime, since) {
    var span = el('span', 'wf-duration');
    if (since) { span.dataset.since = since; }

    var text = since ? elapsed(since) : formatDuration(totalTime);
    if (text) {
      span.appendChild(icon('clock'));
      span.appendChild(el('span', 'wf-time', text));
    }
    return span;
  }

  function columns() {
    var head = table.tHead && table.tHead.rows[0];
    if (!head) { return []; }
    return Array.prototype.map.call(
      head.querySelectorAll('th[data-builder]'),
      function (th) { return th.dataset.builder; });
  }

  function hasColumn(builder) {
    if (!builder || !builder.id) { return true; }
    var head = table.tHead && table.tHead.rows[0];
    if (!head) { return true; }
    return Boolean(head.querySelector(
      'th[data-builder="' + builder.id + '"]'));
  }

  function findBuild(builds, builderId) {
    var found = null;
    (builds || []).forEach(function (build) {
      if (build.builder && String(build.builder.id) === String(builderId)) {
        found = build;
      }
    });
    return found;
  }

  function cell(builderId, build, buildset) {
    var td = el('td');
    td.dataset.builder = String(builderId);
    if (build) {
      buildNodes(build).forEach(function (node) {
        td.appendChild(node);
      });
    }
    if (build && build.uuid && isCancellable(build.status)) {
      td.appendChild(cancelButton('build', buildCancelUrl(build)));
    }
    td.appendChild(rerunButton(TR('rerunBuild', 'Rerun build'), {
      branch: buildset.branch, namedTree: buildset.commit,
      builder: builderId
    }));
    return td;
  }

  function buildRow(buildset) {
    var row = el('tr');
    row.dataset.buildset = String(buildset.id);

    var first = el('td', 'wf-commit');
    var title = el('span', 'wf-title');
    var link = el('a', null, buildset.title || '');
    link.href = '#' + buildset.id;
    title.appendChild(link);

    var meta = el('span', 'wf-meta');
    var branch = el('span', 'branch');
    branch.appendChild(icon('git'));
    branch.appendChild(document.createTextNode(' ' + (buildset.branch || '')));
    meta.appendChild(branch);
    meta.appendChild(el('span', 'mono',
                        String(buildset.commit || '').slice(0, 8)));
    meta.appendChild(durationSpan(buildset.total_time,
                                  sinceFor(buildset.total_time,
                                           buildset.started)));
    if (hasCancellable(buildset.builds)) {
      meta.appendChild(cancelButton('buildset',
                                    buildsetCancelUrl(buildset.id)));
    }
    meta.appendChild(rerunButton(TR('rerunBuildset', 'Rerun buildset'), {
      branch: buildset.branch, namedTree: buildset.commit, builder: ''
    }));
    first.appendChild(title);
    first.appendChild(meta);
    row.appendChild(first);

    columns().forEach(function (builderId) {
      row.appendChild(cell(builderId, findBuild(buildset.builds, builderId),
                           buildset));
    });
    return row;
  }

  function rowFor(buildsetId) {
    // the ids are mongo object ids, so they need no selector escaping
    return table.tBodies[0].querySelector(
      'tr[data-buildset="' + buildsetId + '"]');
  }

  // the chip of a column header carries the status of the newest build, so
  // it follows the row that is on top. A row below the first one leaves the
  // header alone: the column speaks for the build above it
  function paintHeader(build, row) {
    if (!build.builder) { return; }
    if (row !== table.tBodies[0].firstElementChild) { return; }

    var head = table.tHead && table.tHead.rows[0];
    if (!head) { return; }

    var chip = head.querySelector(
      'th[data-builder="' + build.builder.id + '"] .builder-chip');
    if (!chip) { return; }

    if (isPending(build.status)) {
      delete chip.dataset.status;
      return;
    }
    chip.dataset.status = statusOf(build.status)[0];
  }

  // a row that was pushed down starts shifted back up by the distance it
  // moved, so it slides to its place instead of appearing there
  function pushRow(node, distance) {
    if (!distance) { return; }

    node.style.setProperty('--row-push', distance.toFixed(1) + 'px');
    node.classList.add('is-pushed');
    // once, because a row can be pushed again by the next buildset and the
    // listener would pile up on the same node
    node.addEventListener('animationend', function () {
      node.classList.remove('is-pushed');
      node.style.removeProperty('--row-push');
    }, { once: true });
  }

  function pushBelow(row, distance) {
    var node = row.nextElementSibling;
    while (node) {
      pushRow(node, distance);
      node = node.nextElementSibling;
    }
  }

  function addBuildset(buildset) {
    if (rowFor(buildset.id)) { return; }

    // a builder without a column changes the shape of the table, and only
    // the server knows where the column goes. The page reloads for it
    var unknown = (buildset.builds || []).some(function (build) {
      return !hasColumn(build.builder);
    });
    if (unknown) { location.reload(); return; }

    var body = table.tBodies[0];
    var row = buildRow(buildset);
    row.classList.add('is-new');
    // the row that was on top shows how far everything below it moved, and
    // that distance already counts the gap of the border spacing. Measuring
    // the height of the new row instead would miss the gap
    var moved = body.firstElementChild;
    var was = moved ? moved.getBoundingClientRect().top : 0;
    body.insertBefore(row, body.firstChild);
    pushBelow(row, moved ? moved.getBoundingClientRect().top - was : 0);

    (buildset.builds || []).forEach(function (build) {
      paintHeader(build, row);
    });
  }

  function patchBuild(build) {
    var buildset = build.buildset || {};
    var row = rowFor(buildset.id);
    if (!row || !build.builder) { return; }

    // a builder that has no column arrived after the page was built. A new
    // column moves every cell of the table, so the page asks the server for
    // the table instead of guessing the place of the column here
    if (!hasColumn(build.builder)) { location.reload(); return; }

    var td = row.querySelector('td[data-builder="' + build.builder.id + '"]');
    if (!td) { return; }

    // a step that starts arrives inside a rebuilt cell, so the steps already
    // on the page are read before the blocks go away and only the missing
    // ones are marked as new
    var drawn = {};
    td.querySelectorAll('.wf-step[data-step]').forEach(function (node) {
      drawn[node.dataset.step] = true;
    });

    var old = td.querySelectorAll('.wf-flat, .wf-blocks');
    old.forEach(function (node) { node.remove(); });

    var nodes = buildNodes(build);
    for (var i = nodes.length - 1; i >= 0; i -= 1) {
      td.insertBefore(nodes[i], td.firstChild);
    }

    td.querySelectorAll('.wf-step[data-step]').forEach(function (node) {
      if (!drawn[node.dataset.step]) { node.classList.add('is-new'); }
    });

    syncCellCancel(td, build);
    syncRowCancel(row, buildsOf(build));
    paintHeader(build, row);
  }

  // a step event carries the step itself, so the block is found by the uuid
  // and only its colour and its label change
  function patchStep(step) {
    var node = document.querySelector('[data-step="' + step.uuid + '"]');
    if (!node) {
      // the master creates the step when it starts, so a step that just
      // began has no block on the page yet. The event carries the whole
      // build, steps included, so the cell is rebuilt from it.
      if (step.build) { patchBuild(step.build); }
      return;
    }

    var info = statusOf(step.status);
    node.dataset.status = info[0];
    var label = node.querySelector('.wf-step-status');
    if (label) { label.textContent = info[2]; }

    // the block drawn while the step was running counts its time, and the
    // event that ends it brings the fixed one. Replacing the node also drops
    // the data-since, which would keep the tick counting it
    var time = timeNode(step);
    var drawn = node.querySelector('.wf-step-time');
    if (time && drawn) {
      drawn.replaceWith(time);
    } else if (time && label) {
      node.insertBefore(time, label);
    }
  }

  function patchBuildset(buildset) {
    var row = rowFor(buildset.id);
    if (!row) { return; }

    syncRowCancel(row, buildset.builds);

    var span = row.querySelector('.wf-duration');
    var since = sinceFor(buildset.total_time, buildset.started);
    if (!span || (!since && !formatDuration(buildset.total_time))) { return; }

    span.replaceWith(durationSpan(buildset.total_time, since));
  }

  // the duration of a buildset that is still running counts here, so the
  // number moves without one request per second
  function tick() {
    var selector = '.wf-duration[data-since], ' +
      '.wf-build-time[data-since], .wf-step-time[data-since]';
    document.querySelectorAll(selector).forEach(function (span) {
      var node = span.querySelector('.wf-time') || span;
      node.textContent = elapsed(span.dataset.since);
    });
  }

  setInterval(tick, 1000);

  window.TOXIC.addBuildset = addBuildset;
  window.TOXIC.patchBuild = patchBuild;
  window.TOXIC.patchBuildset = patchBuildset;
  window.TOXIC.patchStep = patchStep;
})();
