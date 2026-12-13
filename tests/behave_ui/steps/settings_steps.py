# -*- coding: utf-8 -*-
# Steps of the settings of a repository.
#
# The page saves every form with fetch and paints the answer in the same
# document, so a step that must not reload marks the window before the
# click: a navigation throws the mark away.

from behave import then, when
from selenium.webdriver.common.by import By

from tests.functional import REPO_DIR
from tests.behave_ui import take_screenshot
from tests.behave_ui.steps.base_steps import find, REPO_URL
from tests.behave_ui.steps.waterfall_steps import ROWS

GENERAL = 'form[data-remote="general"]'
NAME = '#repo-name'
URL_FIELD = '#repo-url'
SWITCH = '#repo-enabled'
DISABLED_LABEL = '[data-disabled-label]'
SETTINGS_LINK = '.page-tools a[href$="/settings"]'

ADVANCED = 'details.advanced-card'
BRANCHES = '#branches-list'
BRANCH_CHIP = '#branches-list [data-branch="{}"]'
ADD_BRANCH = 'form[data-remote="branch-add"]'

ENVVAR_ROW = '#envvars-list [data-envvar="{}"]'
ADD_ENVVAR = 'form[data-remote="envvar-add"]'

ADD_FORM = 'form[action="/repository/add"]'
ADD_LINK = 'a[href="/repository/add"]'
NAME_HINT = '[data-name-hint]'

DANGER = '.danger-card details.confirm'
DELETE_BUTTON = '.danger-card form[data-remote="delete"] button'

GRID = '.repo-grid'

# the repository one scenario adds and the next one deletes
NEW_NAME = 'repo-added'
NEW_URL = 'someguy/{}'.format(NEW_NAME)
NEW_CARD = '.repo-card[data-name="{}"]'.format(NEW_NAME)

# set on the window before an action that must not reload the page
MARK = 'window.__toxicMark = "kept";'
MARK_VALUE = 'return window.__toxicMark;'


def settings_url(context, full_name=None):
    return context.ui_url + (full_name or REPO_URL) + '/settings'


def present(browser, css):
    return bool(browser.find_elements(By.CSS_SELECTOR, css))


def branch(browser, name):
    found = browser.find_elements(By.CSS_SELECTOR, BRANCH_CHIP.format(name))
    return found[0] if found else None


def disabled_label(browser):
    """Returns the label of the head when it is on the screen."""

    found = browser.find_elements(By.CSS_SELECTOR, DISABLED_LABEL)
    return found[0] if found and found[0].is_displayed() else None


def name_state(browser):
    """Returns ``ok``, ``bad`` or ``None`` for the hint under the name.

    The two messages carry the word ``available``, so the class the script
    paints is what tells them apart. A hint that is not on the screen means
    the answer did not arrive yet.
    """

    found = browser.find_elements(By.CSS_SELECTOR, NAME_HINT)
    if not found or not found[0].is_displayed():
        return None

    classes = found[0].get_attribute('class') or ''
    if 'is-ok' in classes:
        return 'ok'
    if 'is-bad' in classes:
        return 'bad'
    return None


def mark(browser):
    browser.execute_script(MARK)


def submit_of(browser, form):
    """Clicks the button of ``form``, which is the form and not a point."""

    browser.click_js(form.find_element(By.CSS_SELECTOR,
                                       'button[type=submit]'))


@when('they click in the settings button of the page')
@take_screenshot
def clicks_settings(context):
    browser = context.browser
    link = browser.wait_element_become_present(find(browser, SETTINGS_LINK),
                                               what=SETTINGS_LINK)
    # the default action of the click is what navigates, so it goes straight
    # to the element and not to the point where it is
    browser.click_js(link)
    browser.wait_element_become_present(find(browser, GENERAL), what=GENERAL)


@when('they open the settings of the repository')
@take_screenshot
def opens_settings(context):
    browser = context.browser
    browser.get(settings_url(context))
    browser.wait_element_become_present(find(browser, GENERAL), what=GENERAL)


@when('they open the settings of the new repository')
@take_screenshot
def opens_new_settings(context):
    browser = context.browser
    browser.get(settings_url(context, NEW_URL))
    browser.wait_element_become_present(find(browser, GENERAL), what=GENERAL)


@when('they reload the page')
@take_screenshot
def reloads_the_page(context):
    browser = context.browser
    browser.refresh()
    browser.wait_element_become_present(find(browser, GENERAL), what=GENERAL)


@then('they see the settings of the repository')
@take_screenshot
def sees_settings(context):
    browser = context.browser
    name = browser.wait_element_become_present(find(browser, NAME), what=NAME)
    assert name.get_attribute('value') == 'repo-bla'
    # a repository is read by its name, and the urls of the other pages
    # carry it
    assert name.get_attribute('readonly') is not None

    url = browser.find_element(By.CSS_SELECTOR, URL_FIELD)
    assert url.get_attribute('value')

    assert present(browser, ADVANCED)
    assert present(browser, DANGER)


