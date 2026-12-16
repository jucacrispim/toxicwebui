/* The button of the add form, disabled until the form is ready.
 *
 * The fields the form needs are the ones it lists in data-required, and a
 * name the check of repo-name.js painted as taken is a name the master
 * refuses: in both cases the button says so instead of letting the reader
 * post and read an error.
 *
 * One delegated listener for the whole document, like actions.js: a page
 * without the form leaves this script idle, and the shim of the navigation
 * does not run it twice.
 */

(function () {
  'use strict';

  // the add form of a repository lists nothing by default: the two fields
  // of the form are what it needs
  var REQUIRED = ('name url');

  function fieldOf(form, name) {
    return form.querySelector('[name="' + name + '"]');
  }

  function requiredOf(form) {
    return (form.dataset.required || REQUIRED).split(' ');
  }

  function sync(form) {
    var button = form.querySelector('button[type=submit]');
    if (!button) { return; }

    var ready = requiredOf(form).every(function (name) {
      var field = fieldOf(form, name);
      return Boolean(field && field.value.trim());
    });

    var name = fieldOf(form, 'name');
    if (name && name.dataset.nameState === 'bad') { ready = false; }

    button.disabled = !ready;
  }

  function formOf(node) {
    var form = node && node.form;
    return form && form.matches('form[data-add-form]') ? form : null;
  }

  document.addEventListener('input', function (ev) {
    var form = formOf(ev.target);
    if (form) { sync(form); }
  });

  document.addEventListener('change', function (ev) {
    var form = formOf(ev.target);
    if (form) { sync(form); }
  });

  document.addEventListener('toxic-name-state', function (ev) {
    var form = formOf(ev.target);
    if (form) { sync(form); }
  });

  // the browser puts the values of a reloaded page back without an input
  // event, and the button came from the server disabled
  Array.prototype.forEach.call(
    document.querySelectorAll('form[data-add-form]'), sync);
})();
