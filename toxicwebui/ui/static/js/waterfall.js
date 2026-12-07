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

  // the same three groups of views/waterfall.py
  var NO_COLOUR = { 'pending': true, 'ready': true, 'no builds': true,
                    'no config': true };
  var RUNNING = { 'running': true, 'preparing': true, 'cloning': true };

  function statusOf(status) {
    return STATUS[status] || ['pending', 'dot', status || 'unknown', false];
  }

  function isPending(status) {
    return Boolean(NO_COLOUR[status]);
  }

  function square(build, buildsetId) {
    var info = statusOf(build.status);
    var className = 'square';
    if (RUNNING[build.status]) {
      className += ' is-running';
    } else if (isPending(build.status)) {
      className += ' is-pending';
    }

    var link = el('a', className);
    link.href = '#' + (buildsetId || '');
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

  function buildNodes(build, buildsetId) {
    return [square(build, buildsetId), gear(Boolean(RUNNING[build.status]))];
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
      buildNodes(build, buildset.id).forEach(function (node) {
        td.appendChild(node);
      });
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

  function addBuildset(buildset) {
    if (rowFor(buildset.id)) { return; }

    var body = table.tBodies[0];
    var row = buildRow(buildset);
    row.classList.add('is-new');
    body.insertBefore(row, body.firstChild);
  }

  function patchBuild(build) {
    var buildset = build.buildset || {};
    var row = rowFor(buildset.id);
    if (!row || !build.builder) { return; }

    var td = row.querySelector('td[data-builder="' + build.builder.id + '"]');
    // a builder that has no column arrived after the page was built. The
    // next load adds it, and guessing its place here would reorder the
    // table under the reader
    if (!td) { return; }

    var old = td.querySelector('.square');
    if (old) { old.remove(); }
    var stale = td.querySelector('.gear');
    if (stale) { stale.remove(); }

    var nodes = buildNodes(build, buildset.id);
    for (var i = nodes.length - 1; i >= 0; i -= 1) {
      td.insertBefore(nodes[i], td.firstChild);
    }
  }

  function patchBuildset(buildset) {
    var row = rowFor(buildset.id);
    if (!row) { return; }

    var span = row.querySelector('.wf-duration');
    var since = sinceFor(buildset.total_time, buildset.started);
    if (!span || (!since && !formatDuration(buildset.total_time))) { return; }

    span.replaceWith(durationSpan(buildset.total_time, since));
  }

  // the duration of a buildset that is still running counts here, so the
  // number moves without one request per second
  function tick() {
    document.querySelectorAll('.wf-duration[data-since]').forEach(
      function (span) {
        var node = span.querySelector('.wf-time');
        if (node) { node.textContent = elapsed(span.dataset.since); }
      });
  }

  setInterval(tick, 1000);

  window.TOXIC.addBuildset = addBuildset;
  window.TOXIC.patchBuild = patchBuild;
  window.TOXIC.patchBuildset = patchBuildset;
})();
