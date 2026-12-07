#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Copyright 2026 Juca Crispim <juca@poraodojuca.net>

# This file is part of toxicbuild.

# toxicbuild is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

# toxicbuild is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.

# You should have received a copy of the GNU Affero General Public License
# along with toxicbuild. If not, see <http://www.gnu.org/licenses/>.

"""Runs the jasmine suites in a headless chrome.

The specs are pages, so the runner serves the repository root and points the
browser at each ``SpecRunner.html``. Serving the root is what lets the page
reach ``toxicwebui/ui/static/js``: the sources live outside ``tests/``, and
a server started at ``tests/js`` cannot see them.

Two shapes of result are read, because the two suites carry different
bundles: the new one records ``window.__toxicResults`` in ``reporter.js``,
the old one has the ``jsApiReporter`` that jasmine 4 installs by itself.

    ./scripts/run_js_tests.py
    ./scripts/run_js_tests.py --suite tests/js/SpecRunner.html
"""

import argparse
import functools
import http.server
import socketserver
import sys
import threading
import time
from pathlib import Path

from selenium import webdriver

ROOT = Path(__file__).resolve().parents[1]

SUITES = ('tests/js-unit/SpecRunner.html', 'tests/js/SpecRunner.html')

POLL_INTERVAL = 0.5
TIMEOUT = 120

READ_RESULTS = """
var found = null;
if (window.__toxicResults) {
  found = window.__toxicResults;
} else if (window.jsApiReporter && window.jsApiReporter.finished) {
  found = {done: true, specs: window.jsApiReporter.specs()};
}
return found || null;
"""


class _Handler(http.server.SimpleHTTPRequestHandler):

    def log_message(self, *args):
        # one line per asset would bury the result of the run
        pass

    def handle_one_request(self):
        # the browser gives up on an asset as soon as the page moves on, and
        # the traceback of a closed socket is noise in the ci log
        # pylint: disable=attribute-defined-outside-init
        try:
            super().handle_one_request()
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


def _spec_name(spec):
    return spec.get('name') or spec.get('fullName') or '?'


def _spec_messages(spec):
    messages = spec.get('messages')
    if messages is None:
        messages = [failure.get('message', '')
                    for failure in spec.get('failedExpectations') or []]

    return [message for message in messages if message]


def _make_driver():
    options = webdriver.ChromeOptions()
    options.add_argument('--headless=new')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-gpu')
    options.add_argument('--window-size=1368,768')
    return webdriver.Chrome(options=options)


def _start_server():
    handler = functools.partial(_Handler, directory=str(ROOT))
    server = _Server(('127.0.0.1', 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def _read(driver, url, timeout):
    """Opens ``url`` and waits for the page to report."""

    driver.get(url)

    deadline = time.time() + timeout
    while time.time() < deadline:
        found = driver.execute_script(READ_RESULTS)
        if found and found.get('done'):
            return found
        time.sleep(POLL_INTERVAL)

    return None


def _report(suite, results):
    """Prints what happened and returns how many specs failed."""

    specs = results.get('specs') or []
    failed = [spec for spec in specs if spec.get('status') == 'failed']

    print('{}: {} specs, {} failed'.format(suite, len(specs), len(failed)))
    for spec in failed:
        print('  - {}'.format(_spec_name(spec)))
        for message in _spec_messages(spec):
            print('    {}'.format(message.splitlines()[0]))

    return len(failed)


def run(suites, timeout):
    """Runs every suite and returns the number of failed specs."""

    server = _start_server()
    base = 'http://127.0.0.1:{}'.format(server.server_address[1])
    failures = 0

    try:
        driver = _make_driver()
    except Exception:
        server.shutdown()
        raise

    try:
        for suite in suites:
            url = '{}/{}'.format(base, suite.lstrip('/'))
            results = _read(driver, url, timeout)
            if results is None:
                print('{}: no result after {}s'.format(suite, timeout))
                print('  the page never reported. Open it in a browser to '
                      'see what broke.')
                failures += 1
                continue

            failures += _report(suite, results)
    finally:
        driver.quit()
        server.shutdown()

    return failures


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='Run the jasmine suites in a headless chrome')
    parser.add_argument('--suite', action='append', help=(
        'a runner page, relative to the repository root. May be repeated. '
        'Defaults to every suite in SUITES.'))
    parser.add_argument('--timeout', type=int, default=TIMEOUT, help=(
        'seconds to wait for a suite to report. Defaults to {}.'.format(
            TIMEOUT)))
    args = parser.parse_args(argv)

    suites = args.suite or SUITES
    failures = run(suites, args.timeout)

    print('js specs: {} suite(s), {} failure(s)'.format(len(suites), failures))
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
