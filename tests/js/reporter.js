/* Records the run for whoever is driving the page.
 *
 * The runner is a page, so the result has to live somewhere a script can
 * read it. jasmine 7 does not add a js api reporter of its own, only the
 * html one, so this file adds a small one that writes to window.
 *
 * run_js_tests.py polls window.__toxicResults until done is true.
 */

(function () {
  'use strict';

  var results = { done: false, overall: null, specs: [] };
  window.__toxicResults = results;

  jasmine.getEnv().addReporter({
    specDone: function (result) {
      results.specs.push({
        name: result.fullName,
        status: result.status,
        messages: (result.failedExpectations || []).map(function (failure) {
          return failure.message;
        })
      });
    },

    jasmineDone: function (result) {
      results.overall = result.overallStatus;
      results.done = true;
    }
  });
})();
