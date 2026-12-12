# -*- coding: utf-8 -*-
# Steps of the page of one build.
#
# The build is opened from the waterfall, because that is how a reader gets
# there: the block of the builder is a link to the page of that build. The
# steps read the same attributes the scripts read, so a name that changes in
# the template breaks this suite and the js specs together.

from behave import given, then, when
from selenium.webdriver.common.by import By

from tests.behave_ui import take_screenshot
from tests.behave_ui.steps.base_steps import (  # noqa f401
    find, logged_in_webui, repo_waterfall_url)
from tests.behave_ui.steps.waterfall_steps import (  # noqa f401
    repository_has_a_buildset, running_blocks)

# the block of the build in the first cell of the newest buildset. The
# square of the small screen is hidden at the width of the window, so the
# click lands on the block
BUILD_LINK = 'tbody tr[data-buildset] .wf-build'
BUILD_MAIN = '.build-main'
CARD = '[data-build-card]'
STEP = '.steps details.step[data-step]'
TERMINAL = '[data-output]'
FOLLOW = '[data-follow-all]'
RERUN = '.page-tools [data-rerun]'

# the statuses the stylesheet has a colour for
STATUSES = ('success', 'fail', 'warning', 'exception', 'cancelled',
            'running', 'pending')


def pressed(browser):
    """Returns the state of the follow button, or ``None``.

    The state lives in the attribute of the button and not in the script, so
    this reads what the reader sees.
    """

    found = browser.find_elements(By.CSS_SELECTOR, FOLLOW)
    return found[0].get_attribute('aria-pressed') if found else None


def steps(browser):
    return browser.find_elements(By.CSS_SELECTOR, STEP)


@given('the builds of the buildset are finished')
@take_screenshot
def builds_are_finished(context):
    """Waits until every build of the newest buildset ended.

    A buildset arrives a few seconds after the repository exists, and the
    page without one has no table and no socket, so the first part happens
    across reloads. After that the page follows the stream on its own.
    """

    browser = context.browser
    browser.get(repo_waterfall_url(context))

    # a step block only exists after its step ran, which is what tells an
    # empty row from one whose builds are all pending
    found = browser.refresh_until(
        lambda: bool(browser.find_elements(By.CSS_SELECTOR, '.wf-step')),
        timeout=120)
    assert found
    browser.wait_until(lambda: not running_blocks(browser), timeout=300)


@when('they open the page of the first build')
@take_screenshot
def opens_the_first_build(context):
    browser = context.browser
    link = browser.wait_element_become_present(find(browser, BUILD_LINK),
                                               what=BUILD_LINK)
    # the default action of the click is what navigates, so it goes straight
    # to the element and not to the point where it is
    browser.click_js(link)
    browser.wait_element_become_present(find(browser, BUILD_MAIN),
                                        what=BUILD_MAIN)


@then('they see the card of the build')
@take_screenshot
def sees_the_card(context):
    browser = context.browser
    card = browser.wait_element_become_present(find(browser, CARD), what=CARD)

    assert card.get_attribute('data-build')
    assert '#' in card.find_element(By.CSS_SELECTOR, '.build-title').text

    label = card.find_element(By.CSS_SELECTOR, '[data-build-label]').text
    assert label.strip()

    # the commit of the buildset, with the full hash behind the button
    assert card.find_element(By.CSS_SELECTOR, '.commit-box .hash').text
    assert card.find_element(By.CSS_SELECTOR, '.commit-subject').text.strip()


@then('they see the steps of the build, each with a terminal')
@take_screenshot
def sees_the_steps(context):
    browser = context.browser
    browser.wait_until(lambda: bool(steps(browser)), timeout=30)

    found = steps(browser)
    assert found
    for step in found:
        assert step.get_attribute('data-status')
        assert step.find_element(By.CSS_SELECTOR, '.step-name').text.strip()
        assert step.find_element(By.CSS_SELECTOR, TERMINAL) is not None


@then('one of the terminals shows the output of the step')
@take_screenshot
def one_terminal_shows_output(context):
    browser = context.browser

    # a step that passed starts closed, and the text of a closed <pre> is
    # empty for selenium, so the node is read and not the rendered text
    def fn():
        for term in browser.find_elements(By.CSS_SELECTOR, TERMINAL):
            if (term.get_attribute('textContent') or '').strip():
                return True
        return False

    browser.wait_until(fn, timeout=60)


@then('the status of every step is painted')
@take_screenshot
def statuses_are_painted(context):
    browser = context.browser
    found = steps(browser)
    assert found

    for step in found:
        assert step.get_attribute('data-status') in STATUSES
        pill = step.find_element(By.CSS_SELECTOR, 'summary .pill')
        assert pill.text.strip()


@then('the follow of the output is on')
@take_screenshot
def follow_is_on(context):
    browser = context.browser
    browser.wait_element_become_present(find(browser, FOLLOW), what=FOLLOW)

    browser.wait_until(lambda: pressed(browser) == 'true', timeout=10)


@when('they click in the follow of the output')
@take_screenshot
def clicks_the_follow(context):
    browser = context.browser
    button = browser.wait_element_become_present(find(browser, FOLLOW),
                                                 what=FOLLOW)
    browser.click_js(button)


@then('the follow of the output is off')
@take_screenshot
def follow_is_off(context):
    browser = context.browser
    browser.wait_until(lambda: pressed(browser) == 'false', timeout=10)


@when('they click in the rerun button of the build')
@take_screenshot
def clicks_the_rerun(context):
    browser = context.browser
    card = browser.wait_element_become_present(find(browser, CARD), what=CARD)

    # the page that answers the rerun is the one of the build that was just
    # created, so these two are what tells the old page from the new one
    context.build_uuid = card.get_attribute('data-build')
    context.build_url = browser.current_url

    button = browser.wait_element_become_present(find(browser, RERUN),
                                                 what=RERUN)
    browser.click_js(button)


@then('they see the page of the new build')
@take_screenshot
def sees_the_new_build(context):
    browser = context.browser

    def moved():
        # reading the url during a navigation raises, and wait_until treats
        # that as "not yet"
        return (browser.current_url != context.build_url and
                '/build/' in browser.current_url)

    browser.wait_until(moved, timeout=60)

    card = browser.wait_element_become_present(find(browser, CARD), what=CARD)
    assert card.get_attribute('data-build') != context.build_uuid
