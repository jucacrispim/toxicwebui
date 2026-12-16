/* The enabled switch of the management page.
 *
 * Each row is a form of its own and the checkbox saves the moment it
 * changes. One delegated listener on the document, like repo-settings.js:
 * the script is loaded by every page and a change that is not on the
 * management page is left alone.
 */

(function () {
  'use strict';

  var TOXIC = window.TOXIC;
  var tr = function (key, fallback) { return TOXIC.tr(key, fallback); };

  function forms() {
    return Array.prototype.slice.call(
      document.querySelectorAll('form[data-manage-enabled]'));
  }

  function setCount(name, value) {
    var node = document.querySelector('[data-count-' + name + ']');
    if (node) { node.textContent = String(value); }
  }

  // the counts are read from the boxes and not from an answer of the
  // server: the page has every row of the account already
  function paintCounts() {
    var checked = 0;
    forms().forEach(function (node) {
      var box = node.querySelector('input[name=enabled]');
      if (box && box.checked) { checked += 1; }
    });
    setCount('enabled', checked);
    setCount('disabled', forms().length - checked);
  }

  function paint(row, enabled) {
    if (row) { row.classList.toggle('is-disabled', !enabled); }
    paintCounts();
  }

  document.addEventListener('change', function (ev) {
    var box = ev.target;
    if (!box || box.name !== 'enabled' || box.type !== 'checkbox') { return; }

    var node = box.form;
    if (!node || !node.matches('form[data-manage-enabled]')) { return; }

    var row = node.closest('[data-repo-card]');
    var body = new URLSearchParams();
    if (box.checked) { body.set('enabled', 'on'); }

    fetch(node.getAttribute('action'), {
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
          paint(row, Boolean(data.enabled));
        });
    }).catch(function (err) {
      // the box goes back, otherwise the page says one thing and the
      // repository another
      box.checked = !box.checked;
      TOXIC.toast(err.message || tr('saveError', 'Could not save'), 'fail');
    });
  });
})();