@then('they see the settings of the new repository')
@take_screenshot
def sees_new_settings(context):
    browser = context.browser
    name = browser.wait_element_become_present(find(browser, NAME), what=NAME)
    assert name.get_attribute('value') == NEW_NAME
    assert name.get_attribute('readonly') is not None

    head = browser.find_element(By.CSS_SELECTOR, '.page-head h1')
    assert head.text.strip() == NEW_NAME


@then('the advanced card is closed')
@take_screenshot
def advanced_is_closed(context):
    browser = context.browser
    card = browser.wait_element_become_present(find(browser, ADVANCED),
                                               what=ADVANCED)
    assert card.get_attribute('open') is None
    assert present(browser, ADVANCED + ' .advanced-caret')


@when('they open the advanced card')
@take_screenshot
def opens_advanced(context):
    browser = context.browser
    card = browser.wait_element_become_present(find(browser, ADVANCED),
                                               what=ADVANCED)
    # a summary toggles, and a run that failed left the card open, so the
    # next one would close it instead of opening
    if card.get_attribute('open') is None:
        browser.click_js(card.find_element(By.CSS_SELECTOR, '.card-head'))

    browser.wait_until(lambda: card.get_attribute('open') is not None,
                       timeout=10)


@then('they see the branches of the repository')
@take_screenshot
def sees_branches(context):
    browser = context.browser
    browser.wait_element_become_present(find(browser, BRANCHES),
                                        what=BRANCHES)
    # the branch the environment gives the repository
    browser.wait_element_become_present(find(browser, BRANCH_CHIP.format(
        'master')), what=BRANCH_CHIP.format('master'))


@when('they add the branch "{name}"')
@take_screenshot
def adds_the_branch(context, name):
    browser = context.browser
    wanted = find(browser, ADD_BRANCH)
    form = browser.wait_element_become_present(wanted, what=ADD_BRANCH)

    field = form.find_element(By.CSS_SELECTOR, '[name=branch]')
    field.clear()
    field.send_keys(name)
    assert field.get_attribute('value') == name

    mark(browser)
    submit_of(browser, form)


@then('the branch "{name}" shows up in the list')
@take_screenshot
def branch_shows_up(context, name):
    browser = context.browser
    browser.wait_until(lambda: branch(browser, name) is not None, timeout=30)

    chip = branch(browser, name)
    assert name in chip.text


@when('they remove the branch "{name}"')
@take_screenshot
def removes_the_branch(context, name):
    browser = context.browser
    chip = browser.wait_element_become_present(
        find(browser, BRANCH_CHIP.format(name)),
        what=BRANCH_CHIP.format(name))

    mark(browser)
    submit_of(browser, chip.find_element(By.CSS_SELECTOR, 'form'))


@then('the branch "{name}" goes away from the list')
@take_screenshot
def branch_goes_away(context, name):
    browser = context.browser
    browser.wait_until(lambda: branch(browser, name) is None, timeout=30)


@when('they add the environment variable "{key}" with "{value}"')
@take_screenshot
def adds_the_envvar(context, key, value):
    browser = context.browser
    wanted = find(browser, ADD_ENVVAR)
    form = browser.wait_element_become_present(wanted, what=ADD_ENVVAR)

    field = form.find_element(By.CSS_SELECTOR, '[name=key]')
    field.clear()
    field.send_keys(key)

    field = form.find_element(By.CSS_SELECTOR, '[name=value]')
    field.clear()
    field.send_keys(value)

    mark(browser)
    submit_of(browser, form)


@then('they see the environment variable "{key}" with "{value}"')
@take_screenshot
def sees_envvar(context, key, value):
    browser = context.browser
    css = ENVVAR_ROW.format(key)
    browser.wait_element_become_present(find(browser, css), what=css)

    row = browser.find_elements(By.CSS_SELECTOR, css)[0]
    inputs = row.find_elements(By.CSS_SELECTOR, 'input')
    assert inputs[0].get_attribute('value') == key
    assert inputs[1].get_attribute('value') == value


@then('the page is the same document')
@take_screenshot
def same_document(context):
    # the mark does not survive a navigation, so this is what tells a page
    # that was patched from one that was loaded again
    mark_value = context.browser.execute_script(MARK_VALUE)
    assert mark_value == 'kept', 'the page was reloaded'


@when('they turn the repository off')
@take_screenshot
def turns_off(context):
    _set_switch(context, False)


@when('they turn the repository on')
@take_screenshot
def turns_on(context):
    _set_switch(context, True)


def _set_switch(context, on):
    """Puts the switch in ``on``, clicking only when it is elsewhere.

    The box saves the moment it changes, so a click that took it to the
    state it is already in would send nothing and leave the scenario
    waiting for an answer that is not coming.
    """

    browser = context.browser
    # the input is one transparent pixel behind the track of the switch, so
    # it is read without asking for a displayed element
    box = browser.wait_element_become_present(find(browser, SWITCH),
                                              check_display=False,
                                              what=SWITCH)
    if box.is_selected() == on:
        return

    mark(browser)
    browser.click_js(box)


