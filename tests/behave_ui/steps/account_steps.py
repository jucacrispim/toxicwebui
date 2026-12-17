# -*- coding: utf-8 -*-
# Steps of the settings of the interface and of the account.
#
# The tabs are the ones of the management pages: the ui settings and the
# user settings are linked from every one of them, so a scenario reaches
# them from anywhere.

from behave import then, when
from selenium.webdriver.common.by import By
from selenium.webdriver.support.select import Select

from tests.behave_ui import take_screenshot
from tests.behave_ui.steps.base_steps import USER, find

UI_PATH = 'settings/ui'
USER_PATH = 'settings/user'

UI_TAB = 'ul.tabs a[href$="/settings/ui"]'
USER_TAB = 'ul.tabs a[href$="/settings/user"]'

INTERFACE_FORM = 'form[action$="/settings/ui"]'
LOCALE = '#locale'
THEME_SWITCH = '[data-theme-switch]'

PASSWORD_FORM = 'form[action$="/settings/user"]'
CURRENT_PASSWORD = '#current-password'
NEW_PASSWORD = '#new-password'
CONFIRM_PASSWORD = '#confirm-password'

ACCOUNT_CARD = '.card dl.kv'

THEME = 'return document.documentElement.dataset.theme || "";'


def _open(context, path, what):
    browser = context.browser
    browser.get(context.ui_url + path)
    browser.wait_element_become_present(find(browser, what), what=what)


def _click_tab(context, css, what):
    """Clicks the tab and waits for the page it opens, without navigating.

    A ``browser.get`` here would pass even with a broken tab.
    """

    browser = context.browser
    link = browser.wait_element_become_present(find(browser, css), what=css)
    browser.click_js(link)
    browser.wait_element_become_present(find(browser, what), what=what)


def _fill(browser, css, value):
    field = browser.wait_element_become_present(find(browser, css), what=css)
    field.clear()
    field.send_keys(value)
    assert field.get_attribute('value') == value


@when('they click in the ui settings tab')
@take_screenshot
def clicks_the_ui_tab(context):
    _click_tab(context, UI_TAB, LOCALE)


@when('they click in the user settings tab')
@take_screenshot
def clicks_the_user_tab(context):
    _click_tab(context, USER_TAB, PASSWORD_FORM)


@when('they open the ui settings page')
@take_screenshot
def opens_ui_settings(context):
    _open(context, UI_PATH, INTERFACE_FORM)


@when('they open the user settings page')
@take_screenshot
def opens_user_settings(context):
    _open(context, USER_PATH, PASSWORD_FORM)


@then('they see the ui settings page')
@take_screenshot
def sees_ui_settings(context):
    browser = context.browser
    browser.wait_element_become_present(find(browser, LOCALE), what=LOCALE)
    assert browser.find_elements(By.CSS_SELECTOR, THEME_SWITCH)


@when('they choose the language "{code}"')
@take_screenshot
def chooses_the_language(context, code):
    browser = context.browser
    field = browser.wait_element_become_present(find(browser, LOCALE),
                                                what=LOCALE)
    Select(field).select_by_value(code)


@when('they save the ui settings')
@take_screenshot
def saves_ui_settings(context):
    browser = context.browser
    css = INTERFACE_FORM + ' button[type=submit]'
    button = browser.wait_element_become_present(find(browser, css),
                                                 what=css)
    browser.click_js(button)


@then('the settings page says "{title}"')
@take_screenshot
def page_title_is(context, title):
    browser = context.browser

    def fn():
        found = browser.find_elements(By.CSS_SELECTOR, '.page-head h1')
        return bool(found) and found[0].text.strip() == title

    browser.wait_until(fn, timeout=30)


@when('they turn the dark theme switch on')
@take_screenshot
def turns_theme_on(context):
    _set_theme(context, True)


@when('they turn the dark theme switch off')
@take_screenshot
def turns_theme_off(context):
    _set_theme(context, False)


def _set_theme(context, on):
    """Clicks the switch only when it is in the other state.

    The box is hidden behind the track of the switch and it moves the theme
    the moment it changes, so a click that took it to where it already is
    would be a click that changes nothing.
    """

    browser = context.browser
    box = browser.wait_element_become_present(find(browser, THEME_SWITCH),
                                              check_display=False,
                                              what=THEME_SWITCH)
    if box.is_selected() == on:
        return

    browser.click_js(box)


@then('the theme of the page is "{theme}"')
@take_screenshot
def theme_is(context, theme):
    browser = context.browser
    browser.wait_until(
        lambda: browser.execute_script(THEME) == theme, timeout=10)


@then('they see the account of the user')
@take_screenshot
def sees_the_account(context):
    browser = context.browser
    card = browser.wait_element_become_present(find(browser, ACCOUNT_CARD),
                                               what=ACCOUNT_CARD)
    assert USER in card.text
    assert '{}@'.format(USER) in card.text


@when('they fill the password change with "{current}", "{new}", "{confirm}"')
@take_screenshot
def fills_the_password(context, current, new, confirm):
    browser = context.browser
    _fill(browser, CURRENT_PASSWORD, current)
    _fill(browser, NEW_PASSWORD, new)
    _fill(browser, CONFIRM_PASSWORD, confirm)


@when('they submit the password change')
@take_screenshot
def submits_the_password(context):
    browser = context.browser
    css = PASSWORD_FORM + ' button[type=submit]'
    button = browser.wait_element_become_present(find(browser, css),
                                                 what=css)
    browser.click_js(button)
