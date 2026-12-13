/* The name of a new repository, checked while the reader types.
 *
 * The master has no unique index on the name of a repository, so the only
 * warning that the name is taken is the add form asking before the reader
 * submits. The answer is a check or an x under the field, and it is written
 * on the field as well: the button of the form reads it to stay disabled.
 *
 * One delegated listener for the whole document, like actions.js: a page
 * without the add form leaves this script idle, and the shim of the
 * navigation does not run it twice.
 */

(function () {
  'use strict';

  var TOXIC = window.TOXIC;
  var tr = function (key, fallback) { return TOXIC.tr(key, fallback); };

  // the reader types a name one letter at a time, and every letter would be
  // a request to the master
  var WAIT = 300;

  var timer = null;
  // the answer of a request the reader already replaced says nothing about
  // the name on the screen
  var seq = 0;

  function hintOf(field) {
    var box = field.closest('.field');
    return box ? box.querySelector('[data-name-hint]') : null;
  }

  function clear(hint) {
    if (!hint) { return; }
    hint.hidden = true;
    hint.replaceChildren();
    hint.classList.remove('is-ok', 'is-bad');
  }

  function paint(hint, ok, message) {
    hint.replaceChildren(
      TOXIC.icon(ok ? 'check' : 'x'),
      document.createTextNode(' ' + message));
    hint.classList.toggle('is-ok', ok);
    hint.classList.toggle('is-bad', !ok);
    hint.hidden = false;
  }

  // the state goes on the field and out as an event: the button of the form
  // is painted by repo-add.js, and a taken name is one the master refuses
  function setState(field, value) {
    field.dataset.nameState = value;
    field.dispatchEvent(new CustomEvent('toxic-name-state', {
      bubbles: true,
      detail: { state: value }
    }));
  }

  function check(field) {
    var form = field.form;
    var hint = hintOf(field);
    var name = field.value.trim();

    if (!name) {
      clear(hint);
      setState(field, '');
      return;
    }

    var mine = ++seq;

    fetch(form.dataset.nameUrl + '?name=' + encodeURIComponent(name), {
      credentials: 'same-origin',
      headers: { 'Accept': 'application/json' }
    }).then(function (res) {
      // the session expired, and a 303 to the login page would parse as a
      // free name
      if (res.status === 401) {
        location.href = '/login';
        return null;
      }
      // a check that failed is not a name that is free, and the catch below
      // is what keeps the hint off the screen
      if (!res.ok) {
        throw new Error('HTTP ' + res.status);
      }
      return res.json().catch(function () { return {}; }).then(
        function (data) {
          // the answer of a name that was already replaced says nothing
          // about the name on the screen. The hint is presentation and the
          // state is the fact the button reads, so only the seq drops both
          if (mine !== seq) { return; }

          if (data.available) {
            if (hint) {
              paint(hint, true, tr('nameAvailable', 'Name is available.'));
            }
            setState(field, 'ok');
          } else {
            if (hint) {
              paint(hint, false, tr('nameTaken', 'Name is not available.'));
            }
            setState(field, 'bad');
          }
        });
    }).catch(function () {
      // a check that failed hides instead of guessing: the submit still
      // refuses a taken name on its own
      if (mine === seq) {
        clear(hint);
        setState(field, '');
      }
    });
  }

  document.addEventListener('input', function (ev) {
    var field = ev.target;
    if (!field || field.name !== 'name') { return; }

    var form = field.form;
    if (!form || !form.dataset.nameUrl) { return; }

    // the answer on the screen is about the name that was just replaced
    if (field.dataset.nameState) { setState(field, ''); }

    clearTimeout(timer);
    timer = setTimeout(function () { check(field); }, WAIT);
  });
})();