@then('the head says the repository is disabled')
@take_screenshot
def head_says_disabled(context):
    browser = context.browser
    browser.wait_until(lambda: disabled_label(browser) is not None,
                       timeout=30)

    assert 'disabled' in disabled_label(browser).text


@then('the head does not say the repository is disabled')
@take_screenshot
def head_does_not_say_disabled(context):
    browser = context.browser
    browser.wait_until(lambda: disabled_label(browser) is None, timeout=30)


@when('they click in the add repository button of the page')
@take_screenshot
def clicks_the_add_button(context):
    browser = context.browser
    link = browser.wait_element_become_present(find(browser, ADD_LINK),
                                               what=ADD_LINK)
    browser.click_js(link)
    browser.wait_element_become_present(find(browser, ADD_FORM),
                                        what=ADD_FORM)


@when('they fill the new repository with the name "{name}"')
@take_screenshot
def fills_the_new_name(context, name):
    browser = context.browser
    field = browser.wait_element_become_present(find(browser, NAME), what=NAME)
    field.clear()
    field.send_keys(name)
    assert field.get_attribute('value') == name


@when('they fill the clone url of the test repository')
@take_screenshot
def fills_the_clone_url(context):
    browser = context.browser
    wanted = find(browser, URL_FIELD)
    field = browser.wait_element_become_present(wanted, what=URL_FIELD)
    field.clear()
    field.send_keys(REPO_DIR)
    assert field.get_attribute('value') == REPO_DIR


@when('they submit the form of the new repository')
@take_screenshot
def submits_the_new_repository(context):
    browser = context.browser
    wanted = find(browser, ADD_FORM)
    form = browser.wait_element_become_present(wanted, what=ADD_FORM)
    # the add is a post of a page and not of a row, so the browser follows
    # the redirect to the settings of the repository it created
    submit_of(browser, form)


@when('they open the waterfall of the new repository')
@take_screenshot
def opens_the_new_waterfall(context):
    context.browser.get(context.ui_url + NEW_URL + '/waterfall')


@then('they see the buildsets of the new repository')
@take_screenshot
def sees_the_buildsets(context):
    browser = context.browser

    # the add creates an enabled repository with every slave of the account,
    # and the poller only creates a buildset after the slave clones it. An
    # empty waterfall here is a repository the slave never got
    found = browser.refresh_until(
        lambda: bool(browser.find_elements(By.CSS_SELECTOR, ROWS)),
        timeout=120)
    assert found


@then('they see the name is available')
@take_screenshot
def sees_the_name_available(context):
    browser = context.browser
    browser.wait_until(lambda: name_state(browser) == 'ok', timeout=30)

    hint = browser.find_elements(By.CSS_SELECTOR, NAME_HINT)[0]
    assert 'available' in hint.text


@then('they see the name is not available')
@take_screenshot
def sees_the_name_taken(context):
    browser = context.browser
    browser.wait_until(lambda: name_state(browser) == 'bad', timeout=30)

    hint = browser.find_elements(By.CSS_SELECTOR, NAME_HINT)[0]
    assert 'available' in hint.text


@when('they go back to the list of repositories')
@take_screenshot
def goes_back_to_the_list(context):
    browser = context.browser
    browser.get(context.ui_url)
    browser.wait_element_become_present(find(browser, GRID), what=GRID)


@then('they see the card of the new repository')
@take_screenshot
def sees_the_new_card(context):
    browser = context.browser
    # the list shows the enabled ones, so the card here is the add leaving
    # the repository on
    browser.wait_element_become_present(find(browser, NEW_CARD),
                                        what=NEW_CARD)


@when('they open the danger zone')
@take_screenshot
def opens_the_danger_zone(context):
    browser = context.browser
    wanted = find(browser, DANGER)
    details = browser.wait_element_become_present(wanted, what=DANGER)
    if details.get_attribute('open') is None:
        browser.click_js(details.find_element(By.CSS_SELECTOR, 'summary'))

    browser.wait_until(lambda: details.get_attribute('open') is not None,
                       timeout=10)


@when('they confirm the deletion')
@take_screenshot
def confirms_the_deletion(context):
    browser = context.browser
    wanted = find(browser, DELETE_BUTTON)
    button = browser.wait_element_become_present(wanted, what=DELETE_BUTTON)
    browser.click_js(button)


@then('they are back in the list of repositories')
@take_screenshot
def back_in_the_list(context):
    browser = context.browser
    root = context.ui_url.rstrip('/')

    # the script leaves for the list after the answer of the delete, so the
    # root of the site is where the browser lands
    browser.wait_until(lambda: browser.current_url.rstrip('/') == root,
                       timeout=30)
    browser.wait_element_become_present(find(browser, GRID), what=GRID)


@then('the card of the new repository is not there')
@take_screenshot
def new_card_is_gone(context):
    browser = context.browser
    browser.wait_until(lambda: not present(browser, NEW_CARD), timeout=30)
    assert present(browser, GRID)
