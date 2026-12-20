/* The list of buildsets of one repository, kept current.
 *
 * The page arrives rendered from the server, so this file only patches what
 * the events change, the way stream.js does for the waterfall. A buildset
 * that arrives whole is the one piece of markup built here: the event
 * carries every build of it, and a fragment from the server would cost a
 * query in the hole for each one.
 */

(function () {
  'use strict';

  // the url lives in the main element and not in the list: the page with no
  // buildset has no list, and that is the page that most needs to hear
  // about the first one
  var main = document.querySelector('.repo-main[data-stream-url]');
  if (!main) { return; }

  var TR = window.TOXIC.tr;
  var el = window.TOXIC.el;
  var icon = window.TOXIC.icon;
  var formatDuration = window.TOXIC.formatDuration;
  var epochOf = window.TOXIC.epochOf;
  var STATUS = window.TOXIC_STATUS || {};

  var BUILD_URL = main.dataset.buildUrl || '';
  var RERUN_URL = main.dataset.rerunUrl || '';
  var CANCEL_URL = main.dataset.cancelUrl || '';
  var WATERFALL_URL = main.dataset.waterfallUrl || '';

  // the same group of views/repo.py
  var NO_COLOUR = { 'ready': true, 'no builds': true, 'no config': true };
  var CANCELLABLE = { 'pending': true, 'running': true };

  var list = document.querySelector('.buildset-list');
  // the status of the repository, which the server draws from the newest
  // buildset that is not pending
  var headPill = document.querySelector('[data-repo-status]');
  // without a list the page is the empty one, and only the server knows how
  // to draw a row of buildsets
  var patchable = Boolean(list);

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

  // the pill the template writes, so a row painted here looks the same
  function pillFor(status) {
    var info = statusOf(status);
    var pill = el('span', info[3] ? 'pill pill-plain' : 'pill');

    if (!info[3]) {
      pill.dataset.status = info[0];
      pill.appendChild(icon(info[1]));
      pill.appendChild(document.createTextNode(' '));
    }
    pill.appendChild(document.createTextNode(info[2]));
    return pill;
  }

  // the status of a repository is the status of its newest buildset, so only
  // an event of the buildset on top may paint the head of the page
  function paintRepo(status) {
    if (!headPill) { return; }
    headPill.replaceChildren(pillFor(status));
  }

  function hashFor(commit) {
    var button = el('button', 'hash', String(commit || '').slice(0, 8));
    button.type = 'button';
    button.dataset.copy = commit || '';
    button.title = TR('copyHash', 'Copy commit hash');
    return button;
  }

  function elapsed(since) {
    return formatDuration(Math.max(0, Math.floor(Date.now() / 1000) -
                                   Number(since)));
  }

  function durationFor(buildset) {
    var since = buildset.total_time ? '' : epochOf(buildset.started);
    var span = el('span', 'buildset-duration');
    if (since) { span.dataset.since = since; }

    var text = since ? elapsed(since) : formatDuration(buildset.total_time);
    if (text) {
      span.appendChild(icon('clock'));
      span.appendChild(el('span', 'bs-time', text));
    }
    return span;
  }

  // the chip is the way into the page of a build. On the waterfall that door
  // is the block of the cell, and this list has no columns to carry it. The
  // name of the builder is what a row is read by, and the number of the
  // build goes to the tooltip
  function chipFor(build) {
    var info = statusOf(build.status);
    var link = el('a', 'build-chip');
    link.href = BUILD_URL + (build.uuid || '');
    if (build.uuid) { link.dataset.build = build.uuid; }
    if (!isPending(build.status)) { link.dataset.status = info[0]; }

    var name = (build.builder || {}).name || '';
    var chip = name || TR('build', 'Build');
    if (!name && build.number) { chip += ' #' + build.number; }

    link.appendChild(el('span', 'build-chip-title', chip));
    link.appendChild(el('span', 'build-chip-status', info[2]));

    var number = build.number ? TR('build', 'Build') + ' #' + build.number
      : TR('build', 'Build');
    var bits = [number, build.status, formatDuration(build.total_time)];
    link.title = bits.filter(Boolean).join(' \u00b7 ');
    return link;
  }

  function cancelFor(kind, url) {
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

  // the cancel of a chip follows the status of the build, so it goes away
  // when the build stops being cancellable
  function syncChipCancel(chip, build) {
    var item = chip.parentNode;
    var drawn = item.querySelector('.cancel');
    if (drawn) { drawn.remove(); }
    if (!build.uuid || !isCancellable(build.status)) { return; }
    item.appendChild(cancelFor('build', buildCancelUrl(build)));
  }

  function syncRowCancel(row, builds) {
    if (!builds) { return; }

    var meta = row.querySelector('.buildset-meta');
    var drawn = meta.querySelector('.cancel');
    if (drawn) { drawn.remove(); }
    if (!hasCancellable(builds)) { return; }
    meta.insertBefore(cancelFor('buildset',
                                buildsetCancelUrl(row.dataset.buildset)),
                      meta.querySelector('.rerun'));
  }

  function buildsFor(buildset) {
    var wrapper = el('ul', 'buildset-builds');
    (buildset.builds || []).forEach(function (build) {
      var item = el('li');
      item.appendChild(chipFor(build));
      if (build.uuid && isCancellable(build.status)) {
        item.appendChild(cancelFor('build', buildCancelUrl(build)));
      }
      wrapper.appendChild(item);
    });
    return wrapper;
  }

  function rerunFor(buildset) {
    var label = TR('rerunBuildset', 'Rerun buildset');
    var button = el('button', 'rerun');

    button.type = 'button';
    button.dataset.rerun = '';
    button.dataset.url = RERUN_URL;
    button.dataset.branch = buildset.branch || '';
    button.dataset.namedTree = buildset.commit || '';
    button.title = label;
    button.setAttribute('aria-label', label);
    button.appendChild(icon('refresh'));
    return button;
  }

  function rowFor(buildset) {
    var row = el('li', 'buildset-row');
    row.dataset.buildset = String(buildset.id);
    row.dataset.status = statusOf(buildset.status)[0];

    var head = el('div', 'buildset-main');
    var title = el('h2', 'buildset-title');
    var link = el('a', null, buildset.title || '');
    link.href = WATERFALL_URL + '#' + buildset.id;
    title.appendChild(link);
    head.appendChild(title);
    head.appendChild(pillFor(buildset.status));

    var meta = el('div', 'buildset-meta');
    var branch = el('span', 'branch');
    branch.appendChild(icon('git'));
    branch.appendChild(
      document.createTextNode(' ' + (buildset.branch || '')));
    meta.appendChild(branch);
    meta.appendChild(hashFor(buildset.commit));
    meta.appendChild(durationFor(buildset));
    if (hasCancellable(buildset.builds)) {
      meta.appendChild(cancelFor('buildset', buildsetCancelUrl(buildset.id)));
    }
    meta.appendChild(rerunFor(buildset));

    row.appendChild(head);
    row.appendChild(meta);
    if ((buildset.builds || []).length) {
      row.appendChild(buildsFor(buildset));
    }
    return row;
  }

  function rowNode(buildsetId) {
    // the ids are mongo object ids, so they need no selector escaping
    return list.querySelector('li[data-buildset="' + buildsetId + '"]');
  }

  function addBuildset(buildset) {
    if (!list || rowNode(buildset.id)) { return; }

    var row = rowFor(buildset);
    row.classList.add('is-new');
    list.insertBefore(row, list.firstChild);
  }

  // a build event carries the build with its buildset, so the chip of that
  // build is found in the row and only its colour and its label change
  function paintChip(build) {
    var row = rowNode((build.buildset || {}).id);
    if (!row || !build.uuid) { return; }

    var chip = row.querySelector('[data-build="' + build.uuid + '"]');
    if (!chip) { return; }

    var info = statusOf(build.status);
    var label = chip.querySelector('.build-chip-status');
    if (label) { label.textContent = info[2]; }

    if (isPending(build.status)) {
      delete chip.dataset.status;
    } else {
      chip.dataset.status = info[0];
    }

    syncChipCancel(chip, build);
    if (build.buildset && build.buildset.builds) {
      syncRowCancel(row, build.buildset.builds.map(function (item) {
        return item.uuid === build.uuid ? build : item;
      }));
    }
  }

  function paintBuildset(buildset, running) {
    var row = rowNode(buildset.id);
    if (!row) { return; }

    row.dataset.status = statusOf(buildset.status)[0];
    var pill = row.querySelector('.pill');
    if (pill) { pill.replaceWith(pillFor(buildset.status)); }

    var duration = row.querySelector('.buildset-duration');
    if (duration) { duration.replaceWith(durationFor(buildset)); }

    (buildset.builds || []).forEach(paintChip);
    syncRowCancel(row, buildset.builds);

    // the head speaks for the newest buildset, which is the one on top. An
    // event of an older one changes its own row and nothing else
    if (row === list.firstElementChild) {
      paintRepo(running ? 'running' : buildset.status);
    }
  }

  function handle(data) {
    if (data.event_type === 'ready') { return; }

    if (!patchable) {
      // the first buildset of the repository is the moment to ask for the
      // page again
      location.reload();
      return;
    }

    // build_cancelled of a running build carries the status the build still
    // had, and the build_finished that follows is what says cancelled
    if (data.event_type === 'build_cancelled' &&
        data.status !== 'cancelled') {
      return;
    }

    // by name and not by prefix: an event nobody here knows paints nothing
    if (data.event_type === 'buildset_added') { addBuildset(data); return; }
    if (data.event_type === 'buildset_started' ||
        data.event_type === 'buildset_finished') {
      paintBuildset(data, data.event_type === 'buildset_started');
      return;
    }
    if (data.event_type.indexOf('build_') === 0) { paintChip(data); }
  }

  // the duration of a buildset that is still running counts here, so the
  // number moves without one request per second
  setInterval(function () {
    document.querySelectorAll('.buildset-duration[data-since]').forEach(
      function (span) {
        var node = span.querySelector('.bs-time');
        if (node) { node.textContent = elapsed(span.dataset.since); }
      });
  }, 1000);

  window.TOXIC.watchStream(main.dataset.streamUrl, handle);
})();
