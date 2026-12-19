# -*- coding: utf-8 -*-
# package with the behave tests of the ui

from tests.browser import SeleniumBrowser, SeleniumBrowserException  # noqa
from tests.browser import take_screenshot  # noqa


class UiBrowser(SeleniumBrowser):

    """The browser of the new ui.

    The login form changed with the rewrite, so the ids come from the
    template of the new ui. Nothing else differs: the waits are the same.
    """

    username_id = 'username_or_email'
    password_id = 'password'
    login_button_css = 'button[type="submit"]'
