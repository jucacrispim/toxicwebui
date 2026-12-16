# -*- coding: utf-8 -*-
# Steps of the management of the repositories.
#
# The enabled switch of a row saves on its own, so the scenario that checks
# it marks the window before the click: a navigation throws the mark away.

from behave import then, when
from selenium.webdriver.common.by import By

from tests.behave_ui import take_screenshot
from tests.behave_ui.steps.base_steps import find
from tests.behave_ui.steps.settings_steps import mark

MANAGE_PATH = 'settings/repositories'
MANAGE_LINK = '.page-tools a[href$="/settings/repositories"]'
ROW_ANY = '.repo-row[data-repo-card]'
ROW = '.repo-row[data-repo-card][data-name="{}"]'.format('repo-bla')
ENABLED_BOX = 'input[name=enabled]'
COUNT_ENABLED = '[data-count-enabled]'

IMPORT_MENU = 'details.importmenu'
OUTSIDE = '.page-head h1'


def manage_url(context):
    return context.ui_url + MANAGE_PATH


def row_of(browser):
    return browser.find_elements(By.CSS_SELECTOR, ROW)[0]


def _set_switch(context, on):
    """Puts the switch of the row in ``on``, clicking only when needed.

    The box saves the moment it changes, so a click that took it to the
    state it is already in sends nothing and leaves the scenario waiting for
    an answer that is not coming.
    """

    browser = context.browser
    css = ROW + ' ' + ENABLED_BOX
    # the input is one transparent pixel behind the track of the switch, so
    # it is read without asking for a displayed element
    box = browser.wait_element_become_present(find(browser, css),
                                              check_display=False, what=css)
    if box.is_selected() == on:
        return

    mark(browser)
    browser.click_js(box)


@when('they click in the manage button of the page')
@take_screenshot
def clicks_the_manage_button(context):
    browser = context.browser
    link = browser.wait_element_become_present(find(browser, MANAGE_LINK),
                                               what=MANAGE_LINK)
    browser.click_js(link)
    browser.wait_element_become_present(find(browser, ROW_ANY),
                                        what=ROW_ANY)


@when('they open the management page')
@take_screenshot
def opens_management(context):
    browser = context.browser
    browser.get(manage_url(context))
    browser.wait_element_become_present(find(browser, ROW_ANY),
                                        what=ROW_ANY)


@when('they reload the management page')
@take_screenshot
def reloads_management(context):
    browser = context.browser
    browser.refresh()
    browser.wait_element_become_present(find(browser, ROW_ANY),
                                        what=ROW_ANY)


@then('they see the row of the repository')
@take_screenshot
def sees_the_row(context):
    browser = context.browser
    row = browser.wait_element_become_present(find(browser, ROW), what=ROW)
    assert 'repo-bla' in row.text


@when('they filter the management rows by "{term}"')
@take_screenshot
def filters_the_rows(context, term):
    browser = context.browser
    field = browser.wait_element_become_present(
        find(browser, '[data-repo-filter]'), what='[data-repo-filter]')
    field.clear()
    field.send_keys(term)


@then('the row of the repository is hidden')
@take_screenshot
def row_is_hidden(context):
    browser = context.browser

    def fn():
        return not row_of(browser).is_displayed()

    browser.wait_until(fn, timeout=10)


@then('the row of the repository is shown')
@take_screenshot
def row_is_shown(context):
    browser = context.browser

    def fn():
        return row_of(browser).is_displayed()

    browser.wait_until(fn, timeout=10)


@when('they open the import menu')
@take_screenshot
def opens_the_import_menu(context):
    browser = context.browser
    menu = browser.wait_element_become_present(find(browser, IMPORT_MENU),
                                               what=IMPORT_MENU)
    # a summary toggles, and a run that failed left the menu open, so the
    # next one would close it instead of opening
    if menu.get_attribute('open') is None:
        browser.click_js(menu.find_element(By.CSS_SELECTOR, 'summary'))

    browser.wait_until(lambda: menu.get_attribute('open') is not None,
                       timeout=10)


@then('the import menu is open')
@take_screenshot
def import_menu_is_open(context):
    browser = context.browser
    menu = browser.wait_element_become_present(find(browser, IMPORT_MENU),
                                               what=IMPORT_MENU)
    assert menu.get_attribute('open') is not None


@when('they click outside the import menu')
@take_screenshot
def clicks_outside_the_import_menu(context):
    browser = context.browser
    # the heading is outside of the menu and far from the panel it drops
    outside = browser.wait_element_become_present(find(browser, OUTSIDE),
                                                  what=OUTSIDE)
    browser.click_js(outside)


@then('the import menu is closed')
@take_screenshot
def import_menu_is_closed(context):
    browser = context.browser
    menu = browser.wait_element_become_present(find(browser, IMPORT_MENU),
                                               check_display=False,
                                               what=IMPORT_MENU)
    browser.wait_until(lambda: menu.get_attribute('open') is None,
                       timeout=10)


@when('they turn the repository off in the management page')
@take_screenshot
def turns_off(context):
    _set_switch(context, False)


@when('they turn the repository on in the management page')
@take_screenshot
def turns_on(context):
    _set_switch(context, True)


@then('the row of the repository is marked as disabled')
@take_screenshot
def row_is_disabled(context):
    browser = context.browser

    def fn():
        return 'is-disabled' in (row_of(browser).get_attribute('class') or '')

    browser.wait_until(fn, timeout=30)


@then('the row of the repository is enabled')
@take_screenshot
def row_is_enabled(context):
    browser = context.browser

    def fn():
        return 'is-disabled' not in (row_of(browser).get_attribute('class')
                                     or '')

    browser.wait_until(fn, timeout=30)


@then('the count of enabled repositories is "{value}"')
@take_screenshot
def enabled_count_is(context, value):
    browser = context.browser

    def fn():
        node = browser.find_elements(By.CSS_SELECTOR, COUNT_ENABLED)
        return bool(node) and node[0].text.strip() == value

    browser.wait_until(fn, timeout=30)

    assert browser.find_elements(
        By.CSS_SELECTOR, COUNT_ENABLED)[0].text.strip() == value
