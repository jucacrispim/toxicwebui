# -*- coding: utf-8 -*-
# Steps of the page of one step.
#
# The page is opened from the waterfall, which is how a reader gets there:
# the block of each step in the cell is a link to the page of that step. The
# terminal of the step takes the rest of the page, so the scenario measures
# the box instead of checking a style rule.

from behave import then, when
from selenium.webdriver.common.by import By

from tests.behave_ui import take_screenshot
from tests.behave_ui.steps.base_steps import (  # noqa f401
    find, logged_in_webui, repo_waterfall_url)
from tests.behave_ui.steps.build_steps import (  # noqa f401
    STATUSES, builds_are_finished, sees_the_card)
from tests.behave_ui.steps.waterfall_steps import (  # noqa f401
    repository_has_a_buildset)

# the step block of the newest buildset. The square of the small screen
# carries no steps, so only the block of the big screen matches
STEP_LINK = 'tbody tr[data-buildset] .wf-step'
STEP_OPEN = '.steps details.step[data-focus]'
TERMINAL = '[data-output]'
BUILD_BUTTON = '.page-tools a.btn[href*="/build/"]'

# the terminal of the page against the scroll area of the page
METRICS = """
var main = document.querySelector('.build-main');
var term = main && main.querySelector(
  '.steps details.step[data-focus] [data-output]');
if (!main || !term) { return null; }
var box = term.getBoundingClientRect();
return {height: box.height, bottom: box.bottom,
        mainBottom: main.getBoundingClientRect().bottom,
        styleHeight: term.style.height, maxHeight: term.style.maxHeight};
"""


@when('they open the page of a step from the waterfall')
@take_screenshot
def opens_the_step(context):
    browser = context.browser
    link = browser.wait_element_become_present(find(browser, STEP_LINK),
                                               what=STEP_LINK)

    # the name of the block is what the page of the step has to say back
    context.step_name = link.find_element(
        By.CSS_SELECTOR, '.wf-step-name').text.strip()
    context.waterfall_url = browser.current_url

    browser.click_js(link)
    browser.wait_until(
        lambda: (browser.current_url != context.waterfall_url and
                 '/step/' in browser.current_url),
        timeout=30)
    browser.wait_element_become_present(find(browser, STEP_OPEN),
                                        what=STEP_OPEN)


@then('they see the page of that step')
@take_screenshot
def sees_the_step(context):
    browser = context.browser
    node = browser.wait_element_become_present(find(browser, STEP_OPEN),
                                               what=STEP_OPEN)

    assert node.get_attribute('data-step')
    assert node.get_attribute('open') is not None
    assert node.get_attribute('data-status') in STATUSES
    assert node.find_element(
        By.CSS_SELECTOR, '.step-name').text.strip() == context.step_name
    assert node.find_element(By.CSS_SELECTOR, 'summary .pill').text.strip()

    # the output comes with the document and not from the stream: the build
    # of the scenario is already finished
    term = node.find_element(By.CSS_SELECTOR, TERMINAL)
    browser.wait_until(
        lambda: bool((term.get_attribute('textContent') or '').strip()),
        timeout=60)


@then('the terminal of the step fills the rest of the page')
@take_screenshot
def terminal_fills_the_page(context):
    browser = context.browser
    browser.wait_until(
        lambda: (browser.execute_script(METRICS) or {}).get('height', 0)
        > 340, timeout=10)

    metrics = browser.execute_script(METRICS)
    assert metrics['styleHeight'].endswith('px')
    assert metrics['maxHeight'] == 'none'

    # the terminal ends a little above the bottom of the scroll area, where
    # the sheet keeps its padding
    left = metrics['mainBottom'] - metrics['bottom']
    assert 0 <= left <= 120, metrics


@when('they click in the build of the step page')
@take_screenshot
def clicks_the_build(context):
    browser = context.browser
    button = browser.wait_element_become_present(find(browser, BUILD_BUTTON),
                                                 what=BUILD_BUTTON)
    context.step_url = browser.current_url
    browser.click_js(button)

    browser.wait_until(
        lambda: ('/build/' in browser.current_url and
                 '/step/' not in browser.current_url and
                 browser.current_url != context.step_url),
        timeout=30)
