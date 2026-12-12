# -*- coding: utf-8 -*-
# Steps shared by every feature of the new ui suite.
#
# The selectors are the ones the templates already have. An id or a class
# added only for a test would be one more thing to keep in sync with the
# css.

from behave import given, then, when
from selenium.webdriver.common.by import By

from tests.behave_ui import SeleniumBrowserException, take_screenshot

# the repository every feature works with, created by environment.py
REPO_URL = 'someguy/repo-bla'
USER = 'someguy'
PASSWORD = '123'


def repo_waterfall_url(context):
    return context.ui_url + REPO_URL + '/waterfall'


def find(browser, css, index=None):
    """Returns a callable that finds one element, for the waits."""

    def fn():
        found = browser.find_elements(By.CSS_SELECTOR, css)
        if index is None:
            return found[0] if found else None
        try:
            return found[index]
        except IndexError:
            return None

    return fn


def sign_in(browser, url, username, password):
    """Fills the form and submits it, without checking the outcome.

    A wrong password and a right one take the same path here, so the
    scenario that expects the error message can use it too. The values are
    read back before the submit, otherwise a field that took nothing looks
    like a server that refused the login.
    """

    browser.get(url)
    field = browser.wait_element_become_present(
        find(browser, '#{}'.format(browser.username_id)),
        what='#{}'.format(browser.username_id))
    field.clear()
    field.send_keys(username)
    assert field.get_attribute('value') == username

    field = browser.wait_element_become_present(
        find(browser, '#{}'.format(browser.password_id)),
        what='#{}'.format(browser.password_id))
    field.clear()
    field.send_keys(password)
    assert field.get_attribute('value') == password

    browser.click_js(browser.find_element(
        By.CSS_SELECTOR, browser.login_button_css))


@given('the user is not logged in')
def not_logged_in(context):
    browser = context.browser
    browser.get(context.ui_url)
    # the cookies go before the login page is loaded, otherwise the dom left
    # in the document is the one of the list
    browser.delete_all_cookies()
    browser.get(context.ui_url.rstrip('/') + '/login')


@given('the user is logged in the web interface')
@take_screenshot
def logged_in_webui(context):
    browser = context.browser
    url = context.ui_url + 'login'
    browser.get(url)

    if not browser.is_logged:
        browser.do_login(url, USER, PASSWORD)

    el = browser.wait_element_become_present(find(browser, '.repo-card'))
    assert el


@when('they open the waterfall of the repository')
@take_screenshot
def opens_waterfall(context):
    context.browser.get(repo_waterfall_url(context))


@when('they sign in with their account')
@take_screenshot
def signs_in(context):
    sign_in(context.browser, context.ui_url + 'login', USER, PASSWORD)


@when('they sign in with a wrong password')
@take_screenshot
def signs_in_with_a_wrong_password(context):
    sign_in(context.browser, context.ui_url + 'login', USER,
            'not-the-password')


@when('they sign out')
@take_screenshot
def signs_out(context):
    browser = context.browser
    # both clicks go straight to the element: the panel drops over the sheet
    # and anything stacked on the point takes a click by coordinates
    menu = browser.wait_element_become_present(
        find(browser, 'details.usermenu'))
    # a summary toggles, and a run that failed left the panel open, so the
    # next one would close it instead of opening
    if menu.get_attribute('open') is None:
        browser.click_js(menu.find_element(By.CSS_SELECTOR, 'summary'))

    browser.wait_until(lambda: menu.get_attribute('open') is not None,
                       timeout=10)
    # url_for builds an absolute url, so the href starts with the host and
    # the port of the run
    browser.click_js(browser.wait_element_become_present(
        find(browser, '.usermenu-panel a[href$="/logout"]')))


@then('they see the sign in page')
@take_screenshot
def sees_sign_in_page(context):
    browser = context.browser
    el = browser.wait_element_become_present(
        find(browser, '#{}'.format(browser.username_id)))
    assert el


@then('they see the invalid credentials message')
@take_screenshot
def sees_invalid_credentials(context):
    browser = context.browser
    el = browser.wait_element_become_present(find(browser, '.alert-error'))
    assert el


@then('they see the list of repositories')
@take_screenshot
def sees_list_of_repositories(context):
    browser = context.browser
    try:
        el = browser.wait_element_become_present(find(browser, '.repo-card'),
                                                 what='.repo-card')
    except SeleniumBrowserException:
        # a form that was never submitted and a password the master refused
        # look the same from here, and the url tells them apart
        if '/login' in browser.current_url:
            raise AssertionError('the sign in did not happen, still at {}'
                                 .format(browser.current_url))
        raise
    assert el


@then('they see the "{msg}" message')
@take_screenshot
def sees_message(context, msg):
    browser = context.browser
    is_present = browser.wait_text_become_present(msg)
    assert is_present
