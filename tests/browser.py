# -*- coding: utf-8 -*-
# The selenium browser both ui suites drive.
#
# The login form is the one thing the two uis do not share, so its ids are
# class attributes here and a suite subclasses this to change them. Every
# wait lives here because it is the same polling in both suites.

import os
import time
from selenium.webdriver.common.by import By
from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException
)
from selenium.webdriver.common.action_chains import ActionChains
import undetected_chromedriver as uc
from undetected_chromedriver import ChromeOptions as UcChromeOptions
from datetime import datetime


class SeleniumBrowserException(Exception):
    pass


class SeleniumBrowser(uc.Chrome):

    # the ids of the login form of the old ui. The new one names them in a
    # subclass
    username_id = 'inputUsername'
    password_id = 'inputPassword'
    login_button_css = '#btn-login'

    def __init__(self, *args, **kwargs):
        # the options have to be the ones of undetected_chromedriver: its
        # Chrome keeps an empty set of its own when it gets none, and it is
        # its options that write the prefs to the profile before the browser
        # starts
        options = UcChromeOptions()
        options.add_argument('--start-maximized')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--window-size=1920,1080')
        # Chrome offers to save the password after the login, and the bubble
        # sits over the page taking the clicks that were meant for the menu
        options.add_argument('--password-store=basic')
        options.add_experimental_option('prefs', {
            'credentials_enable_service': False,
            'profile.password_manager_enabled': False,
            'profile.password_manager_leak_detection': False,
        })
        # Let undetected_chromedriver auto-detect the installed Chrome version
        # unless CHROME_VERSION is explicitly set (e.g. on CI). We pass the
        # major version so undetected_chromedriver fetches a compatible
        # chromedriver instead of the latest one (which may not match the
        # installed browser).
        version_main = os.environ.get('CHROME_VERSION')
        if not version_main:
            version_main = self._get_chrome_major_version()
        if version_main:
            kwargs['version_main'] = int(version_main)
        super().__init__(*args, options=options, **kwargs)
        # self.maximize_window()
        self.implicitly_wait(10)
        # chromedriver waits 300 seconds for a navigation by default, so a
        # click that never navigates looks like a hung suite. 30 is enough
        # for a page of this size and fails saying it was the load
        self.set_page_load_timeout(30)
        # a navigation that never finishes hangs the step for the 300s of
        # the driver default, with nothing printed in between
        self.set_page_load_timeout(30)

    def _get_chrome_major_version(self):
        """Detects the major version of the installed Chrome/Chromium.

        :returns: A string with the major version (e.g. '151') or None
          if it can't be detected."""
        try:
            import shutil
            import subprocess
            exe = None
            for name in ['google-chrome', 'google-chrome-stable', 'chromium',
                         'chromium-browser', 'chrome']:
                exe = shutil.which(name)
                if exe:
                    break
            if not exe:
                return None
            output = subprocess.check_output([exe, '--version']).decode()
            # e.g. 'Google Chrome 151.0.7922.173 ...' or
            # 'Chromium 151.0.7922.173 ...'
            for part in output.split():
                if part[0].isdigit():
                    return part.split('.')[0]
        except Exception:
            pass
        return None

    def click(self, element):
        """Clicks in a element using ActionChains.

        :param element: Um elemento para clicar."""

        action = ActionChains(self).click(element)
        action.perform()

    def _get_screenshot_filename(self):
        ts = str(int(time.time()))
        dt = datetime.utcnow().strftime('%Y/%m/%d')
        fname = '{}.png'.format(ts)
        return dt, fname

    def save_screenshot(self):
        path, fname = self._get_screenshot_filename()
        path = os.path.join('artifacts', path)
        os.makedirs(path, exist_ok=True)
        self.get_screenshot_as_file(os.path.join(path, fname))

    def wait_text_become_present(self, text, timeout=30):
        """Waits until a text is present in the page source.

        :param text: The text that should be present in the page.
        :param timeout: timeout in seconds for the operation."""

        r = int(timeout * 10)

        for index in range(r):
            time.sleep(0.1)
            if text in self.page_source:
                return True

        raise SeleniumBrowserException(
            'text %s not present after %s seconds' % (text, timeout))

    def wait_text_vanishes(self, text, timeout=30):
        """Waits until a text is not present anyomore in the page source.

        :param text: The text that should be present in the page.
        :param timeout: timeout in seconds for the operation."""

        r = int(timeout * 10)

        for index in range(r):
            time.sleep(0.1)
            if text not in self.page_source:
                return True

        raise SeleniumBrowserException(
            'text %s did not vanish after %s seconds' % (text, timeout))

    def do_login(self, url, username, passwd):
        """Do login in the web interface.

        :param url: Login page url.
        :param username: Username for login.
        :param passwd: Password for login."""

        self.get(url)
        username_input = self.find_element(By.ID, self.username_id)
        username_input.send_keys(username)

        passwd_input = self.find_element(By.ID, self.password_id)
        passwd_input.send_keys(passwd)
        btn = self.find_element(By.CSS_SELECTOR, self.login_button_css)
        # a coordinate click lands on whatever is stacked over the button,
        # and Chrome drops the autofill list over it as soon as the username
        # is typed
        self.click_js(btn)

    def click_js(self, element):
        """Clicks the element itself, not the point where it is.

        ActionChains dispatches the click at the coordinates of the element,
        so anything stacked on that point takes it without an error. The
        event here goes straight to the element.

        :param element: The element to click."""

        self.execute_script('arguments[0].click();', element)

    def click_link(self, link_text):
        """Clicks in  link indicated by link_text"""

        self.click(self.find_element(By.PARTIAL_LINK_TEXT, link_text))

    @property
    def is_logged(self):
        """True if the browser is already logged in the web interface."""

        try:
            self.implicitly_wait(0)
            self.find_element(By.ID, self.password_id)
            is_logged = False
        except NoSuchElementException:
            is_logged = True
        finally:
            self.implicitly_wait(10)

        return is_logged

    def wait_element_become_visible(self, el, timeout=10):
        """Waits until an element become visible.

        :param el: A page element
        :param timeout: Timeout for the operation."""

        deadline = time.time() + timeout

        while time.time() < deadline:
            if el.is_displayed():
                return True
            time.sleep(0.1)

        raise SeleniumBrowserException(
            'The element %s not visible after %s seconds' % (el, timeout))

    def wait_element_become_hidden(self, el, timeout=10):
        """Waits until an element become hidden.

        :param el: A page element
        :param timeout: Timeout for the operation."""

        deadline = time.time() + timeout

        while time.time() < deadline:
            if not el.is_displayed():
                return True
            time.sleep(0.1)

        raise SeleniumBrowserException(
            'The element %s not hidden after %s seconds' % (el, timeout))

    def wait_element_become_present(self, fn, timeout=10, check_display=True,
                                    what=None):
        """Waits until an element is present in the DOM.

        :param fn: A function that should return an element. If no return value
          tries again until timeout is reached.
        :param timeout: Timeout for the operation.
        :param check_display: Checks if the element is displayed before
          returning it.
        :param what: The selector, so the error says which element was
          missing.
        """

        deadline = time.time() + timeout
        # a find that misses waits the whole implicit wait before returning
        # nothing, so the loop would take minutes to give up on a selector
        # that never matches. Zeroed here and restored in the finally
        self.implicitly_wait(0)
        try:
            while time.time() < deadline:
                try:
                    el = fn()
                    if check_display:
                        el = el if el.is_displayed() else None
                except Exception:
                    el = None

                if el:
                    return el
                time.sleep(0.1)
        finally:
            self.implicitly_wait(10)

        missing = ' {}'.format(what) if what else ''
        raise SeleniumBrowserException(
            'The element{} was not found after {} seconds'.format(
                missing, timeout))

    def wait_element_be_removed(self, fn, timeout=10):
        """Waits until an element is not present in the DOM anymore.

        :param fn: A function that should return an element. If return value
          is true, tries again until timeout is reached.
        :param timeout: Timeout for the operation."""

        deadline = time.time() + timeout
        self.implicitly_wait(0)
        try:
            while time.time() < deadline:
                try:
                    el = fn()
                except Exception:
                    el = True

                if not el:
                    return el
                time.sleep(0.1)
        finally:
            self.implicitly_wait(10)

        raise SeleniumBrowserException(
            'The element was not removed after %s seconds' % timeout)

    def wait_until(self, fn, timeout=30):
        """Waits until ``fn`` returns a truthy value.

        The page is not reloaded, so this covers what the stream changes in
        the document: a row that arrives, a block that changes colour.

        :param fn: A callable which returns a truthy value when done.
        :param timeout: Timeout for the operation.
        """

        deadline = time.time() + timeout
        # a find that misses waits the whole implicit wait before returning
        # nothing, so 10 seconds of timeout would cost minutes. Zeroed here
        # and restored in the finally, because the steps rely on it
        self.implicitly_wait(0)
        try:
            while time.time() < deadline:
                try:
                    if fn():
                        return True
                except Exception:
                    pass

                time.sleep(0.1)
        finally:
            self.implicitly_wait(10)

        raise SeleniumBrowserException(
            'The condition was not met after %s seconds' % timeout)

    def refresh_until(self, fn, timeout=10):
        """Reloads a page until ``fn`` returns True.

        :param fn: A callable which returns a boolean.
        :param timeout: Timeout for the operation."""

        for index in range(timeout):
            self.refresh()
            time.sleep(1)
            try:
                r = fn()
            except Exception:
                r = False

            if r:
                return r

    def click_and_retry_on_stale(self, fn, retry=True):
        """Clicks in an element and it again in case of
        StaleElementReferenceException error.
        """

        el = self.wait_element_become_present(fn)
        try:
            el.click()
        except StaleElementReferenceException:
            el = self.click_and_retry_on_stale(fn, retry=False)

        return el


def take_screenshot(fn):

    def wrapper(context, *args, **kwargs):
        try:
            r = fn(context, *args, **kwargs)
        except Exception as e:
            browser = context.browser
            browser.save_screenshot()
            raise e

        return r

    return wrapper
