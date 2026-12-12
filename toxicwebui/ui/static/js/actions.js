/* What a click does on a page that is already loaded.
 *
 * One delegated listener for the whole document: copy, reveal, follow and
 * rerun. Every handler checks its own attribute and returns, so the order
 * of the blocks here is the only thing to keep in mind.
 */

(function () {
  'use strict';

  var tr = window.TOXIC.tr;
  var toast = window.TOXIC.toast;

  // schedules a buildset, or one builder of it, without leaving the page
  function rerun(btn) {
    var body = new URLSearchParams({
      branch: btn.dataset.branch,
      named_tree: btn.dataset.namedTree,
      builder: btn.dataset.builder || ''
    });

    btn.disabled = true;
    btn.classList.add('is-busy');

    fetch(btn.dataset.url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: body
    }).then(function (res) {
      // the session expired, and the login page would parse as a success
      if (res.status === 401) {
        location.href = '/login';
        return null;
      }
      if (!res.ok) {
        throw new Error('HTTP ' + res.status);
      }
      // a 200 is a success even with no body, and an empty body makes
      // json() reject. Treating that as a failure told the reader the
      // buildset was not scheduled when it was
      return res.json().catch(function () { return {}; });
    }).then(function (data) {
      if (!data) {
        return;
      }
      // a rerun of a build answers the page of the build it created. The
      // server knows which one it is, and this is the only source that does
      // not race the event of the stream. Only the button of the build page
      // carries data-open: a rerun asked from the waterfall stays there
      if (data.url && btn.dataset.open === 'build') {
        window.TOXIC.leave();
        location.href = data.url;
        return;
      }

      var msg = data.rerun === 'build'
        ? tr('buildRerun', 'Build re-scheduled')
        : tr('buildsetRerun', 'Buildset re-scheduled');
      toast(msg, 'success');
    }).catch(function () {
      toast(tr('rerunError', 'Error re-scheduling buildset'), 'fail');
    }).then(function () {
      btn.disabled = false;
      btn.classList.remove('is-busy');
    });
  }

  document.addEventListener('click', function (ev) {
    var copyBtn = ev.target.closest('[data-copy]');
    if (copyBtn) {
      ev.preventDefault();
      var value = copyBtn.dataset.copy;
      navigator.clipboard.writeText(value).then(function () {
        var was = copyBtn.textContent;
        copyBtn.textContent = tr('copied', 'copied');
        copyBtn.classList.add('is-copied');
        setTimeout(function () {
          copyBtn.textContent = was;
          copyBtn.classList.remove('is-copied');
        }, 1200);
      });
      return;
    }

    var revealBtn = ev.target.closest('[data-reveal]');
    if (revealBtn) {
      var row = revealBtn.closest('[data-secret-row]');
      var valueInput = row.querySelector('.secret-value');
      var mask = row.querySelector('.secret-mask');
      var shown = !valueInput.hidden;

      valueInput.hidden = shown;
      mask.hidden = !shown;
      revealBtn.textContent = shown ? 'show' : 'hide';
      if (!shown) {
        valueInput.focus();
      }
      return;
    }

    var followBtn = ev.target.closest('[data-follow-all]');
    if (followBtn) {
      // the state lives in the button and not in a variable of a script:
      // the shim of the navigation runs the scripts of the page again, and
      // the answer has to be the one the reader sees
      var on = followBtn.getAttribute('aria-pressed') !== 'true';
      followBtn.setAttribute('aria-pressed', on ? 'true' : 'false');
      followBtn.classList.toggle('is-on', on);
      document.dispatchEvent(new CustomEvent('toxic-follow', {
        detail: { on: on }
      }));
      return;
    }

    var rerunBtn = ev.target.closest('[data-rerun]');
    if (rerunBtn) {
      ev.preventDefault();
      rerun(rerunBtn);
    }
  });
})();
