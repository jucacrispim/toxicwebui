# -*- coding: utf-8 -*-
# Steps of the management of the slaves.
#
# The name check and the danger zone are the ones the settings of a
# repository use: the same hint, the same details block with a form inside.

from behave import then, when
from selenium.webdriver.common.by import By

from tests.behave_ui import take_screenshot
from tests.behave_ui.steps.base_steps import find
from tests.behave_ui.steps.settings_steps import (DANGER, MARK_VALUE, mark)

MANAGE_PATH = 'settings/slaves'
MANAGE_TAB = 'ul.tabs a[href$="/settings/slaves"]'
ROW_ANY = '.slave-table-row[data-list-row]'
ROW = '.slave-table-row[data-list-row][data-name="{}"]'

ADD_LINK = '.page-tools a[href$="/slave/add"]'
# the form of the connection card, on the add page and on the settings of a
# slave. The delete of the danger zone is the other form of the page and has
# no field of its own
FORM = 'form[action^="/slave/"]:not([action$="/delete"])'
SAVE_BUTTON = FORM + ' button[type=submit]'
NAME = '#slave-name'
HOST = '#slave-host'
PORT = '#slave-port'
TOKEN = '#slave-token'
DELETE_BUTTON = '.danger-card form[action$="/delete"] button'


def manage_url(context):
    return context.ui_url + MANAGE_PATH


def row_css(name):
    return ROW.format(name.lower())


def row_of(browser, name):
    return browser.find_elements(By.CSS_SELECTOR, row_css(name))[0]


def fill(browser, css, value):
    """Types ``value`` in the field of ``css`` and reads it back."""

    field = browser.wait_element_become_present(find(browser, css), what=css)
    field.clear()
    field.send_keys(value)
    assert field.get_attribute('value') == value


def wait_form(browser):
    return browser.wait_element_become_present(find(browser, FORM), what=FORM)


@when('they click in the manage slaves tab')
@take_screenshot
def clicks_the_tab(context):
    browser = context.browser
    link = browser.wait_element_become_present(find(browser, MANAGE_TAB),
                                               what=MANAGE_TAB)
    browser.click_js(link)
    browser.wait_element_become_present(find(browser, ROW_ANY),
                                        what=ROW_ANY)


@when('they open the slaves management page')
@take_screenshot
def opens_management(context):
    browser = context.browser
    browser.get(manage_url(context))
    browser.wait_element_become_present(find(browser, ROW_ANY),
                                        what=ROW_ANY)


@then('they see the row of the slave "{name}"')
@take_screenshot
def sees_the_row(context, name):
    browser = context.browser
    css = row_css(name)
    row = browser.wait_element_become_present(find(browser, css), what=css)
    assert name in row.text


@when('they filter the slaves rows by "{term}"')
@take_screenshot
def filters_the_rows(context, term):
    fill(context.browser, '[data-list-filter]', term)


@then('the row of the slave "{name}" is hidden')
@take_screenshot
def row_is_hidden(context, name):
    browser = context.browser

    def fn():
        return not row_of(browser, name).is_displayed()

    browser.wait_until(fn, timeout=10)


@then('the row of the slave "{name}" is shown')
@take_screenshot
def row_is_shown(context, name):
    browser = context.browser

    def fn():
        return row_of(browser, name).is_displayed()

    browser.wait_until(fn, timeout=10)


@when('they click in the add slave button of the page')
@take_screenshot
def clicks_the_add_button(context):
    browser = context.browser
    link = browser.wait_element_become_present(find(browser, ADD_LINK),
                                               what=ADD_LINK)
    browser.click_js(link)
    wait_form(browser)


@when('they fill the new slave with the name "{name}"')
@take_screenshot
def fills_the_name(context, name):
    fill(context.browser, NAME, name)


@when('they fill the host "{host}" of the new slave')
@take_screenshot
def fills_the_host(context, host):
    fill(context.browser, HOST, host)


@when('they fill the port "{port}" of the new slave')
@take_screenshot
def fills_the_port(context, port):
    fill(context.browser, PORT, port)


@when('they fill the token "{token}" of the new slave')
@take_screenshot
def fills_the_token(context, token):
    fill(context.browser, TOKEN, token)


@when('they submit the form of the new slave')
@take_screenshot
def submits_the_form(context):
    browser = context.browser
    button = browser.wait_element_become_present(find(browser, SAVE_BUTTON),
                                                 what=SAVE_BUTTON)
    # the add is a post of a page and not of a row, so the browser follows
    # the redirect to the settings of the slave it created
    browser.click_js(button)


@then('they see the settings of the slave "{name}"')
@take_screenshot
def sees_the_settings(context, name):
    browser = context.browser
    wait_form(browser)

    head = browser.find_element(By.CSS_SELECTOR, '.page-head h1')
    assert head.text.strip() == name
    assert browser.find_element(
        By.CSS_SELECTOR, NAME).get_attribute('readonly') is not None
    assert browser.find_elements(By.CSS_SELECTOR, DANGER)


@when('they open the settings of the slave "{name}"')
@take_screenshot
def opens_the_settings(context, name):
    browser = context.browser
    css = row_css(name)
    row = browser.wait_element_become_present(find(browser, css), what=css)
    link = row.find_element(By.CSS_SELECTOR, 'a[href$="/{}"]'.format(name))
    browser.click_js(link)
    wait_form(browser)


@when('they change the port of the slave to "{port}"')
@take_screenshot
def changes_the_port(context, port):
    browser = context.browser
    fill(browser, PORT, port)
    mark(browser)
    button = browser.find_element(By.CSS_SELECTOR, SAVE_BUTTON)
    browser.click_js(button)

    # the save is a post of a page, so the mark goes away: the wait is what
    # tells the page that came back from the one that was there
    browser.wait_until(
        lambda: browser.execute_script(MARK_VALUE) is None, timeout=30)
    wait_form(browser)


@when('they reload the settings of the slave')
@take_screenshot
def reloads_the_settings(context):
    browser = context.browser
    browser.refresh()
    wait_form(browser)


@then('they see the port "{port}" of the slave')
@take_screenshot
def sees_the_port(context, port):
    browser = context.browser
    field = browser.wait_element_become_present(find(browser, PORT),
                                                what=PORT)
    assert field.get_attribute('value') == port


@when('they confirm the deletion of the slave')
@take_screenshot
def confirms_the_deletion(context):
    browser = context.browser
    button = browser.wait_element_become_present(find(browser, DELETE_BUTTON),
                                                 what=DELETE_BUTTON)
    browser.click_js(button)


@then('they are back in the slaves management page')
@take_screenshot
def back_in_the_management(context):
    browser = context.browser
    browser.wait_element_become_present(find(browser, ROW_ANY),
                                        what=ROW_ANY)
    assert MANAGE_PATH in browser.current_url


@then('the row of the slave "{name}" is not there')
@take_screenshot
def row_is_gone(context, name):
    browser = context.browser

    def fn():
        return not browser.find_elements(By.CSS_SELECTOR, row_css(name))

    browser.wait_until(fn, timeout=30)
