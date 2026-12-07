/* The websocket that keeps the repository list current.
 *
 * buildset_started and buildset_finished are the two events that move the
 * status of a repository, and the body of both carries the repository dict
 * and the whole buildset. That is what a card shows, so the card is painted
 * here instead of reloading the page.
 *
 * A socket that closes is not silent. The events of the gap are gone, so the
 * page reloads and the server rebuilds the list.
 */

(function () {
  'use strict';

  var grid = document.querySelector('.repo-grid');
  if (!grid || !window.WebSocket || !grid.dataset.streamUrl) { return; }

  var STATUS = window.TOXIC_STATUS || {};
  var el = window.TOXIC.el;
  var icon = window.TOXIC.icon;
  var tr = window.TOXIC.tr;

  // the same fallback the waterfall uses for a status with no entry
  function statusOf(status) {
    return STATUS[status] || ['pending', 'dot', status || 'unknown', false];
  }

  function cardOf(repoId) {
    return grid.querySelector('[data-repo-id="' + repoId + '"]');
  }

  // the pill the template writes, so a card painted here looks the same
  function pill(status) {
    var info = statusOf(status);
    var node = el('span', info[3] ? 'pill pill-plain' : 'pill');

    if (!info[3]) {
      node.dataset.status = info[0];
      node.appendChild(icon(info[1]));
      node.appendChild(document.createTextNode(' '));
    }
    node.appendChild(document.createTextNode(info[2]));
    return node;
  }

  function patchStatus(card, status) {
    card.dataset.status = statusOf(status)[0];

    var box = card.querySelector('.repo-card-status');
    if (box) { box.replaceChildren(pill(status)); }
  }

  function commitNode(commit, title) {
    var line = el('p', 'repo-card-commit');

    var hash = el('button', 'hash', commit.slice(0, 7));
    hash.dataset.copy = commit;
    hash.title = tr('copyHash', 'Copy commit hash');

    line.appendChild(hash);
    line.appendChild(el('span', 'commit-title', title));
    return line;
  }

  function patchCommit(card, buildset) {
    var commit = String(buildset.commit || '');
    if (!commit) { return; }

    // the card of a repository with no buildset has a note instead of the
    // commit line, so the note goes
    var note = card.querySelector('.no-builds');
    if (note) { note.remove(); }

    var line = card.querySelector('.repo-card-commit');
    if (!line) {
      var head = card.querySelector('.repo-card-title');
      if (!head) { return; }
      head.parentNode.appendChild(
        commitNode(commit, buildset.title || ''));
      return;
    }

    var hash = line.querySelector('.hash');
    if (hash) {
      hash.dataset.copy = commit;
      hash.textContent = commit.slice(0, 7);
    }

    var title = line.querySelector('.commit-title');
    if (title) { title.textContent = buildset.title || ''; }
  }

  function patchWhen(card, label) {
    var foot = card.querySelector('.repo-card-foot span');
    if (!foot || !label) { return; }
    foot.textContent = label + ' ' + (grid.dataset.justNow || '');
  }

  function handle(data) {
    if (data.event_type === 'ready') { return; }

    var repo = data.repository || {};
    if (!repo.id) { return; }

    var card = cardOf(String(repo.id));
    if (!card) { return; }

    var started = data.event_type === 'buildset_started';
    patchStatus(card, started ? 'running' : data.status);
    patchCommit(card, data);
    patchWhen(card, started ? grid.dataset.startedLabel
                            : grid.dataset.finishedLabel);
  }

  var everConnected = false;
  var leaving = false;
  var retry = 1000;

  function connect() {
    var scheme = location.protocol === 'https:' ? 'wss://' : 'ws://';
    var socket = new WebSocket(
      scheme + location.host + grid.dataset.streamUrl);

    socket.onmessage = function (event) {
      everConnected = true;
      handle(JSON.parse(event.data));
    };

    socket.onclose = function () {
      // the first connection failed, so the server may still be starting:
      // try again. Once it worked, a close means events were missed.
      if (leaving) { return; }
      if (everConnected) { location.reload(); return; }
      setTimeout(connect, retry);
      retry = Math.min(retry * 2, 30000);
    };
  }

  window.addEventListener('pagehide', function () { leaving = true; });

  connect();
})();
