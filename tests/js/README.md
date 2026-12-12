# Browser specs for the ui scripts

The specs run in the browser, with the jasmine bundle in `lib/`. There is no
build step and no node.

Run them without opening a browser:

```sh
./scripts/run_js_tests.py
```

To look at a failure yourself, serve the repository root and open the runner:

```sh
python3 -m http.server 8020
```

```text
http://127.0.0.1:8020/tests/js/SpecRunner.html
```

The root matters: the sources live in `toxicwebui/ui/static/js`, outside
`tests/`, so `helper.js` loads them from `/toxicwebui/ui/static`. A server
started at `tests/js` answers 404 for every one of them. It also has to be
`http`, not `file://`: each spec builds an iframe and loads the scripts into
it.

## How a spec page is built

`helper.js` gives each spec an iframe with its own document. The scripts
under `static/js` are IIFEs that read the document when they load, so reusing
the runner page would leak the nodes and the listeners of the previous spec.
`toxicPage({html, scripts})` writes the fixture, installs the stubs and then
loads the scripts in order.

`fetch` and `WebSocket` are stubs inside the iframe (`toxicFetch`,
`toxicSockets`), so the suite needs no backend. `toxicClipboard` exists
because `navigator.clipboard` is a getter and cannot be assigned.

## The suite

| file | covers |
|---|---|
| `ui.spec.js` | `formatDuration`, `epochOf`, `tr`, `icon`, `toast` |
| `theme.spec.js` | light/dark, `localStorage`, the settings switch |
| `repos.spec.js` | the repository filter |
| `waterfall.spec.js` | row, cells, square, gear, blocks, steps, duration, clock |
| `stream.spec.js` | socket, event routing, retry, reload |
| `actions.spec.js` | rerun, copy |
| `navigation.spec.js` | the shim: swap, history, guards, prefetch, back |
| `repos-stream.spec.js` | the account socket, the card repaint, retry, reload |

`reporter.js` writes the result of the run to `window.__toxicResults`, which
is what `run_js_tests.py` reads. jasmine 7 only installs the html reporter.

`tests/unit/ui/test_views.py` checks that every `<script src>` of
`SpecRunner.html` exists and that every `*.spec.js` is listed there, so a
renamed file fails the python suite instead of the browser.
