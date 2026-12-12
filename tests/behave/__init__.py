# -*- coding: utf-8 -*-
# package with behave tests
#
# The browser lives in tests/browser.py now, because the suite of the new ui
# drives the same one. The names stay importable from here so the steps of
# this suite did not have to change.

from tests.browser import (  # noqa f401
    SeleniumBrowser,
    SeleniumBrowserException,
    take_screenshot
)
