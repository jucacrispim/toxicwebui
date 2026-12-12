/* The websocket that keeps the waterfall current.
 *
 * The master publishes an event per change, the connector consumes it and
 * the server forwards it here. This file is only the transport: what a row
 * looks like lives in waterfall.js.
 *
 * A socket that closes is not silent. The events of the gap are gone, so the
 * page reloads and the server rebuilds the table.
 */

(function () {
  'use strict';

  var table = document.querySelector('.waterfall');
  if (!table || !window.WebSocket || !table.dataset.streamUrl) { return; }

  var addBuildset = window.TOXIC.addBuildset;
  var patchBuild = window.TOXIC.patchBuild;
  var patchBuildset = window.TOXIC.patchBuildset;
  var patchStep = window.TOXIC.patchStep;
  if (!addBuildset || !patchBuild || !patchBuildset || !patchStep) {
    return;
  }

  function handle(data) {
    if (data.event_type === 'ready') { return; }
    if (data.event_type === 'buildset_added') { addBuildset(data); return; }
    if (data.event_type.indexOf('buildset_') === 0) {
      patchBuildset(data);
      return;
    }
    if (data.event_type.indexOf('step_') === 0) {
      patchStep(data);
      return;
    }
    patchBuild(data);
  }

  var everConnected = false;
  var leaving = false;
  var retry = 1000;

  function connect() {
    var scheme = location.protocol === 'https:' ? 'wss://' : 'ws://';
    var socket = new WebSocket(
      scheme + location.host + table.dataset.streamUrl);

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
