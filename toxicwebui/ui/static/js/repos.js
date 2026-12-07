/* The filter of the repository list.
 *
 * The page arrives whole from the server, so filtering is a matter of
 * hiding cards by name. No request and no state to keep.
 */

(function () {
  'use strict';

  var filter = document.querySelector('[data-repo-filter]');
  if (!filter) { return; }

  filter.addEventListener('input', function () {
    var term = filter.value.trim().toLowerCase();
    document.querySelectorAll('[data-repo-card]').forEach(function (card) {
      card.hidden = term !== '' && card.dataset.name.indexOf(term) < 0;
    });
  });
})();
