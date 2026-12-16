/* The notifications of a repository, saved without reloading the page.
 *
 * Every plugin is a form of its own and works on its own: this script sends
 * the same body to the same url and paints the summary with the answer. A
 * route answers json when the caller asks for it, so a form without
 * javascript still posts and still gets the page back.
 *
 * One delegated listener for the whole document, like repo-settings.js. The
 * two scripts listen for the same form[data-remote], and what tells the
 * pages apart is the base url each one carries.
 */

(function () {
  'use strict';

  var TOXIC = window.TOXIC;
  var tr = function (key, fallback) { return TOXIC.tr(key, fallback); };

  function setEnabled(card, enabled) {
    if (!card) { return; }

    card.classList.toggle('is-on', enabled);
    card.classList.toggle('is-off', !enabled);

    // the two pills are both in the summary and one of them is hidden: the
    // server says the state and the script only picks who shows
    var on = card.querySelector('[data-notif-on]');
    var off = card.querySelector('[data-notif-off]');
    if (on) { on.hidden = !enabled; }
    if (off) { off.hidden = enabled; }

    var disable = card.querySelector('[data-notif-disable]');
    if (disable) { disable.hidden = !enabled; }
  }

  function paint(card, data, kind) {
    if (!card) { return; }

    var wasOn = card.classList.contains('is-on');
    setEnabled(card, Boolean(data.enabled));

    var sub = card.querySelector('.notif-sub');
    if (sub && data.sub) { sub.textContent = data.sub; }

    var label = card.querySelector('[data-notif-label]');
    if (label && data.label) { label.textContent = data.label; }

    // the pill and the buttons are the visible answer of a turn on or off.
    // A save of what was already on changes nothing, and that is the one
    // that needs a word
    if (kind === 'notification-save' && wasOn) {
      TOXIC.toast(tr('saved', 'Saved'), 'success');
    }
  }

  function busy(button, on) {
    if (!button) { return; }
    button.disabled = on;
    button.classList.toggle('is-busy', on);
  }

  function post(url, body, kind, node, button) {
    busy(button, true);

    fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Accept': 'application/json' },
      body: body
    }).then(function (res) {
      // the session expired, and a 303 to the login page would parse as a
      // success and paint nothing
      if (res.status === 401) {
        location.href = '/login';
        return null;
      }
      return res.json().catch(function () { return {}; }).then(
        function (data) {
          if (!res.ok) {
            throw new Error(data.error || tr('saveError', 'Could not save'));
          }
          paint(node.closest('.notif'), data, kind);
        });
    }).catch(function (err) {
      TOXIC.toast(err.message || tr('saveError', 'Could not save'), 'fail');
    }).then(function () {
      busy(button, false);
    });
  }

  function submit(node, button) {
    // the disable button posts the same form to another url, and both the
    // kind and the url come from it. The attribute and not the property:
    // .action and .formAction resolve to an absolute url
    var kind = (button && button.dataset.remote) || node.dataset.remote;
    var action = (button && button.getAttribute('formaction')) ||
        node.getAttribute('action');

    post(action, new URLSearchParams(new FormData(node)), kind, node, button);
  }

  document.addEventListener('submit', function (ev) {
    var node = ev.target;
    if (!node.matches || !node.matches('form[data-remote]')) { return; }
    if (!node.closest('[data-notifications-url]')) { return; }
    ev.preventDefault();
    submit(node, ev.submitter);
  });

  // a required field with nothing in it is a save the server refuses, so the
  // button waits. A checkbox counts as filled when it is checked, which is
  // the same thing the browser asks of it before a submit
  function sync(node) {
    var button = node.querySelector('[data-notif-save]');
    if (!button) { return; }

    button.disabled = !Array.prototype.every.call(
      node.querySelectorAll('[required]'), function (field) {
        if (field.type === 'checkbox') { return field.checked; }
        return Boolean(field.value.trim());
      });
  }

  function formOf(target) {
    var node = target && target.form;
    if (!node || !node.closest('[data-notifications-url]')) { return null; }
    return node.matches('form[data-remote]') ? node : null;
  }

  document.addEventListener('input', function (ev) {
    var node = formOf(ev.target);
    if (node) { sync(node); }
  });

  document.addEventListener('change', function (ev) {
    var node = formOf(ev.target);
    if (node) { sync(node); }
  });

  // the browser puts the values back on a reload without an input event,
  // and the button came from the server disabled
  Array.prototype.forEach.call(
    document.querySelectorAll('[data-notifications-url] form[data-remote]'),
    sync);
})();
