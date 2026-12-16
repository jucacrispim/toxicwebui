/* The filter of the list pages.
 *
 * The page arrives whole from the server, so filtering is a matter of
 * hiding the rows by name. No request and no state to keep.
 *
 * One delegated listener for the whole document, like actions.js: the
 * repositories and the slaves share the script, and a navigation through
 * the shim swaps the body without reloading it.
 */

(function () {
  'use strict';

  document.addEventListener('input', function (ev) {
    var filter = ev.target;
    if (!filter || !filter.matches || !filter.matches('[data-list-filter]')) {
      return;
    }

    var term = filter.value.trim().toLowerCase();
    document.querySelectorAll('[data-list-row]').forEach(function (row) {
      row.hidden = term !== '' && row.dataset.name.indexOf(term) < 0;
    });
  });
})();
