# -*- coding: utf-8 -*-
# Steps of the waterfall.
#
# The blocks of the big screen carry the status of the build and the status
# of each step, so a scenario reads the colour of a block instead of a class
# that only exists in the old ui.

from behave import given, then, when
from selenium.webdriver.common.by import By

from tests.behave_ui import take_screenshot
from tests.behave_ui.steps.base_steps import (  # noqa f401
    find, logged_in_webui, repo_waterfall_url)

# the same three groups of views/waterfall.py
RUNNING = ('running', 'preparing', 'cloning')

ROWS = 'tbody tr[data-buildset]'
BLOCKS = '.wf-build'
BUILDER_CHIP = '.builder-chip'
RERUN_BUILDSET = '.wf-meta [data-rerun]'


def rows(browser):
    return browser.find_elements(By.CSS_SELECTOR, ROWS)


def rerun_button(browser, css=RERUN_BUILDSET):
    """Returns the rerun button of the cell, visible or not.

    The button sits at ``opacity: 0`` until the row is hovered, and Selenium
    reads a transparent element as hidden, so the wait cannot ask for a
    displayed one.
    """

    return browser.wait_element_become_present(find(browser, css),
                                               check_display=False,
                                               what=css)


def running_blocks(browser):
    # the blocks only: the chip of a column header carries the status of the
    # newest build and would pass for a block that is running
    found = []
    for status in RUNNING:
        found += browser.find_elements(
            By.CSS_SELECTOR,
            '.wf-build[data-status="{0}"], .wf-step[data-status="{0}"]'.format(
                status))
    return found


@given('the repository has a buildset')
@take_screenshot
def repository_has_a_buildset(context):
    browser = context.browser
    browser.get(repo_waterfall_url(context))

    # the poller creates the first buildset on its own, a few seconds after
    # the repository exists, so this waits across reloads
    found = browser.refresh_until(lambda: bool(rows(browser)), timeout=60)
    assert found


@then('they see the builders of the repository')
@take_screenshot
def sees_the_builders(context):
    browser = context.browser
    # the poller creates the first buildset a few seconds after the
    # repository exists, and the page with no buildset has no table and no
    # socket, so only a new request brings the builders
    found = browser.refresh_until(
        lambda: bool(browser.find_elements(By.CSS_SELECTOR, BUILDER_CHIP)),
        timeout=60)
    assert found


@then('they see the blocks of a build')
@take_screenshot
def sees_the_blocks(context):
    browser = context.browser
    el = browser.wait_element_become_present(find(browser, BLOCKS),
                                             what=BLOCKS)
    assert el


@when('they click in the rerun button of the buildset')
@take_screenshot
def clicks_rerun_buildset(context):
    browser = context.browser
    # the click goes through the script because the coordinate path would
    # land on a transparent button
    browser.click_js(rerun_button(browser))


@when('they reschedule the builds')
@take_screenshot
def reschedules_the_builds(context):
    browser = context.browser
    context.rows_before = len(rows(browser))
    browser.click_js(rerun_button(browser))


@then('a new row shows up without a reload')
@take_screenshot
def new_row_shows_up(context):
    browser = context.browser
    expected = context.rows_before + 1

    browser.wait_until(lambda: len(rows(browser)) >= expected, timeout=60)


@when('the builds start running')
@take_screenshot
def builds_start_running(context):
    browser = context.browser
    browser.wait_until(lambda: bool(running_blocks(browser)), timeout=60)


@then('the rows stop showing a running build')
@take_screenshot
def builds_finish(context):
    browser = context.browser
    browser.wait_until(lambda: not running_blocks(browser), timeout=300)
