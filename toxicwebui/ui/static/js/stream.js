/* The websocket that keeps the waterfall current.
 *
 * The master publishes an event per change, the connector consumes it and
 * the server forwards it here. This file is only what each event means for
 * the table: what a row looks like lives in waterfall.js.
 *
 * A socket that closes is not silent. The events of the gap are gone, so the
 * page reloads and the server rebuilds the table.
 */

(function () {
  'use strict';

  // the url lives in the main element of the waterfall and not in the table:
  // a page with no buildset has no table, and that is the page that most
  // needs to hear about the first buildset. The class keeps the list of
  // repositories out, which carries the url of its own grid
  var holder = document.querySelector('.waterfall-main[data-stream-url]');
  if (!holder || !window.WebSocket) { return; }

  var streamUrl = holder.dataset.streamUrl;

  var addBuildset = window.TOXIC.addBuildset;
  var patchBuild = window.TOXIC.patchBuild;
  var patchBuildset = window.TOXIC.patchBuildset;
  var patchStep = window.TOXIC.patchStep;
  // without a table waterfall.js never runs, so these are missing on the
  // empty page and the server is the only one that can draw the columns
  var patchable = Boolean(addBuildset && patchBuild && patchBuildset &&
                          patchStep);

  function handle(data) {
    if (data.event_type === 'ready') { return; }

    if (!patchable) {
      // the first event of the repo is the moment to ask for the page again
      location.reload();
      return;
    }

    // build_cancelled of a running build carries the status the build still
    // had: the master only asks the slave to stop it, and the build_finished
    // that follows is what says cancelled. Painting it here undoes that
    // event when this one arrives after it
    if (data.event_type === 'build_cancelled' &&
        data.status !== 'cancelled') {
      return;
    }

    // by name and not by prefix: step_output_info starts with step_ and is
    // a chunk of a terminal, not a status. An event nobody here knows must
    // paint nothing
    if (data.event_type === 'buildset_added') { addBuildset(data); return; }
    if (data.event_type === 'buildset_started' ||
        data.event_type === 'buildset_finished') {
      patchBuildset(data);
      return;
    }
    if (data.event_type === 'step_started' ||
        data.event_type === 'step_finished') {
      patchStep(data);
      return;
    }
    if (data.event_type.indexOf('build_') === 0) { patchBuild(data); }
  }

  window.TOXIC.watchStream(streamUrl, handle);
})();
